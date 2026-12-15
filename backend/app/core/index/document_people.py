from __future__ import annotations

from typing import Dict, Iterable, List, Optional
from collections import defaultdict

from app.core.storage.db import get_session
from app.core.storage.models import AssetPersonRow, AssetRow, DocumentPersonRow


def rebuild_document_people(*, space_id: Optional[str] = None) -> Dict[str, object]:
    with get_session() as db:
        q = db.query(AssetRow, AssetPersonRow).join(AssetPersonRow, AssetPersonRow.asset_id == AssetRow.id)
        if space_id:
            q = q.filter(AssetRow.space_id == space_id, AssetPersonRow.space_id == space_id)
            db.query(DocumentPersonRow).filter(DocumentPersonRow.space_id == space_id).delete(synchronize_session=False)
        else:
            db.query(DocumentPersonRow).delete(synchronize_session=False)

        rows = q.all()
        seen = set()
        inserted = 0
        for asset, link in rows:
            sid = str(getattr(asset, 'space_id', '') or '').strip()
            did = str(getattr(asset, 'document_id', '') or '').strip()
            pid = str(getattr(link, 'person_id', '') or '').strip()
            if not sid or not did or not pid:
                continue
            key = (sid, did, pid, str(getattr(link, 'source', 'asset') or 'asset'))
            if key in seen:
                continue
            seen.add(key)
            db.add(DocumentPersonRow(
                space_id=sid,
                document_id=did,
                person_id=pid,
                source='asset',
                confidence=float(getattr(link, 'confidence', 1.0) or 1.0),
            ))
            inserted += 1
        db.commit()
        return {"ok": True, "space_id": space_id, "rows": inserted}


def list_document_ids_for_people(db, *, space_id: str, person_ids: Iterable[str], limit: int = 200) -> List[str]:
    pids = [str(x) for x in person_ids if str(x).strip()]
    if not pids:
        return []
    rows = (
        db.query(DocumentPersonRow.document_id)
        .filter(DocumentPersonRow.space_id == space_id, DocumentPersonRow.person_id.in_(pids))
        .distinct()
        .limit(limit)
        .all()
    )
    return [str(r[0]) for r in rows]


def get_document_person_match_ratio(
    db,
    *,
    space_id: str,
    document_ids: Iterable[str],
    person_ids: Iterable[str],
) -> Dict[str, float]:
    dids = [str(x) for x in document_ids if str(x).strip()]
    pids = [str(x) for x in person_ids if str(x).strip()]
    if not dids or not pids:
        return {}
    rows = (
        db.query(DocumentPersonRow.document_id, DocumentPersonRow.person_id)
        .filter(
            DocumentPersonRow.space_id == space_id,
            DocumentPersonRow.document_id.in_(dids),
            DocumentPersonRow.person_id.in_(pids),
        )
        .all()
    )
    hit_map = defaultdict(set)
    for did, pid in rows:
        hit_map[str(did)].add(str(pid))
    denom = max(len(set(pids)), 1)
    return {did: min(1.0, len(hit_map[did]) / float(denom)) for did in hit_map}
