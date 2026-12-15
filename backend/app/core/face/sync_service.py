# app/core/face/sync_service.py
from __future__ import annotations
from sqlalchemy import text

import json
import hashlib
from typing import Any, Dict, Optional
from uuid import uuid4

from app.core.providers.face import get_face_provider
from app.core.face.person_edit import rebuild_face_asset_people_for_assets, ensure_person_row as ensure_person_row_simple
from app.core.storage.db import get_session
from app.core.storage.models import (
    AssetRow,
    AssetFaceRow,
    AssetPersonRow,
    AssetFaceOverrideRow,
    PersonClusterRow,
    PersonClusterLinkRow,
    PersonRow,
)

try:
    # Preferred: your StepA utility
    from app.core.utils.space import normalize_space_id, DEFAULT_SPACE_ID
except Exception:
    # Fallback to avoid runtime crash if import path differs
    DEFAULT_SPACE_ID = "space_default"

    def normalize_space_id(v: Optional[str]) -> str:
        vv = (v or "").strip()
        return vv or DEFAULT_SPACE_ID


def _canonical_person_id(space_id: str, pid: str) -> str:
    """English: Ensure person_id is space-scoped canonical format (space_id::raw)."""
    pp = (pid or "").strip()
    if not pp:
        return pp
    if "::" in pp:
        return pp
    return f"{space_id}::{pp}"


def _new_person_id(space_id: str) -> str:
    """English: Generate a new canonical person_id for a space."""
    return f"{space_id}::{uuid4().hex}"


def _extract_provider_person_id(cluster_obj: Any) -> Optional[str]:
    """
    English: Try to extract provider person id from cluster object.
    Aliyun IMM often has PersonId; wrappers may expose person_id / personId / PersonId.
    """
    for k in ("person_id", "personId", "PersonId"):
        v = getattr(cluster_obj, k, None)
        if v:
            return str(v)
    return None


def _stable_person_id_for_cluster(space_id: str, cluster_obj: Any, cluster_id: str) -> str:
    """
    English:
    Prefer provider PersonId if available (stable across sync).
    Otherwise fallback to deterministic id derived from cluster_id.
    """
    raw = _extract_provider_person_id(cluster_obj)
    if raw:
        return _canonical_person_id(space_id, raw)

    # Fallback: stable hash of cluster_id
    h = hashlib.md5(str(cluster_id).encode("utf-8")).hexdigest()
    return f"{space_id}::{h}"


def _ensure_person_row(
    db,
    *,
    space_id: str,
    person_id: str,
    display_name: Optional[str],
    seen_people_ids: set[str],
) -> None:
    """English:
    Ensure PersonRow exists using the shared person_edit.ensure_person_row() implementation.

    Why:
    - Session is configured with autoflush=False.
    - person_edit.ensure_person_row() already handles per-session de-dupe via db.info cache
      and also checks db.new pending PersonRow entries.
    - sync_service must NOT maintain a separate ensure implementation, otherwise we can
      double-add the same PersonRow in one session (e.g. sync path + rebuild path).
    """
    pid = _canonical_person_id(space_id, person_id)
    if not pid:
        return

    # English: Fast-path hint only (perf). Correctness comes from ensure_person_row_simple().
    if pid in seen_people_ids:
        # Still allow best-effort display_name fill through the shared helper.
        if display_name:
            ensure_person_row_simple(
                db,
                space_id=space_id,
                person_id=pid,
                display_name=display_name,
            )
        return

    # IMPORTANT: delegate to the shared implementation that uses db.info cache + db.new scan
    ensure_person_row_simple(
        db,
        space_id=space_id,
        person_id=pid,
        display_name=display_name,
    )
    seen_people_ids.add(pid)


