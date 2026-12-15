# app/api/v1/faces.py
from __future__ import annotations

import json

from uuid import uuid4
from typing import Optional, List
from datetime import datetime

from sqlalchemy import text, bindparam, or_
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from app.core.auth import SpaceAuthContext, require_space_role, require_space_role_strict
from app.core.config import settings
from app.core.face.sync_service import FaceSyncService
from app.core.face.person_edit import (
    ensure_person_row as ensure_person_row_simple,
    rebuild_face_asset_people_for_assets,
    canonical_person_id as canonical_person_id_simple,
    resolve_merged_person_id,
    resolve_merged_person_ids,
    list_merged_member_person_ids,
)
from app.core.storage.db import get_session
from app.core.storage.models import (
    AssetRow,
    PersonClusterRow,
    PersonClusterLinkRow,
    AssetFaceOverrideRow,
    AssetFaceRow,
    PersonRow,
    AssetPersonRow,
    DocumentPersonRow,
    PersonRelationRow,
    SpaceMemberRow,
)
from app.core.storage.asset_urls import asset_best_url
from app.core.storage.media_ref import resolve_media_ref_to_url
from app.api.v1.id_utils import _id_raw_and_canon
from app.api.v1.openapi_models import (
    AssetPeopleListResponse,
    ClusterAssignResponse,
    ClusterUnassignResponse,
    FaceOverrideResponse,
    FacesRebuildResponse,
    ImmRunClusteringResponse,
    ImmSyncResponse,
    ManualTagResponse,
    PeopleListResponse,
    PersonDeleteResponse,
    PersonIdResponse,
    CanonicalPersonAssetsResponse,
    PersonMergeResponse,
    PersonMergeUndoResponse,
    PersonsListResponse,
    AssetFacesListResponse,
    AssetFaceOverridesListResponse,
    PeopleUpdateLabelResponse,
    PeopleAssetsResponse,
    ImmPruneClustersResponse,
)

router = APIRouter(tags=["faces"])

face_service = FaceSyncService()

_ASSET_BACKEND_PREFIX = "/v1"
_ASSET_DEFAULT_TTL_S = 3600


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


def _people_vec_upsert_best_effort(space_id: str, root_person_ids: List[str]) -> None:
    """English: Best-effort incremental update to people vector index."""
    if not bool(getattr(settings, "people_vec_enable", False)):
        return
    if (getattr(settings, "vector_store", "faiss") or "faiss").lower().strip() != "qdrant":
        return
    try:
        from app.core.index.people_vectors import upsert_people_roots

        upsert_people_roots(space_id=space_id, root_person_ids=root_person_ids)
    except Exception:
        # English: never fail user actions due to indexing.
        pass


def _people_vec_delete_best_effort(space_id: str, root_person_ids: List[str]) -> None:
    """English: Best-effort delete from people vector index."""
    if not bool(getattr(settings, "people_vec_enable", False)):
        return
    if (getattr(settings, "vector_store", "faiss") or "faiss").lower().strip() != "qdrant":
        return
    try:
        from app.core.index.people_vectors import delete_people_roots

        delete_people_roots(space_id=space_id, root_person_ids=root_person_ids)
    except Exception:
        pass


def _asset_url(asset: AssetRow, *, expires_s: int = _ASSET_DEFAULT_TTL_S) -> str:
    """English:
    Single source of truth for AssetRow -> URL.
    OSS-backed assets -> signed URL.
    Local-backed assets -> backend endpoint (/v1/assets/{id}).
    """
    return asset_best_url(asset, expires_s=expires_s, backend_prefix=_ASSET_BACKEND_PREFIX)


# -------------------------
# IMM Face
# -------------------------
class ImmRunClusteringRequest(BaseModel):
    project_name: Optional[str] = None
    dataset_name: Optional[str] = None


@router.post("/imm/face/clustering/run", responses={200: {"model": ImmRunClusteringResponse}})
def imm_run_face_clustering(
    req: ImmRunClusteringRequest,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_space_role_strict("editor")),
):
    project = req.project_name or settings.imm_project_name
    dataset = req.dataset_name or settings.imm_dataset_name
    if not project or not dataset:
        raise HTTPException(status_code=400, detail="IMM project/dataset not configured")
    out = face_service.run_clustering(project_name=project, dataset_name=dataset)
    return {"ok": True, "project": project, "dataset": dataset, "provider": settings.face_provider, "result": out}


class ImmSyncRequest(BaseModel):
    project_name: Optional[str] = None
    dataset_name: Optional[str] = None
    cluster_id: Optional[str] = None

    max_clusters: int = Field(default=50, ge=1, le=500)
    max_results_per_query: int = Field(default=100, ge=1, le=100)


class ImmPruneClustersRequest(BaseModel):
    """English:
    One-time cleanup for cross-space "ghost clusters" that were previously synced.

    By default, we only prune clusters that are unlabeled and have no local face links.
    """

    only_unlabeled: bool = True
    dry_run: bool = False
    delete_orphan_people: bool = True


@router.post("/imm/face/sync", responses={200: {"model": ImmSyncResponse}})
def imm_sync_faces(
    req: ImmSyncRequest,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_space_role_strict("editor")),
):
    sid = sctx.space_id

    project = req.project_name or settings.imm_project_name
    dataset = req.dataset_name or settings.imm_dataset_name
    if not project or not dataset:
        raise HTTPException(status_code=400, detail="IMM project/dataset not configured")

    cluster_id = (req.cluster_id or "").strip()
    if cluster_id.lower() == "string":
        cluster_id = ""

    return face_service.sync(
        project_name=project,
        dataset_name=dataset,
        cluster_id=(cluster_id or None),
        max_clusters=req.max_clusters,
        max_results_per_query=req.max_results_per_query,
        space_id=sid,
    )


@router.post("/imm/face/prune", responses={200: {"model": ImmPruneClustersResponse}})
def imm_prune_face_clusters(
    req: ImmPruneClustersRequest,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_space_role_strict("editor")),
):
    """English:
    Remove clusters that have no local AssetFaceRow links in the current space.
    Useful after switching to Scheme B (space-aware sync).
    """
    sid = sctx.space_id
    return face_service.prune_empty_clusters(
        space_id=sid,
        only_unlabeled=req.only_unlabeled,
        dry_run=req.dry_run,
        delete_orphan_people=req.delete_orphan_people,
    )


# -------------------------
# People label / assets
# -------------------------
class UpdatePersonLabelRequest(BaseModel):
    label: str = Field(min_length=1, max_length=200)


@router.patch("/people/{cluster_id}", responses={200: {"model": PeopleUpdateLabelResponse}})
def update_person_label(
    cluster_id: str,
    req: UpdatePersonLabelRequest,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_space_role_strict("editor")),
):
    sid = sctx.space_id

    with get_session() as db:
        row = (
            db.query(PersonClusterRow)
            .filter(PersonClusterRow.space_id == sid, PersonClusterRow.cluster_id == cluster_id)
            .one_or_none()
        )
        if not row:
            row = PersonClusterRow(
                space_id=sid,
                cluster_id=cluster_id,
                label=req.label,
                project_name=settings.imm_project_name,
                dataset_name=settings.imm_dataset_name,
            )
            db.add(row)
        else:
            row.label = req.label

        # English: IMPORTANT: we no longer bind canonical person entities to clusters here.
        # Person mapping is handled by the middle-layer (person_cluster_links) and per-face overrides.

        db.commit()
        return {"ok": True, "space_id": sid, "cluster_id": cluster_id, "label": req.label}


@router.get("/people/{cluster_id}/assets", responses={200: {"model": PeopleAssetsResponse}})
def list_assets_for_person(
    cluster_id: str,
    request: Request,
    limit: int = Query(100, ge=1, le=500),
    sctx: SpaceAuthContext = Depends(require_space_role("viewer")),
):
    sid = sctx.space_id

    with get_session() as db:
        rows = (
            db.query(AssetRow)
            .join(AssetFaceRow, (AssetFaceRow.asset_id == AssetRow.id) & (AssetFaceRow.space_id == sid))
            .filter(AssetRow.space_id == sid, AssetFaceRow.cluster_id == cluster_id)
            .limit(limit)
            .all()
        )
        out = []
        for a in rows:
            out.append(
                {
                    "space_id": sid,
                    "asset_id": a.id,
                    "document_id": a.document_id,
                    "caption": a.caption,
                    "path": a.path,
                    "url": _asset_url(a, expires_s=_ASSET_DEFAULT_TTL_S),
                }
            )
        return {"cluster_id": cluster_id, "assets": out}


