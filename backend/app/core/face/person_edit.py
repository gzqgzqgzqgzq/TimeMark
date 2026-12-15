# app/core/face/person_edit.py
from __future__ import annotations

"""English:
Utilities for local person editing (middle-layer) without touching provider clusters.

Key ideas:
- Provider clusters remain unchanged (cluster_id is provider-owned).
- Local canonical person entities live in `people`.
- `person_cluster_links` maps cluster -> canonical person_id (lockable).
- `asset_face_overrides` fixes wrong recognitions per face (exclude/override).

This module is intentionally small and DB-driven so:
- Sync can apply overrides deterministically.
- APIs can rebuild asset<->person relationships after user edits.
"""

from datetime import datetime
from typing import Iterable, Optional

from sqlalchemy import text, bindparam
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.core.storage.models import AssetFaceRow, AssetPersonRow, PersonRow


def canonical_person_id(space_id: str, pid: str) -> str:
    """English: Ensure person_id is space-scoped canonical format (space_id::raw)."""
    pp = (pid or "").strip()
    if not pp:
        return pp
    if "::" in pp:
        return pp
    return f"{space_id}::{pp}"


def ensure_person_row(
    db,
    *,
    space_id: str,
    person_id: str,
    display_name: Optional[str] = None,
) -> None:
    """English:
    Create PersonRow if missing; do not overwrite non-empty display_name.

    Important:
    - Our Session is configured with autoflush=False. Repeated query()->add() within the same
      session may not see pending PersonRow inserts and can cause duplicate db.add(PersonRow(...))
      for the same id, which later fails on UNIQUE(person.id) at flush/commit time.
    - To prevent this, keep a per-session cache in db.info and also update pending rows in db.new.
    """
    pid = canonical_person_id(space_id, person_id)
    if not pid:
        return

    # English: per-session guard against duplicate adds when autoflush=False.
    cache = db.info.setdefault("_ensure_person_row_cache", set())
    if pid in cache:
        # English: Best-effort fill display_name for existing or pending row.
        if display_name:
            p_existing = (
                db.query(PersonRow)
                .filter(PersonRow.space_id == space_id, PersonRow.id == pid)
                .one_or_none()
            )
            if p_existing is not None:
                if not (p_existing.display_name or "").strip():
                    p_existing.display_name = display_name
                return

            for obj in list(db.new):
                if isinstance(obj, PersonRow) and str(getattr(obj, "id", "")) == pid and str(getattr(obj, "space_id", "")) == space_id:
                    if not (getattr(obj, "display_name", None) or "").strip():
                        obj.display_name = display_name
                    break
        return

    p = db.query(PersonRow).filter(PersonRow.space_id == space_id, PersonRow.id == pid).one_or_none()
    if not p:
        db.add(PersonRow(id=pid, space_id=space_id, display_name=display_name))
        cache.add(pid)
        return

    cache.add(pid)
    if display_name and not (p.display_name or "").strip():
        p.display_name = display_name


def resolve_merged_person_id(
    db,
    *,
    space_id: str,
    person_id: str,
    max_hops: int = 50,
    cache: Optional[dict] = None,
) -> str:
    """English:
    Resolve soft-merge redirect chain and return the effective/root person_id.

    - If person does not exist in DB, returns the input canonicalized id.
    - Uses an optional cache to avoid repeated DB queries.
    """
    pid = canonical_person_id(space_id, person_id)
    if not pid:
        return pid

    if cache is None:
        cache = {}

    cur = pid
    path = []
    seen = set()
    for _ in range(max_hops):
        if cur in cache:
            root = cache[cur]
            for x in path:
                cache[x] = root
            return root

        if cur in seen:
            # English: cycle guard (should not happen).
            root = cur
            for x in path:
                cache[x] = root
            return root

        seen.add(cur)
        path.append(cur)

        row = (
            db.query(PersonRow.merged_into_person_id)
            .filter(PersonRow.space_id == space_id, PersonRow.id == cur)
            .one_or_none()
        )
        nxt = None
        if row:
            nxt = row[0]

        if not nxt:
            root = cur
            for x in path:
                cache[x] = root
            return root

        cur = canonical_person_id(space_id, str(nxt))

    # English: hop limit reached, return best-effort.
    root = cur
    for x in path:
        cache[x] = root
    return root