def _get_or_create_cluster_link_person_id(
    db,
    *,
    space_id: str,
    cluster_id: str,
    default_person_id: str,
    display_name_hint: Optional[str] = None,
    seen_people_ids: Optional[set[str]] = None,
) -> str:
    """English:
    Resolve effective person_id for a cluster using the middle-layer mapping.

    Priority:
      1) person_cluster_links.person_id (if exists)
      2) default_person_id (derived from provider PersonId or stable hash)

    If link row missing, create it with default_person_id and is_locked=False.
    """
    link = (
        db.query(PersonClusterLinkRow)
        .filter(PersonClusterLinkRow.space_id == space_id, PersonClusterLinkRow.cluster_id == cluster_id)
        .one_or_none()
    )
    if not link:
        effective = default_person_id
    else:
        effective = str(link.person_id or "").strip() or default_person_id
        if effective != link.person_id:
            link.person_id = effective

    if seen_people_ids is None:
        ensure_person_row_simple(db, space_id=space_id, person_id=effective, display_name=display_name_hint)
    else:
        _ensure_person_row(db, space_id=space_id, person_id=effective, display_name=display_name_hint, seen_people_ids=seen_people_ids)
    db.flush()

    if not link:
        link = PersonClusterLinkRow(
            space_id=space_id,
            cluster_id=cluster_id,
            person_id=default_person_id,
            is_locked=False,
        )
        db.add(link)

    return effective


def _migrate_asset_people_person_id(db, *, space_id: str, from_pid: str, to_pid: str) -> None:
    """
    English:
    Migrate AssetPersonRow person_id from from_pid -> to_pid for source='face',
    safely under UNIQUE(asset_id, person_id, source).
    Strategy:
      1) delete rows that would conflict after update
      2) update remaining rows
    """
    if not from_pid or not to_pid or from_pid == to_pid:
        return

    db.execute(
        text("""
        DELETE FROM asset_people
        WHERE space_id = :sid
          AND source = 'face'
          AND person_id = :from_pid
          AND EXISTS (
              SELECT 1 FROM asset_people ap2
              WHERE ap2.space_id = :sid
                AND ap2.source = 'face'
                AND ap2.asset_id = asset_people.asset_id
                AND ap2.person_id = :to_pid
          )
        """),
        {"sid": space_id, "from_pid": from_pid, "to_pid": to_pid},
    )

    db.execute(
        text("""
        UPDATE asset_people
        SET person_id = :to_pid
        WHERE space_id = :sid
          AND source = 'face'
          AND person_id = :from_pid
        """),
        {"sid": space_id, "from_pid": from_pid, "to_pid": to_pid},
    )


def _get_or_create_cluster_link_person_id(
    db,
    *,
    space_id: str,
    cluster_id: str,
    default_person_id: str,
) -> tuple[str, bool]:
    """English:
    Return (effective_person_id, is_locked) for a provider cluster.

    We keep provider clusters unchanged; mapping is stored in person_cluster_links.
    If no link exists, create a non-locked link to default_person_id.
    """
    link = (
        db.query(PersonClusterLinkRow)
        .filter(PersonClusterLinkRow.space_id == space_id, PersonClusterLinkRow.cluster_id == cluster_id)
        .one_or_none()
    )
    if not link:
        ensure_person_row_simple(db, space_id=space_id, person_id=default_person_id, display_name=None)
        db.flush()
        link = PersonClusterLinkRow(
            space_id=space_id,
            cluster_id=cluster_id,
            person_id=default_person_id,
            is_locked=False,
        )
        db.add(link)
        return default_person_id, False
    return str(link.person_id), bool(link.is_locked)


def _migrate_asset_faces_person_id(
    db, *, space_id: str, cluster_id: str, from_pid: str, to_pid: str
) -> None:
    """English: Migrate AssetFaceRow person_id for a specific cluster."""
    if not from_pid or not to_pid or from_pid == to_pid:
        return
    db.execute(
        text("""
        UPDATE asset_faces
        SET person_id = :to_pid
        WHERE space_id = :sid
          AND cluster_id = :cid
          AND person_id = :from_pid
        """),
        {"sid": space_id, "cid": cluster_id, "from_pid": from_pid, "to_pid": to_pid},
    )


def _delete_person_if_orphan(db, *, space_id: str, person_id: str) -> None:
    """English: Delete a PersonRow if no longer referenced by clusters/faces/asset_people."""
    if not person_id:
        return

    still_linked = db.execute(
        text("""
        SELECT 1
        WHERE EXISTS (
            SELECT 1 FROM person_clusters pc
            WHERE pc.space_id = :sid AND pc.person_id = :pid
        )
        OR EXISTS (
            SELECT 1 FROM asset_faces af
            WHERE af.space_id = :sid AND af.person_id = :pid
        )
        OR EXISTS (
            SELECT 1 FROM asset_people ap
            WHERE ap.space_id = :sid AND ap.person_id = :pid
        )
        """),
        {"sid": space_id, "pid": person_id},
    ).fetchone()

    if still_linked:
        return

    db.query(PersonRow).filter(PersonRow.space_id == space_id, PersonRow.id == person_id).delete(
        synchronize_session=False
    )