# -------------------------
# Assets / Faces listing (existing endpoints)
# -------------------------
@router.get("/assets/{asset_id}/faces", responses={200: {"model": AssetFacesListResponse}})
def list_faces_for_asset(
    asset_id: str,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_space_role("viewer")),
):
    sid = sctx.space_id
    asset_id_raw, asset_id_canon = _id_raw_and_canon(sid, asset_id)

    with get_session() as db:
        faces = (
            db.query(AssetFaceRow)
            .filter(AssetFaceRow.space_id == sid, AssetFaceRow.asset_id == asset_id_canon)
            .all()
        )

        # English: include local correction state so the product UI can expose
        # face-level override / exclude / undo without requiring raw tester forms.
        overrides = (
            db.query(AssetFaceOverrideRow)
            .filter(AssetFaceOverrideRow.space_id == sid, AssetFaceOverrideRow.asset_id == asset_id_canon)
            .all()
        )
        override_map = {
            (str(o.cluster_id), str(o.figure_id)): o
            for o in overrides
        }

        out = []
        for f in faces:
            ov = override_map.get((str(f.cluster_id), str(f.figure_id)))
            out.append(
                {
                    "space_id": sid,
                    "asset_id": asset_id_raw or f.asset_id,
                    "asset_id_canon": asset_id_canon or f.asset_id,
                    "cluster_id": f.cluster_id,
                    "figure_id": f.figure_id,
                    "person_id": f.person_id,
                    "boundary_json": f.boundary_json,
                    "has_override": bool(ov),
                    "override_person_id": (ov.override_person_id if ov else None),
                    "override_excluded": bool(ov.excluded) if ov else False,
                    "override_note": (ov.note if ov else None),
                }
            )
        return {"asset_id": asset_id_raw or asset_id, "asset_id_canon": asset_id_canon, "faces": out}




@router.get("/asset-face-overrides", responses={200: {"model": AssetFaceOverridesListResponse}})
def list_asset_face_overrides(
    request: Request,
    limit: int = Query(200, ge=1, le=1000),
    include_asset_url: bool = Query(True, description="English: include a signed/displayable asset URL when possible"),
    sctx: SpaceAuthContext = Depends(require_space_role("viewer")),
):
    """English:
    List local face-level corrections in the current space.

    This endpoint intentionally does not depend on asset_people. If a face was excluded
    and therefore disappeared from a person/cluster photo list, the product UI can still
    find the override row here and delete it to undo the correction.
    """
    sid = sctx.space_id

    with get_session() as db:
        overrides = (
            db.query(AssetFaceOverrideRow)
            .filter(AssetFaceOverrideRow.space_id == sid)
            .order_by(AssetFaceOverrideRow.updated_at.desc(), AssetFaceOverrideRow.id.desc())
            .limit(limit)
            .all()
        )

        asset_ids = sorted({str(o.asset_id) for o in overrides if o.asset_id})
        assets = (
            db.query(AssetRow)
            .filter(AssetRow.space_id == sid, AssetRow.id.in_(asset_ids or ["__none__"]))
            .all()
        )
        asset_by_id = {a.id: a for a in assets}

        faces = (
            db.query(AssetFaceRow)
            .filter(AssetFaceRow.space_id == sid, AssetFaceRow.asset_id.in_(asset_ids or ["__none__"]))
            .all()
        )
        face_by_key = {
            (str(f.asset_id), str(f.cluster_id), str(f.figure_id)): f
            for f in faces
        }

        person_ids = set()
        for ov in overrides:
            if ov.override_person_id:
                person_ids.add(str(ov.override_person_id))
            face = face_by_key.get((str(ov.asset_id), str(ov.cluster_id), str(ov.figure_id)))
            if face and face.person_id:
                person_ids.add(str(face.person_id))

        people_rows = (
            db.query(PersonRow)
            .filter(PersonRow.space_id == sid, PersonRow.id.in_(sorted(person_ids) or ["__none__"]))
            .all()
        )
        person_by_id = {p.id: p for p in people_rows}

        out = []
        for ov in overrides:
            asset_raw, asset_canon = _id_raw_and_canon(sid, ov.asset_id)
            asset = asset_by_id.get(str(ov.asset_id))
            face = face_by_key.get((str(ov.asset_id), str(ov.cluster_id), str(ov.figure_id)))

            face_pid = str(face.person_id) if face and face.person_id else None
            override_pid = str(ov.override_person_id) if ov.override_person_id else None
            face_person = person_by_id.get(face_pid) if face_pid else None
            override_person = person_by_id.get(override_pid) if override_pid else None

            out.append(
                {
                    "space_id": sid,
                    "asset_id": asset_raw or str(ov.asset_id),
                    "asset_id_canon": asset_canon or str(ov.asset_id),
                    "asset_url": (_asset_url(asset, expires_s=_ASSET_DEFAULT_TTL_S) if (include_asset_url and asset) else None),
                    "caption": (asset.caption if asset else None),
                    "cluster_id": str(ov.cluster_id),
                    "figure_id": str(ov.figure_id),
                    "face_person_id": face_pid,
                    "face_person_display_name": (face_person.display_name if face_person else None),
                    "override_person_id": override_pid,
                    "override_person_display_name": (override_person.display_name if override_person else None),
                    "override_excluded": bool(ov.excluded),
                    "override_note": ov.note,
                    "created_at": ov.created_at,
                    "updated_at": ov.updated_at,
                }
            )

        return {"ok": True, "space_id": sid, "results": out}


@router.get("/people", responses={200: {"model": PeopleListResponse}})
def list_people(
    request: Request,
    include_assets: bool = Query(False),
    limit: int = Query(100, ge=1, le=500),
    sctx: SpaceAuthContext = Depends(require_space_role("viewer")),
):
    sid = sctx.space_id

    with get_session() as db:
        rows = (
            db.query(PersonClusterRow)
            .filter(PersonClusterRow.space_id == sid)
            .order_by(
                PersonClusterRow.face_count.desc(),
                PersonClusterRow.image_count.desc(),
                PersonClusterRow.cluster_id.desc(),
            )
            .limit(limit)
            .all()
        )

        cluster_ids = [r.cluster_id for r in rows]
        links = (
            db.query(PersonClusterLinkRow)
            .filter(PersonClusterLinkRow.space_id == sid, PersonClusterLinkRow.cluster_id.in_(cluster_ids))
            .all()
        )
        link_by_cluster = {l.cluster_id: l for l in links}

        person_ids = set()
        for r in rows:
            if r.person_id:
                person_ids.add(str(r.person_id))
        for l in links:
            if l.person_id:
                person_ids.add(str(l.person_id))

        pid_map = resolve_merged_person_ids(db, space_id=sid, person_ids=list(person_ids))
        root_ids = set([v for v in pid_map.values() if (v or "").strip()])
        all_ids = sorted(set(list(person_ids)) | root_ids)

        people_rows = (
            db.query(PersonRow)
            .filter(PersonRow.space_id == sid, PersonRow.id.in_(all_ids or ["__none__"]))
            .all()
        )
        person_by_id = {p.id: p for p in people_rows}

        people = []
        for r in rows:
            cover_url = None
            if r.cover_uri:
                # best-effort to resolve (supports oss://, local ref)
                cover_url = resolve_media_ref_to_url(r.cover_uri, expires_s=_ASSET_DEFAULT_TTL_S) or r.cover_uri

            link = link_by_cluster.get(r.cluster_id)
            default_pid = str(r.person_id) if r.person_id else None
            mapped_pid = str(link.person_id) if (link and link.person_id) else None
            effective_pid = mapped_pid or default_pid
            effective_root = resolve_merged_person_id(db, space_id=sid, person_id=effective_pid) if effective_pid else None
            effective_person = person_by_id.get(effective_root) if effective_root else None

            obj = {
                "space_id": sid,
                "cluster_id": r.cluster_id,
                "label": r.label,
                # English: provider-derived stable id for this cluster
                "default_person_id": default_pid,
                # English: middle-layer mapping (what RAG / UI should use)
                "person_id": effective_root,
                "person_id_raw": effective_pid,
                "person_display_name": (effective_person.display_name if effective_person else None),
                "mapping_locked": (bool(link.is_locked) if link else False),
                "cover_uri": r.cover_uri,
                "cover_url": cover_url,
                "face_count": r.face_count,
                "image_count": r.image_count,
            }

            if include_assets:
                links = (
                    db.query(AssetPersonRow)
                    .filter(
                        AssetPersonRow.space_id == sid,
                        AssetPersonRow.person_id.in_(sorted(list(list_merged_member_person_ids(db, space_id=sid, root_person_id=effective_root))) or ["__none__"]),
                        AssetPersonRow.source == "face",
                    )
                    .limit(50)
                    .all()
                )
                obj["assets"] = [{"asset_id": x.asset_id, "confidence": x.confidence, "source": x.source} for x in links]

            people.append(obj)

        return {"ok": True, "space_id": sid, "results": people}


# -------------------------
# Canonical Persons (middle-layer)
# -------------------------
class PersonCreateRequest(BaseModel):
    display_name: str = Field(min_length=1, max_length=200)
    aliases: List[str] = Field(default_factory=list)
    metadata_json: Optional[str] = None


class PersonUpdateRequest(BaseModel):
    display_name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    aliases: Optional[List[str]] = None
    metadata_json: Optional[str] = None