def resolve_merged_person_ids(
    db,
    *,
    space_id: str,
    person_ids: Iterable[str],
    max_hops: int = 50,
) -> dict:
    """English: Bulk resolve person ids to their effective/root person id."""
    cache: dict = {}
    out: dict = {}
    for pid in person_ids:
        out[str(pid)] = resolve_merged_person_id(db, space_id=space_id, person_id=str(pid), max_hops=max_hops, cache=cache)
    return out


def list_merged_member_person_ids(
    db,
    *,
    space_id: str,
    root_person_id: str,
    max_steps: int = 1000,
) -> set:
    """English:
    Return all person ids that resolve into the given root (including the root itself).

    This is useful for:
    - Deleting manual tags that were created before a merge (stored on old/source ids).
    - Expanding queries when you only have an effective/root id.
    """
    root = canonical_person_id(space_id, root_person_id)
    if not root:
        return set()

    members = {root}
    frontier = [root]
    steps = 0

    while frontier and steps < max_steps:
        steps += 1
        rows = (
            db.query(PersonRow.id)
            .filter(PersonRow.space_id == space_id, PersonRow.merged_into_person_id.in_(frontier))
            .all()
        )
        new_ids = []
        for (pid,) in rows:
            pid_s = str(pid)
            if pid_s and pid_s not in members:
                members.add(pid_s)
                new_ids.append(pid_s)
        frontier = new_ids

    return members


def rebuild_face_asset_people_for_assets(
    db,
    *,
    space_id: str,
    asset_ids: Iterable[str],
) -> int:
    """English:
    Rebuild derived rows: asset_people(source='face') for the given assets.

    Strategy:
    - Delete all current face rows for those assets.
    - Re-insert distinct person_ids from asset_faces where person_id is not NULL.

    Notes:
    - Safe: does NOT touch manual tags (source='manual') or other sources.
    - Ensures overrides/exclusions (which set asset_faces.person_id NULL) are respected.
    """

    aids = [str(x) for x in asset_ids if str(x).strip()]
    if not aids:
        return 0

    stmt_del = text(
        """
        DELETE FROM asset_people
        WHERE space_id = :sid AND source = 'face' AND asset_id IN :aids
        """
    ).bindparams(bindparam("aids", expanding=True))

    db.execute(stmt_del, {"sid": space_id, "aids": aids})

    inserted = 0

    for aid in aids:
        pids = [
            r[0]
            for r in (
                db.query(AssetFaceRow.person_id)
                .filter(
                    AssetFaceRow.space_id == space_id,
                    AssetFaceRow.asset_id == aid,
                    AssetFaceRow.person_id.isnot(None),
                    AssetFaceRow.person_id != "",
                )
                .distinct()
                .all()
            )
        ]

        # English: resolve soft-merged ids and de-duplicate.
        cache = {}
        resolved_pids = set()
        for pid in pids:
            rp = resolve_merged_person_id(db, space_id=space_id, person_id=str(pid), cache=cache)
            if rp:
                resolved_pids.add(rp)

        for pid in sorted(resolved_pids):
            ensure_person_row(db, space_id=space_id, person_id=pid, display_name=None)

        db.flush()

        for pid in sorted(resolved_pids):
            stmt = (
                sqlite_insert(AssetPersonRow.__table__)
                .values(
                    space_id=space_id,
                    asset_id=aid,
                    person_id=str(pid),
                    source="face",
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
            inserted += 1

    return inserted
