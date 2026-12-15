from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException

from app.core.auth import SpaceAuthContext, require_editor_strict, require_viewer_strict
from app.core.storage.db import get_session
from app.core.storage.models import PersonRelationRow, PersonRow, SpaceMemberRow
from app.core.face.person_edit import resolve_merged_person_id

router = APIRouter(tags=["relations"])

_RECIPROCAL = {
    "father": "child",
    "mother": "child",
    "son": "parent",
    "daughter": "parent",
    "husband": "wife",
    "wife": "husband",
    "brother": "sibling",
    "sister": "sibling",
    "grandfather": "grandchild",
    "grandmother": "grandchild",
    "grandson": "grandchild",
    "granddaughter": "grandchild",
    "uncle": "relative_junior",
    "aunt": "relative_junior",
    "nephew": "relative_senior",
    "niece": "relative_senior",
    "cousin": "cousin",
}


@router.get("/me/person")
def get_my_person(sctx: SpaceAuthContext = Depends(require_viewer_strict)):
    sid = sctx.space_id
    with get_session() as db:
        member = db.query(SpaceMemberRow).filter(SpaceMemberRow.space_id == sid, SpaceMemberRow.user_id == sctx.user_id).one_or_none()
        person_id = str(getattr(member, "self_person_id", "") or "").strip() or None
        if person_id:
            person_id = resolve_merged_person_id(db, space_id=sid, person_id=person_id)
        person = db.query(PersonRow).filter(PersonRow.space_id == sid, PersonRow.id == person_id).one_or_none() if person_id else None
        return {
            "space_id": sid,
            "user_id": sctx.user_id,
            "self_person_id": person_id,
            "display_name": (person.display_name if person else None),
        }


@router.put("/me/person")
def set_my_person(payload: dict, sctx: SpaceAuthContext = Depends(require_editor_strict)):
    sid = sctx.space_id
    pid = str(payload.get("person_id") or "").strip()
    if not pid:
        raise HTTPException(status_code=400, detail="person_id is required")
    with get_session() as db:
        person = db.query(PersonRow).filter(PersonRow.space_id == sid, PersonRow.id == pid).one_or_none()
        if not person:
            raise HTTPException(status_code=404, detail="Person not found in this space")
        member = db.query(SpaceMemberRow).filter(SpaceMemberRow.space_id == sid, SpaceMemberRow.user_id == sctx.user_id).one_or_none()
        if not member:
            raise HTTPException(status_code=404, detail="Space member record not found")
        member.self_person_id = resolve_merged_person_id(db, space_id=sid, person_id=pid)
        db.commit()
        return {"ok": True, "space_id": sid, "self_person_id": member.self_person_id}


@router.get("/me/relations")
def list_my_relations(sctx: SpaceAuthContext = Depends(require_viewer_strict)):
    sid = sctx.space_id
    with get_session() as db:
        member = db.query(SpaceMemberRow).filter(SpaceMemberRow.space_id == sid, SpaceMemberRow.user_id == sctx.user_id).one_or_none()
        src = str(getattr(member, "self_person_id", "") or "").strip()
        if not src:
            return {"space_id": sid, "self_person_id": None, "items": []}
        src = resolve_merged_person_id(db, space_id=sid, person_id=src)
        rows = db.query(PersonRelationRow).filter(PersonRelationRow.space_id == sid, PersonRelationRow.src_person_id == src).all()
        dst_ids = [str(r.dst_person_id) for r in rows]
        people = db.query(PersonRow).filter(PersonRow.space_id == sid, PersonRow.id.in_(dst_ids)).all() if dst_ids else []
        id_to_name = {str(p.id): ((p.display_name or "").strip() or str(p.id)) for p in people}
        return {
            "space_id": sid,
            "self_person_id": src,
            "items": [
                {
                    "id": r.id,
                    "relation_type": r.relation_type,
                    "dst_person_id": r.dst_person_id,
                    "dst_display_name": id_to_name.get(str(r.dst_person_id)),
                    "source": r.source,
                    "confidence": r.confidence,
                }
                for r in rows
            ],
        }