@router.get("/persons", responses={200: {"model": PersonsListResponse}})
def list_canonical_persons(
    request: Request,
    include_merged: bool = Query(False, description="English: include merged/source people"),
    q: Optional[str] = Query(None, description="Optional substring search on display_name/aliases"),
    limit: int = Query(200, ge=1, le=1000),
    sctx: SpaceAuthContext = Depends(require_space_role("viewer")),
):
    """Chinese:
    返回 space 内的“人物实体”(people 表)。这是你要作为 RAG / UI 的主入口。
    """
    sid = sctx.space_id

    qn = (q or "").strip().lower()

    with get_session() as db:
        people_q = db.query(PersonRow).filter(PersonRow.space_id == sid)
        if not include_merged:
            people_q = people_q.filter(PersonRow.merged_into_person_id.is_(None))

        rows = (
            people_q.order_by(PersonRow.updated_at.desc(), PersonRow.created_at.desc())
            .limit(limit)
            .all()
        )

        out = []
        for p in rows:
            aliases = []
            try:
                aliases = json.loads(p.aliases_json or "[]") or []
            except Exception:
                aliases = []

            if qn:
                hay = (p.display_name or "").lower() + " " + " ".join([str(x).lower() for x in aliases])
                if qn not in hay:
                    continue

            out.append(
                {
                    "id": p.id,
                    "space_id": sid,
                    "display_name": p.display_name,
                    "aliases": aliases,
                    "metadata_json": p.metadata_json,
                    "created_at": p.created_at,
                    "updated_at": p.updated_at,
                    "merged_into_person_id": (p.merged_into_person_id or None),
                }
            )

        return {"ok": True, "space_id": sid, "results": out}


@router.post("/persons", responses={200: {"model": PersonIdResponse}})
def create_canonical_person(
    req: PersonCreateRequest,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_space_role_strict("editor")),
):
    sid = sctx.space_id
    pid = _new_person_id(sid)
    aliases_json = json.dumps(list(dict.fromkeys([a.strip() for a in (req.aliases or []) if a.strip()])), ensure_ascii=False)

    with get_session() as db:
        db.add(
            PersonRow(
                id=pid,
                space_id=sid,
                display_name=req.display_name.strip(),
                aliases_json=aliases_json,
                metadata_json=req.metadata_json or "{}",
            )
        )
        db.commit()
        _people_vec_upsert_best_effort(sid, [pid])
        return {"ok": True, "space_id": sid, "person_id": pid}


@router.patch("/persons/{person_id}", responses={200: {"model": PersonIdResponse}})
def update_canonical_person(
    person_id: str,
    req: PersonUpdateRequest,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_space_role_strict("editor")),
):
    sid = sctx.space_id
    pid = canonical_person_id_simple(sid, person_id)

    with get_session() as db:
        p = db.query(PersonRow).filter(PersonRow.space_id == sid, PersonRow.id == pid).one_or_none()
        if not p:
            raise HTTPException(status_code=404, detail="Person not found")

        # English: If this person is merged, update the root vector, because root vectors include
        # merged member names/aliases.
        root_pid = resolve_merged_person_id(db, space_id=sid, person_id=pid) or pid

        if req.display_name is not None:
            p.display_name = req.display_name.strip()

        if req.aliases is not None:
            aliases = [a.strip() for a in (req.aliases or []) if a.strip()]
            # English: de-dup, keep order
            aliases = list(dict.fromkeys(aliases))
            p.aliases_json = json.dumps(aliases, ensure_ascii=False)

        if req.metadata_json is not None:
            p.metadata_json = req.metadata_json

        db.commit()
        _people_vec_upsert_best_effort(sid, [str(root_pid)])
        return {"ok": True, "space_id": sid, "person_id": pid}


@router.get("/persons/{person_id}/assets", responses={200: {"model": CanonicalPersonAssetsResponse}})
def list_canonical_person_assets(
    person_id: str,
    request: Request,
    include_merged: bool = Query(True, description="English: include merged/source people (recommended)"),
    limit: int = Query(200, ge=1, le=2000),
    with_urls: bool = Query(True, description="English: include signed/accessible url for each asset"),
    expires_s: int = Query(_ASSET_DEFAULT_TTL_S, ge=60, le=7 * 24 * 3600),
    sctx: SpaceAuthContext = Depends(require_space_role("viewer")),
):
    """Chinese:
    返回一个 canonical person 在 asset_people 表里关联的所有 asset。

    这是为“手动标注人物(ManualTag)”而设计的正确接口：
    - /people/{cluster_id}/assets 是早期基于 provider cluster 的历史接口，只能覆盖 asset_faces。
    - 这个新接口覆盖 manual 标签（asset_people），同时也能包含 face/nlp 等来源写入的 asset_people。

    兼容性策略：
    - 原有 /people/{cluster_id}/assets 保持不动。
    - 前端可逐步迁移到此接口（phase2/后续）。
    """

    sid = sctx.space_id
    requested_pid = canonical_person_id_simple(sid, person_id)

    def _parse_meta(meta_json: Optional[str]):
        if not meta_json:
            return None
        try:
            return json.loads(meta_json)
        except Exception:
            return None

    # Priority: manual > face > nlp > others
    src_pri = {
        "manual:override": 400,
        "manual": 300,
        "face": 200,
        "nlp": 100,
    }

    with get_session() as db:
        root_pid = resolve_merged_person_id(db, space_id=sid, person_id=requested_pid) or requested_pid

        person_ids = [root_pid]
        if include_merged:
            try:
                extra = list_merged_member_person_ids(db, space_id=sid, root_person_id=root_pid) or []
                person_ids = list(dict.fromkeys([root_pid, *extra]))
            except Exception:
                person_ids = [root_pid]

        # Pull links from asset_people and join asset for details.
        rows = (
            db.query(AssetRow, AssetPersonRow)
            .join(AssetPersonRow, AssetPersonRow.asset_id == AssetRow.id)
            .filter(
                AssetRow.space_id == sid,
                AssetPersonRow.space_id == sid,
                AssetPersonRow.person_id.in_(person_ids),
            )
            .order_by(AssetRow.captured_at.desc(), AssetRow.created_at.desc())
            .limit(limit * 10)
            .all()
        )

        # Aggregate by asset_id (one asset may have multiple sources/links).
        by_asset = {}
        order = []

        for a, link in rows:
            aid = a.id
            if aid not in by_asset:
                order.append(aid)
                by_asset[aid] = {
                    "asset_id": aid,
                    "document_id": a.document_id,
                    "caption": a.caption,
                    "path": a.path,
                    "mime": a.mime,
                    "sha256": a.sha256,
                    "created_at": a.created_at,
                    "captured_at": a.captured_at,
                    "storage_backend": a.storage_backend,
                    "oss_bucket": a.oss_bucket,
                    "oss_key": a.oss_key,
                    "url": None,
                    "best_source": None,
                    "best_confidence": None,
                    "links": [],
                }
                if with_urls:
                    by_asset[aid]["url"] = asset_best_url(a, expires_s=expires_s, backend_prefix=_ASSET_BACKEND_PREFIX)

            by_asset[aid]["links"].append(
                {
                    "person_id": link.person_id,
                    "source": link.source,
                    "confidence": float(link.confidence or 0.0),
                    "meta_json": link.meta_json,
                    "meta": _parse_meta(link.meta_json),
                    "tagged_at": link.created_at,
                }
            )

        results = []
        for aid in order:
            item = by_asset[aid]

            # Best link heuristic: source priority first, then confidence.
            best = None
            best_score = -1.0
            for l in item.get("links") or []:
                p = float(src_pri.get(str(l.get("source") or ""), 0))
                c = float(l.get("confidence") or 0.0)
                score = p + c
                if score > best_score:
                    best_score = score
                    best = l

            if best:
                item["best_source"] = best.get("source")
                item["best_confidence"] = best.get("confidence")

            results.append(item)
            if len(results) >= limit:
                break

        return {
            "ok": True,
            "space_id": sid,
            "person_id": root_pid,
            "requested_person_id": requested_pid,
            "include_merged": include_merged,
            "person_ids": person_ids,
            "limit": limit,
            "with_urls": with_urls,
            "expires_s": expires_s,
            "results": results,
        }


def _move_document_people_refs_to_person(db, *, space_id: str, old_person_id: str, new_person_id: str) -> dict:
    """English: Move document_people rows from old_person_id to new_person_id safely."""
    rows = (
        db.query(DocumentPersonRow)
        .filter(
            DocumentPersonRow.space_id == space_id,
            DocumentPersonRow.person_id == old_person_id,
        )
        .all()
    )

    moved = 0
    for r in rows:
        stmt = sqlite_insert(DocumentPersonRow.__table__).values(
            space_id=space_id,
            document_id=r.document_id,
            person_id=new_person_id,
            source=r.source,
            confidence=r.confidence,
            meta_json=r.meta_json,
            created_at=r.created_at,
        ).on_conflict_do_update(
            index_elements=["document_id", "person_id", "source"],
            set_={
                "confidence": r.confidence,
                "meta_json": r.meta_json,
            },
        )
        db.execute(stmt)
        moved += 1

    deleted = (
        db.query(DocumentPersonRow)
        .filter(
            DocumentPersonRow.space_id == space_id,
            DocumentPersonRow.person_id == old_person_id,
        )
        .delete(synchronize_session=False)
    )

    return {"moved": moved, "deleted_old": int(deleted or 0)}