class FaceSyncService:
    """
    English:
    Orchestrates face clustering sync:
      provider (IMM/AWS/...) -> local DB tables
        - person_clusters (clusters)
        - people (canonical people)
        - asset_faces (faces)
        - asset_people (asset<->person relation, source='face')
    """

    def run_clustering(self, *, project_name: str, dataset_name: str) -> Dict[str, Any]:
        p = get_face_provider()
        return p.run_clustering(project_name=project_name, dataset_name=dataset_name)

    def sync(
        self,
        *,
        project_name: str,
        dataset_name: str,
        cluster_id: Optional[str] = None,
        max_clusters: int = 50,
        max_results_per_query: int = 100,
        space_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        English:
        - IMM APIs are often paginated with NextToken, and wrapper aggregation can introduce duplicates.
        - Our SQLAlchemy session is configured with autoflush=False, so ORM query() won't see pending inserts.
        - Therefore, asset_people must be written in an idempotent / DB-level upsert way (SQLite ON CONFLICT).
        """
        from datetime import datetime
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert

        sid = normalize_space_id(space_id or DEFAULT_SPACE_ID)
        p = get_face_provider()

        # 1) Pull clusters
        if cluster_id:
            clusters = [
                c
                for c in p.list_clusters(project_name=project_name, dataset_name=dataset_name, max_clusters=1)
                if c.cluster_id == cluster_id
            ]
        else:
            clusters = p.list_clusters(project_name=project_name, dataset_name=dataset_name, max_clusters=max_clusters)

        # 1.1) De-dup clusters by cluster_id
        seen_cluster_ids: set[str] = set()
        clusters_dedup = []
        for c in clusters:
            cid = getattr(c, "cluster_id", None)
            if not cid or cid in seen_cluster_ids:
                continue
            seen_cluster_ids.add(cid)
            clusters_dedup.append(c)
        clusters = clusters_dedup

        upsert_clusters = 0
        upsert_faces = 0
        repaired_faces = 0
        upsert_asset_people = 0
        repaired_asset_people = 0

        # English: global de-dupe inside one request
        seen_asset_people_global: set[tuple[str, str, str]] = set()

        with get_session() as db:
            seen_people_ids: set[str] = set()

            for c in clusters:
                cid = str(c.cluster_id)

                # 2) Pull files within a cluster
                files_raw = list(
                    p.list_files_in_cluster(
                        project_name=project_name,
                        dataset_name=dataset_name,
                        cluster_id=cid,
                        max_results_per_query=max_results_per_query,
                    )
                )
                if not files_raw:
                    continue

                # 2.1) Deduplicate by URI and merge figures
                files_by_uri: Dict[str, Any] = {}
                for ff in files_raw:
                    uri = getattr(ff, "uri", None) or getattr(ff, "URI", None)
                    if not uri:
                        continue

                    if uri not in files_by_uri:
                        files_by_uri[uri] = ff
                    else:
                        base = files_by_uri[uri]
                        base_figs = list(getattr(base, "figures", None) or [])
                        new_figs = list(getattr(ff, "figures", None) or [])

                        seen_fig_ids = {
                            getattr(x, "figure_id", None) or getattr(x, "FigureId", None) for x in base_figs
                        }
                        for g in new_figs:
                            gid = getattr(g, "figure_id", None) or getattr(g, "FigureId", None)
                            if gid in seen_fig_ids:
                                continue
                            base_figs.append(g)
                            seen_fig_ids.add(gid)

                        try:
                            setattr(base, "figures", base_figs)
                        except Exception:
                            pass

                if not files_by_uri:
                    continue

                uris = list(files_by_uri.keys())

                # 3) Match local assets in this space by URI
                assets = db.query(AssetRow).filter(AssetRow.space_id == sid, AssetRow.path.in_(uris)).all()
                asset_by_path = {a.path: a for a in assets}
                if not asset_by_path:
                    continue

                # 4) Local counts
                local_image_paths = set()
                local_face_count = 0
                for uri, ff in files_by_uri.items():
                    a = asset_by_path.get(uri)
                    if not a:
                        continue
                    local_image_paths.add(a.path)
                    local_face_count += len(getattr(ff, "figures", []) or [])

                # 5) Choose cover URI
                cover_uri_safe = None
                for uri in uris:
                    if uri in asset_by_path:
                        cover_uri_safe = uri
                        break
                if not cover_uri_safe:
                    cover_uri_safe = uris[0]

                # 6) Upsert person_clusters row
                row = (
                    db.query(PersonClusterRow)
                    .filter(PersonClusterRow.space_id == sid, PersonClusterRow.cluster_id == cid)
                    .one_or_none()
                )
                if not row:
                    row = PersonClusterRow(
                        space_id=sid,
                        cluster_id=cid,
                        label=None,
                        person_id=None,
                        project_name=project_name,
                        dataset_name=dataset_name,
                        cover_uri=cover_uri_safe,
                        face_count=int(local_face_count),
                        image_count=int(len(local_image_paths)),
                    )
                    db.add(row)
                else:
                    row.project_name = project_name
                    row.dataset_name = dataset_name
                    row.cover_uri = cover_uri_safe or row.cover_uri
                    row.face_count = int(local_face_count)
                    row.image_count = int(len(local_image_paths))

                # 7) Compute provider-default stable person_id for this cluster.
                #    IMPORTANT: This value is provider-derived and should remain stable across sync.
                #    User edits should NOT rewrite it.
                default_pid = _stable_person_id_for_cluster(sid, c, cid)

                # Keep person_clusters.person_id as the provider-default id (do not overwrite by user edits).
                row.person_id = default_pid

                # 7.1) Middle-layer mapping: cluster -> canonical person.
                link = (
                    db.query(PersonClusterLinkRow)
                    .filter(PersonClusterLinkRow.space_id == sid, PersonClusterLinkRow.cluster_id == cid)
                    .one_or_none()
                )
                if not link:
                    effective_pid = default_pid
                else:
                    effective_pid = str(link.person_id or default_pid)

                # Ensure effective person exists BEFORE creating FK-referencing rows,
                # so the PersonRow is written to DB before FK checks at commit time.
                _ensure_person_row(
                    db,
                    space_id=sid,
                    person_id=effective_pid,
                    display_name=row.label,
                    seen_people_ids=seen_people_ids,
                )
                db.flush()

                if not link:
                    link = PersonClusterLinkRow(
                        space_id=sid,
                        cluster_id=cid,
                        person_id=default_pid,
                        is_locked=False,
                    )
                    db.add(link)

                person_id = effective_pid
                upsert_clusters += 1

                # Per-cluster de-dupe for faces
                seen_face_keys: set[tuple[str, str, str]] = set()  # (asset_id, cluster_id, figure_id)

                # 8) Preload overrides for assets within this cluster
                asset_ids_in_cluster = [a.id for a in asset_by_path.values()]
                ov_rows = (
                    db.query(AssetFaceOverrideRow)
                    .filter(
                        AssetFaceOverrideRow.space_id == sid,
                        AssetFaceOverrideRow.cluster_id == cid,
                        AssetFaceOverrideRow.asset_id.in_(asset_ids_in_cluster),
                    )
                    .all()
                )
                ov_map: Dict[tuple[str, str], AssetFaceOverrideRow] = {
                    (str(r.asset_id), str(r.figure_id)): r for r in ov_rows
                }

                # 9) Upsert asset_faces + (rebuild) asset_people(source='face')
                for uri, ff in files_by_uri.items():
                    asset = asset_by_path.get(uri)
                    if not asset:
                        continue

                    figures = list(getattr(ff, "figures", None) or [])
                    if not figures:
                        continue

                    # 9.1) asset_faces
                    for fig in figures:
                        fig_id = getattr(fig, "figure_id", None) or getattr(fig, "FigureId", None)
                        if not fig_id:
                            continue

                        face_key = (asset.id, cid, str(fig_id))
                        if face_key in seen_face_keys:
                            continue
                        seen_face_keys.add(face_key)

                        exists = (
                            db.query(AssetFaceRow)
                            .filter(
                                AssetFaceRow.space_id == sid,
                                AssetFaceRow.asset_id == asset.id,
                                AssetFaceRow.cluster_id == cid,
                                AssetFaceRow.figure_id == str(fig_id),
                            )
                            .one_or_none()
                        )

                        boundary = getattr(fig, "boundary", None) or getattr(fig, "Boundary", None)
                        boundary_json = json.dumps(boundary, ensure_ascii=False) if boundary is not None else None

                        # Apply per-face override (exclude/override person)
                        face_pid: Optional[str] = person_id
                        ov = ov_map.get((str(asset.id), str(fig_id)))
                        if ov is not None:
                            if bool(getattr(ov, "excluded", False)):
                                face_pid = None
                            else:
                                opid = (getattr(ov, "override_person_id", None) or "").strip()
                                if opid:
                                    face_pid = _canonical_person_id(sid, opid)
                                    _ensure_person_row(
                                        db,
                                        space_id=sid,
                                        person_id=face_pid,
                                        display_name=None,
                                        seen_people_ids=seen_people_ids,
                                    )

                        if exists:
                            if getattr(exists, "person_id", None) != face_pid:
                                exists.person_id = face_pid
                                repaired_faces += 1
                            continue

                        stmt = (
                            sqlite_insert(AssetFaceRow.__table__)
                            .values(
                                space_id=sid,
                                asset_id=asset.id,
                                cluster_id=cid,
                                figure_id=str(fig_id),
                                person_id=face_pid,
                                boundary_json=boundary_json,
                            )
                            .on_conflict_do_update(
                                index_elements=["space_id", "asset_id", "cluster_id", "figure_id"],
                                set_={
                                    "person_id": face_pid,
                                    "boundary_json": boundary_json,
                                },
                            )
                        )

                        db.execute(stmt)
                        upsert_faces += 1

                    # 9.2) Rebuild derived asset_people(source='face') for this asset.
                    #      This guarantees overrides/exclusions won't leave stale face tags.
                    upsert_asset_people += rebuild_face_asset_people_for_assets(
                        db,
                        space_id=sid,
                        asset_ids=[asset.id],
                    )

            db.commit()

        return {
            "ok": True,
            "space_id": sid,
            "project_name": project_name,
            "dataset_name": dataset_name,
            "upsert_clusters": upsert_clusters,
            "upsert_faces": upsert_faces,
            "repaired_faces": repaired_faces,
            "upsert_asset_people": upsert_asset_people,
            "repaired_asset_people": repaired_asset_people,
        }

    def prune_empty_clusters(
        self,
        *,
        space_id: str,
        only_unlabeled: bool = True,
        dry_run: bool = False,
        delete_orphan_people: bool = True,
    ) -> Dict[str, Any]:
        """
        English:
        Remove clusters that have no local AssetFaceRow links in the current space.
        Optionally delete orphan people rows.
        """
        sid = normalize_space_id(space_id or DEFAULT_SPACE_ID)

        clusters_to_delete = []
        people_candidates = set()

        with get_session() as db:
            rows = db.query(PersonClusterRow).filter(PersonClusterRow.space_id == sid).all()
            for r in rows:
                if only_unlabeled and r.label:
                    continue

                has_face = (
                    db.query(AssetFaceRow)
                    .filter(AssetFaceRow.space_id == sid, AssetFaceRow.cluster_id == r.cluster_id)
                    .first()
                    is not None
                )
                if has_face:
                    continue

                clusters_to_delete.append(r.cluster_id)
                if r.person_id:
                    people_candidates.add(r.person_id)

            if dry_run:
                return {
                    "ok": True,
                    "space_id": sid,
                    "clusters_to_delete": len(clusters_to_delete),
                    "people_candidates": len(people_candidates),
                    "deleted": False,
                }

            # delete clusters
            for cid in clusters_to_delete:
                db.query(PersonClusterRow).filter(
                    PersonClusterRow.space_id == sid, PersonClusterRow.cluster_id == cid
                ).delete(synchronize_session=False)

            # delete orphan people (best-effort)
            deleted_people = 0
            if delete_orphan_people and people_candidates:
                for pid in people_candidates:
                    still_linked = (
                        db.query(AssetPersonRow)
                        .filter(AssetPersonRow.space_id == sid, AssetPersonRow.person_id == pid)
                        .first()
                        is not None
                    )
                    if still_linked:
                        continue
                    db.query(PersonRow).filter(PersonRow.space_id == sid, PersonRow.id == pid).delete(
                        synchronize_session=False
                    )
                    deleted_people += 1

            db.commit()

        return {
            "ok": True,
            "space_id": sid,
            "clusters_deleted": len(clusters_to_delete),
            "people_deleted": deleted_people,
        }