@router.put("/me/relations")
def upsert_my_relation(payload: dict, sctx: SpaceAuthContext = Depends(require_editor_strict)):
    sid = sctx.space_id
    relation_type = str(payload.get("relation_type") or "").strip().lower()
    dst_person_id = str(payload.get("dst_person_id") or "").strip()
    create_reciprocal = bool(payload.get("create_reciprocal", True))
    note = str(payload.get("note") or "").strip()
    if not relation_type or not dst_person_id:
        raise HTTPException(status_code=400, detail="relation_type and dst_person_id are required")

    with get_session() as db:
        member = db.query(SpaceMemberRow).filter(SpaceMemberRow.space_id == sid, SpaceMemberRow.user_id == sctx.user_id).one_or_none()
        src = str(getattr(member, "self_person_id", "") or "").strip()
        if not src:
            raise HTTPException(status_code=400, detail="Current user has no self_person_id in this space")
        src = resolve_merged_person_id(db, space_id=sid, person_id=src)
        dst = resolve_merged_person_id(db, space_id=sid, person_id=dst_person_id)
        for pid in (src, dst):
            row = db.query(PersonRow).filter(PersonRow.space_id == sid, PersonRow.id == pid).one_or_none()
            if not row:
                raise HTTPException(status_code=404, detail=f"Person not found in this space: {pid}")

        rel = db.query(PersonRelationRow).filter(
            PersonRelationRow.space_id == sid,
            PersonRelationRow.src_person_id == src,
            PersonRelationRow.relation_type == relation_type,
            PersonRelationRow.dst_person_id == dst,
        ).one_or_none()
        if not rel:
            rel = PersonRelationRow(
                space_id=sid,
                src_person_id=src,
                relation_type=relation_type,
                dst_person_id=dst,
                source="manual",
                confidence=1.0,
                note=note,
                created_by_user_id=sctx.user_id,
            )
            db.add(rel)
        else:
            rel.note = note
            rel.updated_at = datetime.utcnow()

        reciprocal = None
        reciprocal_type = _RECIPROCAL.get(relation_type)
        if create_reciprocal and reciprocal_type:
            reciprocal = db.query(PersonRelationRow).filter(
                PersonRelationRow.space_id == sid,
                PersonRelationRow.src_person_id == dst,
                PersonRelationRow.relation_type == reciprocal_type,
                PersonRelationRow.dst_person_id == src,
            ).one_or_none()
            if not reciprocal:
                reciprocal = PersonRelationRow(
                    space_id=sid,
                    src_person_id=dst,
                    relation_type=reciprocal_type,
                    dst_person_id=src,
                    source="manual",
                    confidence=1.0,
                    created_by_user_id=sctx.user_id,
                )
                db.add(reciprocal)
        db.commit()
        return {
            "ok": True,
            "space_id": sid,
            "src_person_id": src,
            "relation_type": relation_type,
            "dst_person_id": dst,
            "reciprocal_relation_type": reciprocal_type if create_reciprocal else None,
        }


@router.delete("/me/relations")
def delete_my_relation(
    dst_person_id: str,
    relation_type: str,
    delete_reciprocal: bool = True,
    sctx: SpaceAuthContext = Depends(require_editor_strict),
):
    sid = sctx.space_id
    with get_session() as db:
        member = db.query(SpaceMemberRow).filter(
            SpaceMemberRow.space_id == sid, SpaceMemberRow.user_id == sctx.user_id
        ).one_or_none()
        src = str(getattr(member, "self_person_id", "") or "").strip()
        if not src:
            raise HTTPException(status_code=400, detail="Current user has no self_person_id in this space")
        src = resolve_merged_person_id(db, space_id=sid, person_id=src)
        dst = resolve_merged_person_id(db, space_id=sid, person_id=dst_person_id)

        deleted = 0
        rel = db.query(PersonRelationRow).filter(
            PersonRelationRow.space_id == sid,
            PersonRelationRow.src_person_id == src,
            PersonRelationRow.relation_type == relation_type,
            PersonRelationRow.dst_person_id == dst,
        ).one_or_none()
        if rel:
            db.delete(rel)
            deleted += 1

        if delete_reciprocal:
            reciprocal_type = _RECIPROCAL.get(relation_type)
            if reciprocal_type:
                reciprocal = db.query(PersonRelationRow).filter(
                    PersonRelationRow.space_id == sid,
                    PersonRelationRow.src_person_id == dst,
                    PersonRelationRow.relation_type == reciprocal_type,
                    PersonRelationRow.dst_person_id == src,
                ).one_or_none()
                if reciprocal:
                    db.delete(reciprocal)
                    deleted += 1

        db.commit()
        return {"ok": True, "space_id": sid, "deleted": deleted}