def _move_person_relation_refs_to_person(db, *, space_id: str, old_person_id: str, new_person_id: str) -> dict:
    """English: Move person_relations edges from old_person_id to new_person_id safely.

    If an edge would become self-referential after reassignment, we drop it.
    If the target edge already exists, we update the existing edge instead of creating duplicates.
    """
    rows = (
        db.query(PersonRelationRow)
        .filter(
            PersonRelationRow.space_id == space_id,
            or_(
                PersonRelationRow.src_person_id == old_person_id,
                PersonRelationRow.dst_person_id == old_person_id,
            ),
        )
        .all()
    )

    moved = 0
    skipped_self_edges = 0
    now = datetime.utcnow()

    for r in rows:
        new_src = new_person_id if r.src_person_id == old_person_id else r.src_person_id
        new_dst = new_person_id if r.dst_person_id == old_person_id else r.dst_person_id

        # English: Avoid creating meaningless self relations such as A parent_of A.
        if new_src == new_dst:
            skipped_self_edges += 1
            continue

        stmt = sqlite_insert(PersonRelationRow.__table__).values(
            space_id=space_id,
            src_person_id=new_src,
            relation_type=r.relation_type,
            dst_person_id=new_dst,
            source=r.source,
            confidence=r.confidence,
            note=r.note,
            metadata_json=r.metadata_json,
            created_by_user_id=r.created_by_user_id,
            created_at=r.created_at,
            updated_at=now,
        ).on_conflict_do_update(
            index_elements=["space_id", "src_person_id", "relation_type", "dst_person_id"],
            set_={
                "source": r.source,
                "confidence": r.confidence,
                "note": r.note,
                "metadata_json": r.metadata_json,
                "created_by_user_id": r.created_by_user_id,
                "updated_at": now,
            },
        )
        db.execute(stmt)
        moved += 1

    deleted = (
        db.query(PersonRelationRow)
        .filter(
            PersonRelationRow.space_id == space_id,
            or_(
                PersonRelationRow.src_person_id == old_person_id,
                PersonRelationRow.dst_person_id == old_person_id,
            ),
        )
        .delete(synchronize_session=False)
    )

    return {
        "moved": moved,
        "deleted_old": int(deleted or 0),
        "skipped_self_edges": skipped_self_edges,
    }


@router.delete("/persons/{person_id}", responses={200: {"model": PersonDeleteResponse}})
def delete_canonical_person(
    person_id: str,
    request: Request,
    dry_run: bool = Query(True, description="English: If True, only return what would be deleted/updated"),
    force: bool = Query(False, description="English: If True, delete even if referenced (will clear or reassign links)"),
    sctx: SpaceAuthContext = Depends(require_space_role_strict("editor")),
):
    """Delete a canonical person (people table).

    Behavior:
    - dry_run=true (default): returns the impact summary only, no changes.
    - force=false (default): orphan-only deletion (no references, not a merge target).
    - If the person is a merged source (merged_into_person_id is set), deletion will reassign references
      to its root target automatically to keep data consistent.
    """
    sid = sctx.space_id
    pid = canonical_person_id_simple(sid, person_id)

    with get_session() as db:
        p = db.query(PersonRow).filter(PersonRow.space_id == sid, PersonRow.id == pid).one_or_none()
        if not p:
            raise HTTPException(status_code=404, detail="Person not found")

        # English: Determine root (effective person id).
        root = resolve_merged_person_id(db, space_id=sid, person_id=pid) or pid

        # English: Compute current references.
        children_cnt = (
            db.query(PersonRow)
            .filter(PersonRow.space_id == sid, PersonRow.merged_into_person_id == pid)
            .count()
        )
        asset_people_cnt = (
            db.query(AssetPersonRow)
            .filter(AssetPersonRow.space_id == sid, AssetPersonRow.person_id == pid)
            .count()
        )
        document_people_cnt = (
            db.query(DocumentPersonRow)
            .filter(DocumentPersonRow.space_id == sid, DocumentPersonRow.person_id == pid)
            .count()
        )
        person_relations_cnt = (
            db.query(PersonRelationRow)
            .filter(
                PersonRelationRow.space_id == sid,
                or_(
                    PersonRelationRow.src_person_id == pid,
                    PersonRelationRow.dst_person_id == pid,
                ),
            )
            .count()
        )
        space_members_cnt = (
            db.query(SpaceMemberRow)
            .filter(SpaceMemberRow.space_id == sid, SpaceMemberRow.self_person_id == pid)
            .count()
        )
        cluster_links_cnt = (
            db.query(PersonClusterLinkRow)
            .filter(PersonClusterLinkRow.space_id == sid, PersonClusterLinkRow.person_id == pid)
            .count()
        )
        faces_cnt = (
            db.query(AssetFaceRow)
            .filter(AssetFaceRow.space_id == sid, AssetFaceRow.person_id == pid)
            .count()
        )
        overrides_cnt = (
            db.query(AssetFaceOverrideRow)
            .filter(AssetFaceOverrideRow.space_id == sid, AssetFaceOverrideRow.override_person_id == pid)
            .count()
        )
        # English: Count provider-default references from synced person_clusters table.
        cluster_default_cnt = (
            db.query(PersonClusterRow)
            .filter(PersonClusterRow.space_id == sid, PersonClusterRow.person_id == pid)
            .count()
        )

        summary = {
            "person_id": pid,
            "root_person_id": root,
            "is_merged_source": bool((p.merged_into_person_id or "").strip()),
            "merge_children_count": int(children_cnt),
            "asset_people_refs": int(asset_people_cnt),
            "document_people_refs": int(document_people_cnt),
            "person_relation_refs": int(person_relations_cnt),
            "space_member_self_refs": int(space_members_cnt),
            "cluster_link_refs": int(cluster_links_cnt),
            "asset_face_refs": int(faces_cnt),
            "override_refs": int(overrides_cnt),
            "cluster_default_refs": int(cluster_default_cnt),
        }

        if dry_run:
            return {"ok": True, "space_id": sid, "deleted": False, "mode": "dry_run", **summary}

        # ------------------------------------------------------------
        # Case A: deleting a merged source person (pid -> root).
        # We reassign references to root and then delete pid row.
        # ------------------------------------------------------------
        if root != pid:
            ensure_person_row_simple(db, space_id=sid, person_id=root, display_name=None)
            db.flush()

            cleanup = {
                "asset_people": {"moved": 0, "deleted_old": 0},
                "document_people": {"moved": 0, "deleted_old": 0},
                "person_relations": {"moved": 0, "deleted_old": 0, "skipped_self_edges": 0},
                "space_members_reassigned": 0,
                "merge_children_reassigned": 0,
                "cluster_links_reassigned": 0,
                "asset_faces_reassigned": 0,
                "asset_face_overrides_reassigned": 0,
                "cluster_defaults_reassigned": 0,
            }

            # Upsert AssetPersonRow -> root to avoid unique constraint conflicts.
            rows = (
                db.query(AssetPersonRow)
                .filter(AssetPersonRow.space_id == sid, AssetPersonRow.person_id == pid)
                .all()
            )

            for r in rows:
                stmt = sqlite_insert(AssetPersonRow.__table__).values(
                    space_id=sid,
                    asset_id=r.asset_id,
                    person_id=root,
                    source=r.source,
                    confidence=r.confidence,
                    meta_json=r.meta_json,
                    created_at=r.created_at,
                ).on_conflict_do_update(
                    index_elements=["asset_id", "person_id", "source"],
                    set_={
                        "confidence": r.confidence,
                        "meta_json": r.meta_json,
                    },
                )
                db.execute(stmt)
                cleanup["asset_people"]["moved"] += 1

            # Delete old AssetPersonRow references to pid.
            deleted_asset_people = db.query(AssetPersonRow).filter(
                AssetPersonRow.space_id == sid, AssetPersonRow.person_id == pid
            ).delete(synchronize_session=False)
            cleanup["asset_people"]["deleted_old"] = int(deleted_asset_people or 0)

            # Move other FK-backed references.
            cleanup["document_people"] = _move_document_people_refs_to_person(
                db,
                space_id=sid,
                old_person_id=pid,
                new_person_id=root,
            )
            cleanup["person_relations"] = _move_person_relation_refs_to_person(
                db,
                space_id=sid,
                old_person_id=pid,
                new_person_id=root,
            )

            cleanup["space_members_reassigned"] = int(
                db.query(SpaceMemberRow)
                .filter(SpaceMemberRow.space_id == sid, SpaceMemberRow.self_person_id == pid)
                .update({SpaceMemberRow.self_person_id: root}, synchronize_session=False)
                or 0
            )

            cleanup["merge_children_reassigned"] = int(
                db.query(PersonRow)
                .filter(PersonRow.space_id == sid, PersonRow.merged_into_person_id == pid)
                .update({PersonRow.merged_into_person_id: root}, synchronize_session=False)
                or 0
            )

            cleanup["cluster_links_reassigned"] = int(
                db.query(PersonClusterLinkRow)
                .filter(PersonClusterLinkRow.space_id == sid, PersonClusterLinkRow.person_id == pid)
                .update({PersonClusterLinkRow.person_id: root}, synchronize_session=False)
                or 0
            )

            cleanup["asset_faces_reassigned"] = int(
                db.query(AssetFaceRow)
                .filter(AssetFaceRow.space_id == sid, AssetFaceRow.person_id == pid)
                .update({AssetFaceRow.person_id: root}, synchronize_session=False)
                or 0
            )

            cleanup["asset_face_overrides_reassigned"] = int(
                db.query(AssetFaceOverrideRow)
                .filter(AssetFaceOverrideRow.space_id == sid, AssetFaceOverrideRow.override_person_id == pid)
                .update({AssetFaceOverrideRow.override_person_id: root}, synchronize_session=False)
                or 0
            )

            cleanup["cluster_defaults_reassigned"] = int(
                db.query(PersonClusterRow)
                .filter(PersonClusterRow.space_id == sid, PersonClusterRow.person_id == pid)
                .update({PersonClusterRow.person_id: root}, synchronize_session=False)
                or 0
            )

            # Finally delete the person row.
            db.delete(p)
            db.commit()

            # English: Update people vector index.
            _people_vec_delete_best_effort(sid, [pid])
            _people_vec_upsert_best_effort(sid, [str(root)])

            return {
                "ok": True,
                "space_id": sid,
                "deleted": True,
                "mode": "delete_merged_source_reassign",
                "cleanup": cleanup,
                **summary,
            }

        # ------------------------------------------------------------
        # Case B: deleting a root person.
        # Default: orphan-only; force=true clears links and unmerges children.
        # ------------------------------------------------------------
        if children_cnt > 0 and not force:
            raise HTTPException(
                status_code=400,
                detail="Person is a merge target (others merged into it). Undo merges first or use force=true.",
            )

        has_refs = any(
            int(x or 0) > 0
            for x in (
                asset_people_cnt,
                document_people_cnt,
                person_relations_cnt,
                space_members_cnt,
                cluster_links_cnt,
                faces_cnt,
                overrides_cnt,
                cluster_default_cnt,
            )
        )
        if has_refs and not force:
            raise HTTPException(
                status_code=400,
                detail="Person is not orphan. Use dry_run=true to inspect, or force=true to delete and clear links.",
            )

        cleanup = {
            "children_unmerged": 0,
            "asset_people_deleted": 0,
            "document_people_deleted": 0,
            "person_relations_deleted": 0,
            "space_members_cleared": 0,
            "cluster_links_deleted": 0,
            "asset_faces_cleared": 0,
            "asset_face_overrides_cleared": 0,
            "cluster_defaults_cleared": 0,
        }
        child_ids: List[str] = []
        if force:
            # Unmerge children to avoid dangling merged_into pointers.
            if children_cnt > 0:
                child_ids = [
                    str(x)
                    for (x,) in db.query(PersonRow.id)
                    .filter(PersonRow.space_id == sid, PersonRow.merged_into_person_id == pid)
                    .all()
                ]
                cleanup["children_unmerged"] = int(
                    db.query(PersonRow)
                    .filter(PersonRow.space_id == sid, PersonRow.merged_into_person_id == pid)
                    .update({PersonRow.merged_into_person_id: None}, synchronize_session=False)
                    or 0
                )

            # Remove/clear FK-backed references.
            cleanup["space_members_cleared"] = int(
                db.query(SpaceMemberRow)
                .filter(SpaceMemberRow.space_id == sid, SpaceMemberRow.self_person_id == pid)
                .update({SpaceMemberRow.self_person_id: None}, synchronize_session=False)
                or 0
            )

            cleanup["person_relations_deleted"] = int(
                db.query(PersonRelationRow)
                .filter(
                    PersonRelationRow.space_id == sid,
                    or_(
                        PersonRelationRow.src_person_id == pid,
                        PersonRelationRow.dst_person_id == pid,
                    ),
                )
                .delete(synchronize_session=False)
                or 0
            )

            cleanup["document_people_deleted"] = int(
                db.query(DocumentPersonRow)
                .filter(DocumentPersonRow.space_id == sid, DocumentPersonRow.person_id == pid)
                .delete(synchronize_session=False)
                or 0
            )

            cleanup["asset_people_deleted"] = int(
                db.query(AssetPersonRow)
                .filter(AssetPersonRow.space_id == sid, AssetPersonRow.person_id == pid)
                .delete(synchronize_session=False)
                or 0
            )

            cleanup["cluster_links_deleted"] = int(
                db.query(PersonClusterLinkRow)
                .filter(PersonClusterLinkRow.space_id == sid, PersonClusterLinkRow.person_id == pid)
                .delete(synchronize_session=False)
                or 0
            )

            # Clear non-FK/cached references to avoid stale UI data.
            cleanup["asset_faces_cleared"] = int(
                db.query(AssetFaceRow)
                .filter(AssetFaceRow.space_id == sid, AssetFaceRow.person_id == pid)
                .update({AssetFaceRow.person_id: None}, synchronize_session=False)
                or 0
            )

            # English: When deleting a person, clear both override_person_id and excluded to avoid "silent exclusion" leftovers.
            cleanup["asset_face_overrides_cleared"] = int(
                db.query(AssetFaceOverrideRow)
                .filter(
                    AssetFaceOverrideRow.space_id == sid,
                    AssetFaceOverrideRow.override_person_id == pid,
                )
                .update(
                    {
                        AssetFaceOverrideRow.override_person_id: None,
                        AssetFaceOverrideRow.excluded: False,
                        AssetFaceOverrideRow.updated_at: datetime.utcnow(),
                    },
                    synchronize_session=False,
                )
                or 0
            )

            cleanup["cluster_defaults_cleared"] = int(
                db.query(PersonClusterRow)
                .filter(PersonClusterRow.space_id == sid, PersonClusterRow.person_id == pid)
                .update({PersonClusterRow.person_id: None}, synchronize_session=False)
                or 0
            )

        db.delete(p)
        db.commit()

        # English: Update people vector index.
        _people_vec_delete_best_effort(sid, [pid])
        if child_ids:
            _people_vec_upsert_best_effort(sid, child_ids)

        return {
            "ok": True,
            "space_id": sid,
            "deleted": True,
            "mode": "delete_root",
            "children_unmerged": cleanup["children_unmerged"],
            "cleanup": cleanup,
            **summary,
        }

# -------------------------
# Cluster -> Person mapping (middle-layer)
# -------------------------
class AssignClusterPersonRequest(BaseModel):
    person_id: Optional[str] = None
    display_name: Optional[str] = None
    lock_mapping: bool = True


@router.post("/people/{cluster_id}/assign", responses={200: {"model": ClusterAssignResponse}})
def assign_cluster_to_person(
    cluster_id: str,
    req: AssignClusterPersonRequest,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_space_role_strict("editor")),
):
    """Chinese:
    把一个 provider cluster 映射到某个 canonical person。
    - 不会改云端 cluster。
    - 会更新本地 asset_faces.person_id (仅对未被 override 的 face)。
    - 会重建 asset_people(source='face')，保证 RAG 用的是 middle-layer 的结果。
    """
    sid = sctx.space_id

    with get_session() as db:
        # Determine target person id
        if req.person_id:
            pid = canonical_person_id_simple(sid, req.person_id)
            ensure_person_row_simple(db, space_id=sid, person_id=pid, display_name=req.display_name)
        else:
            pid = _new_person_id(sid)
            db.add(PersonRow(id=pid, space_id=sid, display_name=(req.display_name or "Unnamed").strip()))

        db.flush()

        # Upsert cluster link
        link = (
            db.query(PersonClusterLinkRow)
            .filter(PersonClusterLinkRow.space_id == sid, PersonClusterLinkRow.cluster_id == cluster_id)
            .one_or_none()
        )
        if not link:
            link = PersonClusterLinkRow(space_id=sid, cluster_id=cluster_id, person_id=pid, is_locked=bool(req.lock_mapping))
            db.add(link)
        else:
            link.person_id = pid
            link.is_locked = bool(req.lock_mapping)

        # Update asset_faces for this cluster where there is NO per-face override
        stmt_upd = text(
            """
            UPDATE asset_faces
            SET person_id = :pid
            WHERE space_id = :sid AND cluster_id = :cid
              AND NOT EXISTS (
                SELECT 1 FROM asset_face_overrides o
                WHERE o.space_id = asset_faces.space_id
                  AND o.asset_id = asset_faces.asset_id
                  AND o.cluster_id = asset_faces.cluster_id
                  AND o.figure_id = asset_faces.figure_id
                  AND (o.excluded = 1 OR (o.override_person_id IS NOT NULL AND o.override_person_id != ''))
              )
            """
        )
        res = db.execute(stmt_upd, {"sid": sid, "cid": cluster_id, "pid": pid})
        updated_faces = int(getattr(res, "rowcount", 0) or 0)

        # Rebuild derived asset_people(source='face') for all assets in this cluster
        asset_ids = [
            r[0]
            for r in (
                db.query(AssetFaceRow.asset_id)
                .filter(AssetFaceRow.space_id == sid, AssetFaceRow.cluster_id == cluster_id)
                .distinct()
                .all()
            )
        ]
        rebuilt = rebuild_face_asset_people_for_assets(db, space_id=sid, asset_ids=asset_ids)

        db.commit()
        _people_vec_upsert_best_effort(sid, [str(pid)])
        return {
            "ok": True,
            "space_id": sid,
            "cluster_id": cluster_id,
            "person_id": pid,
            "faces_updated": updated_faces,
            "assets_rebuilt": len(asset_ids),
            "asset_people_inserted": rebuilt,
        }


@router.delete("/people/{cluster_id}/assign", responses={200: {"model": ClusterUnassignResponse}})
def unassign_cluster_person(
    cluster_id: str,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_space_role_strict("editor")),
):
    """Chinese: 删除 middle-layer mapping，恢复到 provider 默认 person_id。"""
    sid = sctx.space_id

    with get_session() as db:
        cluster = (
            db.query(PersonClusterRow)
            .filter(PersonClusterRow.space_id == sid, PersonClusterRow.cluster_id == cluster_id)
            .one_or_none()
        )
        if not cluster or not cluster.person_id:
            raise HTTPException(status_code=404, detail="Cluster not found")

        default_pid = str(cluster.person_id)

        db.query(PersonClusterLinkRow).filter(
            PersonClusterLinkRow.space_id == sid, PersonClusterLinkRow.cluster_id == cluster_id
        ).delete(synchronize_session=False)

        stmt_upd = text(
            """
            UPDATE asset_faces
            SET person_id = :pid
            WHERE space_id = :sid AND cluster_id = :cid
              AND NOT EXISTS (
                SELECT 1 FROM asset_face_overrides o
                WHERE o.space_id = asset_faces.space_id
                  AND o.asset_id = asset_faces.asset_id
                  AND o.cluster_id = asset_faces.cluster_id
                  AND o.figure_id = asset_faces.figure_id
                  AND (o.excluded = 1 OR (o.override_person_id IS NOT NULL AND o.override_person_id != ''))
              )
            """
        )
        res = db.execute(stmt_upd, {"sid": sid, "cid": cluster_id, "pid": default_pid})
        updated_faces = int(getattr(res, "rowcount", 0) or 0)

        asset_ids = [
            r[0]
            for r in (
                db.query(AssetFaceRow.asset_id)
                .filter(AssetFaceRow.space_id == sid, AssetFaceRow.cluster_id == cluster_id)
                .distinct()
                .all()
            )
        ]
        rebuilt = rebuild_face_asset_people_for_assets(db, space_id=sid, asset_ids=asset_ids)

        db.commit()
        return {
            "ok": True,
            "space_id": sid,
            "cluster_id": cluster_id,
            "default_person_id": default_pid,
            "faces_updated": updated_faces,
            "assets_rebuilt": len(asset_ids),
            "asset_people_inserted": rebuilt,
        }


# -------------------------
# Per-face overrides
# -------------------------
class FaceOverrideRequest(BaseModel):
    excluded: bool = False
    override_person_id: Optional[str] = None
    note: Optional[str] = None


@router.put("/asset-faces/{asset_id}/{cluster_id}/{figure_id}/override", responses={200: {"model": FaceOverrideResponse}})
def upsert_face_override(
    asset_id: str,
    cluster_id: str,
    figure_id: str,
    req: FaceOverrideRequest,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_space_role_strict("editor")),
):
    sid = sctx.space_id
    asset_id_raw, asset_id_canon = _id_raw_and_canon(sid, asset_id)

    with get_session() as db:
        opid = (req.override_person_id or "").strip()
        if opid:
            opid = canonical_person_id_simple(sid, opid)
            ensure_person_row_simple(db, space_id=sid, person_id=opid, display_name=None)

        # upsert override row
        stmt = (
            sqlite_insert(AssetFaceOverrideRow.__table__)
            .values(
                space_id=sid,
                asset_id=asset_id_canon,
                cluster_id=cluster_id,
                figure_id=str(figure_id),
                override_person_id=(opid or None),
                excluded=bool(req.excluded),
                note=req.note,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            .on_conflict_do_update(
                index_elements=["space_id", "asset_id", "cluster_id", "figure_id"],
                set_={
                    "override_person_id": (opid or None),
                    "excluded": bool(req.excluded),
                    "note": req.note,
                    "updated_at": datetime.utcnow(),
                },
            )
        )
        db.execute(stmt)

        # apply to asset_faces
        face = (
            db.query(AssetFaceRow)
            .filter(
                AssetFaceRow.space_id == sid,
                AssetFaceRow.asset_id == asset_id_canon,
                AssetFaceRow.cluster_id == cluster_id,
                AssetFaceRow.figure_id == str(figure_id),
            )
            .one_or_none()
        )

        # NEW: do not silently succeed when face row is missing
        if not face:
            raise HTTPException(
                status_code=404,
                detail={
                    "message": "AssetFaceRow not found for (space_id, asset_id, cluster_id, figure_id). "
                               "Check GET /v1/assets/{asset_id}/faces and copy cluster_id/figure_id exactly.",
                    "space_id": sid,
                    "asset_id_canon": asset_id_canon,
                    "cluster_id": cluster_id,
                    "figure_id": str(figure_id),
                },
            )

        # NEW: compute effective_pid for the "no override" case (restore mapping)
        cluster = (
            db.query(PersonClusterRow)
            .filter(PersonClusterRow.space_id == sid, PersonClusterRow.cluster_id == cluster_id)
            .one_or_none()
        )
        default_pid = str(cluster.person_id) if cluster and cluster.person_id else None

        link = (
            db.query(PersonClusterLinkRow)
            .filter(PersonClusterLinkRow.space_id == sid, PersonClusterLinkRow.cluster_id == cluster_id)
            .one_or_none()
        )
        effective_pid = str(link.person_id) if link and link.person_id else default_pid

        # NEW: decide the new person_id for this face
        if req.excluded:
            new_pid = None
        elif opid:
            new_pid = opid
        else:
            # Treat "excluded=false and override_person_id empty" as restoring effective mapping
            new_pid = effective_pid

        if face.person_id != new_pid:
            face.person_id = new_pid

        # NEW: autoflush=False globally, so flush before rebuild reads asset_faces
        db.flush()

        rebuilt = rebuild_face_asset_people_for_assets(db, space_id=sid, asset_ids=[asset_id_canon])
        db.commit()

        return {
            "ok": True,
            "space_id": sid,
            "asset_id": asset_id_raw or asset_id,
            "cluster_id": cluster_id,
            "figure_id": str(figure_id),
            "face_person_id": new_pid,
            "asset_people_inserted": rebuilt,
        }


@router.delete("/asset-faces/{asset_id}/{cluster_id}/{figure_id}/override", responses={200: {"model": FaceOverrideResponse}})
def delete_face_override(
    asset_id: str,
    cluster_id: str,
    figure_id: str,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_space_role_strict("editor")),
):
    sid = sctx.space_id
    asset_id_raw, asset_id_canon = _id_raw_and_canon(sid, asset_id)

    with get_session() as db:
        db.query(AssetFaceOverrideRow).filter(
            AssetFaceOverrideRow.space_id == sid,
            AssetFaceOverrideRow.asset_id == asset_id_canon,
            AssetFaceOverrideRow.cluster_id == cluster_id,
            AssetFaceOverrideRow.figure_id == str(figure_id),
        ).delete(synchronize_session=False)

        # recompute face.person_id from cluster mapping
        cluster = db.query(PersonClusterRow).filter(PersonClusterRow.space_id == sid, PersonClusterRow.cluster_id == cluster_id).one_or_none()
        default_pid = str(cluster.person_id) if cluster and cluster.person_id else None
        link = db.query(PersonClusterLinkRow).filter(PersonClusterLinkRow.space_id == sid, PersonClusterLinkRow.cluster_id == cluster_id).one_or_none()
        effective_pid = str(link.person_id) if link and link.person_id else default_pid

        face = (
            db.query(AssetFaceRow)
            .filter(
                AssetFaceRow.space_id == sid,
                AssetFaceRow.asset_id == asset_id_canon,
                AssetFaceRow.cluster_id == cluster_id,
                AssetFaceRow.figure_id == str(figure_id),
            )
            .one_or_none()
        )

        # NEW: do not silently succeed when face row is missing
        if not face:
            raise HTTPException(
                status_code=404,
                detail={
                    "message": "AssetFaceRow not found for (space_id, asset_id, cluster_id, figure_id). "
                               "Check GET /v1/assets/{asset_id}/faces and copy cluster_id/figure_id exactly.",
                    "space_id": sid,
                    "asset_id_canon": asset_id_canon,
                    "cluster_id": cluster_id,
                    "figure_id": str(figure_id),
                },
            )

        face.person_id = effective_pid

        # NEW: flush before rebuild reads asset_faces
        db.flush()

        rebuilt = rebuild_face_asset_people_for_assets(db, space_id=sid, asset_ids=[asset_id_canon])
        db.commit()

        return {
            "ok": True,
            "space_id": sid,
            "asset_id": asset_id_raw or asset_id,
            "cluster_id": cluster_id,
            "figure_id": str(figure_id),
            "face_person_id": effective_pid,
            "asset_people_inserted": rebuilt,
        }


# -------------------------
# Manual person tags on assets
# -------------------------
class ManualTagRequest(BaseModel):
    person_id: Optional[str] = None
    display_name: Optional[str] = None


@router.get("/assets/{asset_id}/people", responses={200: {"model": AssetPeopleListResponse}})
def list_people_for_asset(
    asset_id: str,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_space_role_strict("viewer")),
):
    """English:
    List people tagged on an asset. With soft merge, we resolve merged ids to their effective/root person_id.
    """
    sid = sctx.space_id
    asset_id_raw, asset_id_canon = _id_raw_and_canon(sid, asset_id)
    if not asset_id_canon:
        raise HTTPException(status_code=400, detail="invalid asset_id")

    with get_session() as db:
        rows = (
            db.query(AssetPersonRow)
            .filter(AssetPersonRow.space_id == sid, AssetPersonRow.asset_id == asset_id_canon)
            .all()
        )

        pid_map = resolve_merged_person_ids(db, space_id=sid, person_ids=[str(r.person_id) for r in rows])
        effective_ids = sorted(
            {
                pid_map.get(str(r.person_id), str(r.person_id))
                for r in rows
                if (str(r.person_id or "").strip())
            }
        )

        people_rows = (
            db.query(PersonRow)
            .filter(PersonRow.space_id == sid, PersonRow.id.in_(effective_ids or ["__none__"]))
            .all()
        )
        name_map = {p.id: (p.display_name or "") for p in people_rows}

        agg = {}
        for r in rows:
            raw_pid = str(r.person_id or "").strip()
            if not raw_pid:
                continue
            eff = pid_map.get(raw_pid, raw_pid)
            src = str(r.source or "").strip() or "unknown"
            key = (eff, src)
            conf = float(r.confidence or 0.0)

            cur = agg.get(key)
            if (not cur) or conf > float(cur.get("confidence", 0.0)):
                agg[key] = {
                    "id": int(r.id) if r.id is not None else None,
                    "asset_id": r.asset_id,
                    "person_id": eff,
                    "person_id_raw": raw_pid,
                    "source": src,
                    "confidence": conf,
                    "meta": json.loads(r.meta_json or "{}") if (r.meta_json or "").strip() else {},
                    "person_display_name": name_map.get(eff, ""),
                }

        results = sorted(
            list(agg.values()),
            key=lambda x: (
                x.get("source") or "",
                x.get("person_display_name") or "",
                x.get("person_id") or "",
            ),
        )

        return {"ok": True, "space_id": sid, "asset_id": asset_id_canon, "results": results}
@router.post("/assets/{asset_id}/people/manual", responses={200: {"model": ManualTagResponse}})
def add_manual_person_tag(
    asset_id: str,
    req: ManualTagRequest,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_space_role_strict("editor")),
):
    sid = sctx.space_id
    asset_id_raw, asset_id_canon = _id_raw_and_canon(sid, asset_id)

    with get_session() as db:
        if req.person_id:
            pid = canonical_person_id_simple(sid, req.person_id)
            ensure_person_row_simple(db, space_id=sid, person_id=pid, display_name=req.display_name)
        else:
            pid = _new_person_id(sid)
            db.add(PersonRow(id=pid, space_id=sid, display_name=(req.display_name or "Unnamed").strip()))

        stmt = (
            sqlite_insert(AssetPersonRow.__table__)
            .values(
                space_id=sid,
                asset_id=asset_id_canon,
                person_id=pid,
                source="manual",
                confidence=1.0,
                meta_json="{}",
                created_at=datetime.utcnow(),
            )
            .on_conflict_do_update(
                index_elements=["asset_id", "person_id", "source"],
                set_={"confidence": 1.0, "meta_json": "{}"},
            )
        )
        db.execute(stmt)
        db.commit()

        _people_vec_upsert_best_effort(sid, [str(pid)])

        return {"ok": True, "space_id": sid, "asset_id": asset_id_raw or asset_id, "person_id": pid}


@router.delete("/assets/{asset_id}/people/manual/{person_id}", responses={200: {"model": ManualTagResponse}})
def delete_manual_person_tag(
    asset_id: str,
    person_id: str,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_space_role_strict("editor")),
):
    sid = sctx.space_id
    asset_id_raw, asset_id_canon = _id_raw_and_canon(sid, asset_id)
    pid = canonical_person_id_simple(sid, person_id)

    with get_session() as db:
        db.query(AssetPersonRow).filter(
            AssetPersonRow.space_id == sid,
            AssetPersonRow.asset_id == asset_id_canon,
            AssetPersonRow.person_id.in_(sorted(list(list_merged_member_person_ids(db, space_id=sid, root_person_id=pid))) or ["__none__"]),
            AssetPersonRow.source == "manual",
        ).delete(synchronize_session=False)
        db.commit()

        return {"ok": True, "space_id": sid, "asset_id": asset_id_raw or asset_id, "person_id": pid}


# -------------------------
# Person merge + local rebuild helpers
# -------------------------
class PersonMergeRequest(BaseModel):
    source_person_id: str = Field(..., description="English: The person_id to merge INTO target")


@router.post("/persons/{target_person_id}/merge", responses={200: {"model": PersonMergeResponse}})
def merge_person(
    target_person_id: str,
    req: PersonMergeRequest,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_space_role_strict("editor")),
):
    """English: Soft merge (redirect merge) using people.merged_into_person_id."""
    sid = sctx.space_id
    target_pid = canonical_person_id_simple(sid, target_person_id)
    source_pid = canonical_person_id_simple(sid, req.source_person_id)

    if not target_pid or not source_pid:
        raise HTTPException(status_code=400, detail="person_id is required")
    if target_pid == source_pid:
        return {"ok": True, "space_id": sid, "mode": "soft", "merged": False}

    with get_session() as db:
        target_root = resolve_merged_person_id(db, space_id=sid, person_id=target_pid)
        source_root = resolve_merged_person_id(db, space_id=sid, person_id=source_pid)

        if source_root == target_root:
            return {
                "ok": True,
                "space_id": sid,
                "mode": "soft",
                "target_person_id": target_root,
                "source_person_id": source_pid,
                "merged": False,
                "already_merged": True,
            }

        ensure_person_row_simple(db, space_id=sid, person_id=target_root, display_name=None)
        ensure_person_row_simple(db, space_id=sid, person_id=source_pid, display_name=None)

        src = db.query(PersonRow).filter(PersonRow.space_id == sid, PersonRow.id == source_pid).one_or_none()
        if not src:
            raise HTTPException(status_code=404, detail="source person not found")

        if (src.merged_into_person_id or "").strip():
            raise HTTPException(status_code=400, detail="source person already merged; undo first")

        src.merged_into_person_id = target_root
        src.updated_at = datetime.utcnow()

        db.commit()

        # English: Update people vectors. We index root people only.
        _people_vec_delete_best_effort(sid, [source_pid])
        _people_vec_upsert_best_effort(sid, [str(target_root)])

        return {
            "ok": True,
            "space_id": sid,
            "mode": "soft",
            "target_person_id": target_root,
            "source_person_id": source_pid,
            "merged": True,
            "deleted_source": False,
        }


@router.post("/persons/{source_person_id}/merge/undo", responses={200: {"model": PersonMergeUndoResponse}})
def undo_merge_person(
    source_person_id: str,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_space_role_strict("editor")),
):
    """English: Undo a soft merge by setting source.merged_into_person_id = NULL."""
    sid = sctx.space_id
    source_pid = canonical_person_id_simple(sid, source_person_id)
    if not source_pid:
        raise HTTPException(status_code=400, detail="invalid person_id")

    with get_session() as db:
        src = db.query(PersonRow).filter(PersonRow.space_id == sid, PersonRow.id == source_pid).one_or_none()
        if not src:
            raise HTTPException(status_code=404, detail="person not found")

        prev = (src.merged_into_person_id or "").strip() or None
        if not prev:
            return {"ok": True, "space_id": sid, "source_person_id": source_pid, "was_merged": False}

        src.merged_into_person_id = None
        src.updated_at = datetime.utcnow()
        db.commit()

        # English: Update people vectors. Source becomes a root again; previous target root loses a member.
        _people_vec_upsert_best_effort(sid, [str(source_pid), str(prev)])

        return {
            "ok": True,
            "space_id": sid,
            "source_person_id": source_pid,
            "was_merged": True,
            "previous_target_person_id": prev,
        }

class FaceLocalRebuildRequest(BaseModel):
    """
    English:
    Local rebuild request. This does NOT call remote face provider (IMM).
    It rebuilds local middle-layer derived tables / fields.
    """
    asset_ids: List[str] = Field(default_factory=list)
    cluster_ids: List[str] = Field(default_factory=list)

    dry_run: bool = True

    # Whether to create missing cluster->person link rows based on default mapping
    create_missing_cluster_links: bool = False

    # Whether to ensure PersonRow exists for effective person_ids found in links/defaults
    ensure_person_rows: bool = True

    # Whether to apply per-face overrides into asset_faces.person_id
    apply_overrides: bool = True

    # Whether to rebuild derived asset_people rows from faces
    rebuild_asset_people: bool = True

def _expand_asset_ids_for_rebuild(
    db,
    *,
    sid: str,
    asset_ids: Optional[List[str]],
    cluster_ids: Optional[List[str]],
) -> List[str]:
    """
    English:
    Expand user-provided asset_ids and/or cluster_ids into a final list of canonical asset_ids.

    Semantics:
    - If BOTH asset_ids and cluster_ids are empty -> FULL rebuild scope for this space.
      We include:
        1) assets that have faces (asset_faces)
        2) assets that currently have derived face rows (asset_people where source='face')
      This also cleans up stale face-derived rows for assets whose faces were removed.
    """

    out: set[str] = set()
    asset_ids = asset_ids or []
    cluster_ids = cluster_ids or []

    # 0) Full rebuild if no filters provided
    if (not asset_ids) and (not cluster_ids):
        rows1 = (
            db.query(AssetFaceRow.asset_id)
            .filter(AssetFaceRow.space_id == sid)
            .distinct()
            .all()
        )
        for r in rows1:
            if r and r[0]:
                out.add(str(r[0]))

        rows2 = (
            db.query(AssetPersonRow.asset_id)
            .filter(AssetPersonRow.space_id == sid, AssetPersonRow.source == "face")
            .distinct()
            .all()
        )
        for r in rows2:
            if r and r[0]:
                out.add(str(r[0]))

        return sorted(out)

    # 1) Explicit asset_ids
    for a in asset_ids:
        _raw, canon = _id_raw_and_canon(sid, a)
        if canon:
            out.add(str(canon))

    # 2) Expand by cluster_ids -> asset_ids from asset_faces
    cids = [str(c).strip() for c in cluster_ids if str(c).strip()]
    if cids:
        rows = (
            db.query(AssetFaceRow.asset_id)
            .filter(AssetFaceRow.space_id == sid, AssetFaceRow.cluster_id.in_(cids))
            .distinct()
            .all()
        )
        for r in rows:
            if r and r[0]:
                out.add(str(r[0]))

    return sorted(out)

@router.post("/faces/rebuild", responses={200: {"model": FacesRebuildResponse}})
def rebuild_faces_local(
    req: FaceLocalRebuildRequest,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_space_role_strict("editor")),
):
    """English:
    Local rebuild after DB migration or after manual edits.

    Recommended when:
    - You just migrated to middle-layer tables.
    - You edited cluster->person mapping / per-face overrides and want derived asset_people updated.

    It will NOT call IMM/provider.
    """

    sid = sctx.space_id

    with get_session() as db:
        asset_ids = _expand_asset_ids_for_rebuild(db, sid=sid, asset_ids=req.asset_ids, cluster_ids=req.cluster_ids)
        if not asset_ids:
            return {"ok": True, "space_id": sid, "assets": 0, "dry_run": req.dry_run}

        # Relevant cluster ids in scope
        rows = (
            db.query(AssetFaceRow.cluster_id)
            .filter(AssetFaceRow.space_id == sid, AssetFaceRow.asset_id.in_(asset_ids))
            .distinct()
            .all()
        )
        cluster_ids = sorted({r[0] for r in rows if r and r[0]})

        # Load defaults + links
        pcs = (
            db.query(PersonClusterRow)
            .filter(PersonClusterRow.space_id == sid, PersonClusterRow.cluster_id.in_(cluster_ids or ["__none__"]))
            .all()
        )
        default_pid = {r.cluster_id: r.person_id for r in pcs}
        default_label = {r.cluster_id: r.label for r in pcs}

        links = (
            db.query(PersonClusterLinkRow)
            .filter(PersonClusterLinkRow.space_id == sid, PersonClusterLinkRow.cluster_id.in_(cluster_ids or ["__none__"]))
            .all()
        )
        link_pid = {r.cluster_id: r.person_id for r in links}

        # Plan counts
        missing_links = [cid for cid in cluster_ids if cid and cid not in link_pid]

        # Face override counts
        over_rows = (
            db.query(AssetFaceOverrideRow)
            .filter(AssetFaceOverrideRow.space_id == sid, AssetFaceOverrideRow.asset_id.in_(asset_ids))
            .all()
        )
        overrides_total = len(over_rows)

        if req.dry_run:
            return {
                "ok": True,
                "space_id": sid,
                "dry_run": True,
                "assets": len(asset_ids),
                "clusters": len(cluster_ids),
                "missing_cluster_links": len(missing_links),
                "overrides": overrides_total,
                "note": "Dry-run only. Set dry_run=false to apply.",
            }

        # 1) Optionally create missing cluster links (default mapping)
        links_created = 0
        if req.create_missing_cluster_links:
            for cid in missing_links:
                pid = default_pid.get(cid)
                if not pid:
                    continue
                stmt = (
                    sqlite_insert(PersonClusterLinkRow.__table__)
                    .values(
                        space_id=sid,
                        cluster_id=cid,
                        person_id=pid,
                        is_locked=False,
                        created_at=datetime.utcnow(),
                        updated_at=datetime.utcnow(),
                    )
                    .on_conflict_do_nothing(index_elements=["cluster_id"])
                )
                db.execute(stmt)
                links_created += 1

            # Refresh link map
            links = (
                db.query(PersonClusterLinkRow)
                .filter(PersonClusterLinkRow.space_id == sid, PersonClusterLinkRow.cluster_id.in_(cluster_ids or ["__none__"]))
                .all()
            )
            link_pid = {r.cluster_id: r.person_id for r in links}

        # 2) Optionally ensure PersonRow exists for effective pids
        if req.ensure_person_rows:
            for cid in cluster_ids:
                pid = link_pid.get(cid) or default_pid.get(cid)
                if pid:
                    ensure_person_row_simple(db, space_id=sid, person_id=pid, display_name=(default_label.get(cid) or None))

        # 3) Re-apply cluster->person mapping to asset_faces where there is NO per-face override
        faces_updated = 0
        for cid in cluster_ids:
            effective = link_pid.get(cid) or default_pid.get(cid)
            if not effective:
                continue

            stmt = text(
                """
                UPDATE asset_faces
                SET person_id = :pid
                WHERE space_id = :sid
                  AND cluster_id = :cid
                  AND asset_id IN :aids
                  AND NOT EXISTS (
                    SELECT 1 FROM asset_face_overrides o
                    WHERE o.space_id = :sid
                      AND o.asset_id = asset_faces.asset_id
                      AND o.cluster_id = asset_faces.cluster_id
                      AND o.figure_id = asset_faces.figure_id
                      AND (o.excluded = 1 OR (o.override_person_id IS NOT NULL AND o.override_person_id != ''))
                  )
                """
            ).bindparams(bindparam("aids", expanding=True))

            r = db.execute(stmt, {"sid": sid, "cid": cid, "pid": effective, "aids": asset_ids})
            try:
                faces_updated += int(getattr(r, "rowcount", 0) or 0)
            except Exception:
                pass

        # 4) Apply per-face overrides (exclude / override)
        overrides_applied = 0
        if req.apply_overrides and overrides_total:
            stmt_ex = text(
                """
                UPDATE asset_faces
                SET person_id = NULL
                WHERE space_id = :sid
                  AND asset_id IN :aids
                  AND EXISTS (
                    SELECT 1 FROM asset_face_overrides o
                    WHERE o.space_id = :sid
                      AND o.asset_id = asset_faces.asset_id
                      AND o.cluster_id = asset_faces.cluster_id
                      AND o.figure_id = asset_faces.figure_id
                      AND o.excluded = 1
                  )
                """
            ).bindparams(bindparam("aids", expanding=True))

            r1 = db.execute(stmt_ex, {"sid": sid, "aids": asset_ids})

            stmt_ov = text(
                """
                UPDATE asset_faces
                SET person_id = (
                  SELECT o.override_person_id FROM asset_face_overrides o
                  WHERE o.space_id = :sid
                    AND o.asset_id = asset_faces.asset_id
                    AND o.cluster_id = asset_faces.cluster_id
                    AND o.figure_id = asset_faces.figure_id
                  LIMIT 1
                )
                WHERE space_id = :sid
                  AND asset_id IN :aids
                  AND EXISTS (
                    SELECT 1 FROM asset_face_overrides o
                    WHERE o.space_id = :sid
                      AND o.asset_id = asset_faces.asset_id
                      AND o.cluster_id = asset_faces.cluster_id
                      AND o.figure_id = asset_faces.figure_id
                      AND o.excluded = 0
                      AND (o.override_person_id IS NOT NULL AND o.override_person_id != '')
                  )
                """
            ).bindparams(bindparam("aids", expanding=True))

            r2 = db.execute(stmt_ov, {"sid": sid, "aids": asset_ids})

            try:
                overrides_applied += int(getattr(r1, "rowcount", 0) or 0)
                overrides_applied += int(getattr(r2, "rowcount", 0) or 0)
            except Exception:
                pass

        # 5) Rebuild derived asset_people (face)
        inserted = 0
        if req.rebuild_asset_people:
            inserted = rebuild_face_asset_people_for_assets(db, space_id=sid, asset_ids=asset_ids)

        db.commit()

        return {
            "ok": True,
            "space_id": sid,
            "dry_run": False,
            "assets": len(asset_ids),
            "clusters": len(cluster_ids),
            "links_created": links_created,
            "faces_updated": faces_updated,
            "overrides_applied": overrides_applied,
            "asset_people_inserted": inserted,
        }