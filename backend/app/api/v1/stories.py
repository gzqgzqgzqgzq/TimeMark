from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request

from app.core.auth import SpaceAuthContext, require_editor_strict, require_viewer
from app.core.storage.db import get_session
from app.core.storage.models import (
    AssetRow,
    DocumentRow,
    StoryAssetRow,
    StoryDocumentRow,
    StoryRow,
)
from app.core.utils.space import canon_id, split_canon_id

from app.api.v1.id_utils import _id_raw_and_canon
from app.api.v1.openapi_models import (
    OkResponse,
    StoryAddAssetRequest,
    StoryAddDocumentRequest,
    StoryCreateRequest,
    StoryDetailResponse,
    StoryListResponse,
    StoryUpdateRequest,
)


router = APIRouter(tags=["stories"])


def _dt(v: datetime | None) -> str | None:
    return v.isoformat() if v else None


def _raw_or_none(any_id: str | None) -> str | None:
    if any_id is None:
        return None
    try:
        _sid2, raw_id = split_canon_id(any_id)
        return raw_id
    except Exception:
        return any_id


def _story_item_dict(st: StoryRow) -> dict:
    try:
        _sid2, raw_id = split_canon_id(st.id)
    except Exception:
        raw_id = st.id

    return {
        "id": raw_id,
        "space_id": st.space_id,
        "created_by_user_id": getattr(st, "created_by_user_id", None),
        "title": getattr(st, "title", ""),
        "description": getattr(st, "description", "") or "",
        "cover_asset_id": _raw_or_none(getattr(st, "cover_asset_id", None)),
        "metadata_json": getattr(st, "metadata_json", None),
        "created_at": _dt(getattr(st, "created_at", None)),
        "updated_at": _dt(getattr(st, "updated_at", None)),
        "deleted_at": _dt(getattr(st, "deleted_at", None)),
    }


@router.get("/stories", responses={200: {"model": StoryListResponse}})
def list_stories(
    request: Request,
    sctx: SpaceAuthContext = Depends(require_viewer),
):
    sid = sctx.space_id

    with get_session() as db:
        rows = (
            db.query(StoryRow)
            .filter(StoryRow.space_id == sid, StoryRow.deleted_at.is_(None))
            .order_by(StoryRow.created_at.desc(), StoryRow.id.desc())
            .all()
        )

    return {
        "ok": True,
        "space_id": sid,
        "items": [_story_item_dict(st) for st in rows],
    }


@router.post("/stories", responses={200: {"model": StoryDetailResponse}})
def create_story(
    req: StoryCreateRequest,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_editor_strict),
):
    sid = sctx.space_id

    title = (req.title or "").strip()
    if not title:
        raise HTTPException(status_code=400, detail="title is required")

    raw_id = f"story_{uuid4().hex[:12]}"
    story_id_canon = canon_id(sid, raw_id)
    now = datetime.utcnow()

    with get_session() as db:
        st = StoryRow(
            id=story_id_canon,
            space_id=sid,
            created_by_user_id=sctx.user_id,
            title=title,
            description=(req.description or "").strip(),
            created_at=now,
            updated_at=now,
        )
        db.add(st)
        db.commit()
        db.refresh(st)

        return {
            "ok": True,
            **_story_item_dict(st),
            "assets": [],
            "documents": [],
        }


@router.patch("/stories/{story_id}", responses={200: {"model": StoryDetailResponse}})
def update_story(
    story_id: str,
    req: StoryUpdateRequest,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_editor_strict),
):
    sid = sctx.space_id
    story_id_raw, story_id_canon = _id_raw_and_canon(sid, story_id)

    with get_session() as db:
        st = (
            db.query(StoryRow)
            .filter(
                StoryRow.space_id == sid,
                StoryRow.id == story_id_canon,
                StoryRow.deleted_at.is_(None),
            )
            .one_or_none()
        )
        if not st:
            raise HTTPException(status_code=404, detail="story not found")

        if req.title is not None:
            title = (req.title or "").strip()
            if not title:
                raise HTTPException(status_code=400, detail="title cannot be empty")
            st.title = title

        if req.description is not None:
            st.description = (req.description or "").strip()

        if req.cover_asset_id is not None:
            cover_raw = (req.cover_asset_id or "").strip()
            if not cover_raw:
                st.cover_asset_id = None
            else:
                _, cover_asset_id_canon = _id_raw_and_canon(sid, cover_raw)
                cover_asset = (
                    db.query(AssetRow)
                    .filter(AssetRow.space_id == sid, AssetRow.id == cover_asset_id_canon)
                    .one_or_none()
                )
                if not cover_asset:
                    raise HTTPException(status_code=404, detail="cover asset not found")
                st.cover_asset_id = cover_asset_id_canon

        st.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(st)

        asset_rows = (
            db.query(StoryAssetRow)
            .filter(
                StoryAssetRow.space_id == sid,
                StoryAssetRow.story_id == story_id_canon,
            )
            .order_by(StoryAssetRow.position.asc(), StoryAssetRow.id.asc())
            .all()
        )

        document_rows = (
            db.query(StoryDocumentRow)
            .filter(
                StoryDocumentRow.space_id == sid,
                StoryDocumentRow.story_id == story_id_canon,
            )
            .order_by(StoryDocumentRow.position.asc(), StoryDocumentRow.id.asc())
            .all()
        )

    assets = []
    for row in asset_rows:
        try:
            _sid2, aid_raw = split_canon_id(row.asset_id)
        except Exception:
            aid_raw = row.asset_id

        assets.append(
            {
                "asset_id": aid_raw,
                "position": int(getattr(row, "position", 0) or 0),
                "note": getattr(row, "note", "") or "",
                "created_at": _dt(getattr(row, "created_at", None)),
            }
        )

    documents = []
    for row in document_rows:
        try:
            _sid2, did_raw = split_canon_id(row.document_id)
        except Exception:
            did_raw = row.document_id

        documents.append(
            {
                "document_id": did_raw,
                "position": int(getattr(row, "position", 0) or 0),
                "note": getattr(row, "note", "") or "",
                "created_at": _dt(getattr(row, "created_at", None)),
            }
        )

    return {
        "ok": True,
        "id": story_id_raw,
        "space_id": sid,
        "created_by_user_id": getattr(st, "created_by_user_id", None),
        "title": getattr(st, "title", ""),
        "description": getattr(st, "description", "") or "",
        "cover_asset_id": _raw_or_none(getattr(st, "cover_asset_id", None)),
        "metadata_json": getattr(st, "metadata_json", None),
        "created_at": _dt(getattr(st, "created_at", None)),
        "updated_at": _dt(getattr(st, "updated_at", None)),
        "deleted_at": _dt(getattr(st, "deleted_at", None)),
        "assets": assets,
        "documents": documents,
    }


@router.delete("/stories/{story_id}", responses={200: {"model": OkResponse}})
def delete_story(
    story_id: str,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_editor_strict),
):
    sid = sctx.space_id
    _, story_id_canon = _id_raw_and_canon(sid, story_id)

    with get_session() as db:
        st = (
            db.query(StoryRow)
            .filter(
                StoryRow.space_id == sid,
                StoryRow.id == story_id_canon,
                StoryRow.deleted_at.is_(None),
            )
            .one_or_none()
        )
        if not st:
            raise HTTPException(status_code=404, detail="story not found")

        now = datetime.utcnow()
        st.deleted_at = now
        st.updated_at = now
        db.commit()

    return {"ok": True}


@router.get("/stories/{story_id}", responses={200: {"model": StoryDetailResponse}})
def get_story_detail(
    story_id: str,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_viewer),
):
    sid = sctx.space_id
    story_id_raw, story_id_canon = _id_raw_and_canon(sid, story_id)

    with get_session() as db:
        st = (
            db.query(StoryRow)
            .filter(
                StoryRow.space_id == sid,
                StoryRow.id == story_id_canon,
                StoryRow.deleted_at.is_(None),
            )
            .one_or_none()
        )
        if not st:
            raise HTTPException(status_code=404, detail="story not found")

        asset_rows = (
            db.query(StoryAssetRow)
            .filter(
                StoryAssetRow.space_id == sid,
                StoryAssetRow.story_id == story_id_canon,
            )
            .order_by(StoryAssetRow.position.asc(), StoryAssetRow.id.asc())
            .all()
        )

        document_rows = (
            db.query(StoryDocumentRow)
            .filter(
                StoryDocumentRow.space_id == sid,
                StoryDocumentRow.story_id == story_id_canon,
            )
            .order_by(StoryDocumentRow.position.asc(), StoryDocumentRow.id.asc())
            .all()
        )

    assets = []
    for row in asset_rows:
        try:
            _sid2, aid_raw = split_canon_id(row.asset_id)
        except Exception:
            aid_raw = row.asset_id

        assets.append(
            {
                "asset_id": aid_raw,
                "position": int(getattr(row, "position", 0) or 0),
                "note": getattr(row, "note", "") or "",
                "created_at": _dt(getattr(row, "created_at", None)),
            }
        )

    documents = []
    for row in document_rows:
        try:
            _sid2, did_raw = split_canon_id(row.document_id)
        except Exception:
            did_raw = row.document_id

        documents.append(
            {
                "document_id": did_raw,
                "position": int(getattr(row, "position", 0) or 0),
                "note": getattr(row, "note", "") or "",
                "created_at": _dt(getattr(row, "created_at", None)),
            }
        )

    return {
        "ok": True,
        "id": story_id_raw,
        "space_id": sid,
        "created_by_user_id": getattr(st, "created_by_user_id", None),
        "title": getattr(st, "title", ""),
        "description": getattr(st, "description", "") or "",
        "cover_asset_id": _raw_or_none(getattr(st, "cover_asset_id", None)),
        "metadata_json": getattr(st, "metadata_json", None),
        "created_at": _dt(getattr(st, "created_at", None)),
        "updated_at": _dt(getattr(st, "updated_at", None)),
        "deleted_at": _dt(getattr(st, "deleted_at", None)),
        "assets": assets,
        "documents": documents,
    }


@router.post("/stories/{story_id}/assets", responses={200: {"model": OkResponse}})
def add_asset_to_story(
    story_id: str,
    req: StoryAddAssetRequest,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_editor_strict),
):
    sid = sctx.space_id
    _, story_id_canon = _id_raw_and_canon(sid, story_id)
    _, asset_id_canon = _id_raw_and_canon(sid, req.asset_id)

    with get_session() as db:
        st = (
            db.query(StoryRow)
            .filter(
                StoryRow.space_id == sid,
                StoryRow.id == story_id_canon,
                StoryRow.deleted_at.is_(None),
            )
            .one_or_none()
        )
        if not st:
            raise HTTPException(status_code=404, detail="story not found")

        asset = (
            db.query(AssetRow)
            .filter(AssetRow.space_id == sid, AssetRow.id == asset_id_canon)
            .one_or_none()
        )
        if not asset:
            raise HTTPException(status_code=404, detail="asset not found")

        existing = (
            db.query(StoryAssetRow)
            .filter(
                StoryAssetRow.space_id == sid,
                StoryAssetRow.story_id == story_id_canon,
                StoryAssetRow.asset_id == asset_id_canon,
            )
            .one_or_none()
        )
        if existing:
            raise HTTPException(status_code=409, detail="asset already in story")

        row = StoryAssetRow(
            space_id=sid,
            story_id=story_id_canon,
            asset_id=asset_id_canon,
            position=int(req.position or 0),
            note=(req.note or "").strip(),
            created_at=datetime.utcnow(),
        )
        db.add(row)
        st.updated_at = datetime.utcnow()
        db.commit()

    return {"ok": True}


@router.delete("/stories/{story_id}/assets/{asset_id}", responses={200: {"model": OkResponse}})
def remove_asset_from_story(
    story_id: str,
    asset_id: str,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_editor_strict),
):
    sid = sctx.space_id
    _, story_id_canon = _id_raw_and_canon(sid, story_id)
    _, asset_id_canon = _id_raw_and_canon(sid, asset_id)

    with get_session() as db:
        st = (
            db.query(StoryRow)
            .filter(
                StoryRow.space_id == sid,
                StoryRow.id == story_id_canon,
                StoryRow.deleted_at.is_(None),
            )
            .one_or_none()
        )
        if not st:
            raise HTTPException(status_code=404, detail="story not found")

        row = (
            db.query(StoryAssetRow)
            .filter(
                StoryAssetRow.space_id == sid,
                StoryAssetRow.story_id == story_id_canon,
                StoryAssetRow.asset_id == asset_id_canon,
            )
            .one_or_none()
        )
        if not row:
            raise HTTPException(status_code=404, detail="asset not in story")

        db.delete(row)
        st.updated_at = datetime.utcnow()
        db.commit()

    return {"ok": True}


@router.post("/stories/{story_id}/documents", responses={200: {"model": OkResponse}})
def add_document_to_story(
    story_id: str,
    req: StoryAddDocumentRequest,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_editor_strict),
):
    sid = sctx.space_id
    _, story_id_canon = _id_raw_and_canon(sid, story_id)
    _, document_id_canon = _id_raw_and_canon(sid, req.document_id)

    with get_session() as db:
        st = (
            db.query(StoryRow)
            .filter(
                StoryRow.space_id == sid,
                StoryRow.id == story_id_canon,
                StoryRow.deleted_at.is_(None),
            )
            .one_or_none()
        )
        if not st:
            raise HTTPException(status_code=404, detail="story not found")

        doc = (
            db.query(DocumentRow)
            .filter(DocumentRow.space_id == sid, DocumentRow.id == document_id_canon)
            .one_or_none()
        )
        if not doc:
            raise HTTPException(status_code=404, detail="document not found")

        existing = (
            db.query(StoryDocumentRow)
            .filter(
                StoryDocumentRow.space_id == sid,
                StoryDocumentRow.story_id == story_id_canon,
                StoryDocumentRow.document_id == document_id_canon,
            )
            .one_or_none()
        )
        if existing:
            raise HTTPException(status_code=409, detail="document already in story")

        row = StoryDocumentRow(
            space_id=sid,
            story_id=story_id_canon,
            document_id=document_id_canon,
            position=int(req.position or 0),
            note=(req.note or "").strip(),
            created_at=datetime.utcnow(),
        )
        db.add(row)
        st.updated_at = datetime.utcnow()
        db.commit()

    return {"ok": True}


@router.delete("/stories/{story_id}/documents/{document_id}", responses={200: {"model": OkResponse}})
def remove_document_from_story(
    story_id: str,
    document_id: str,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_editor_strict),
):
    sid = sctx.space_id
    _, story_id_canon = _id_raw_and_canon(sid, story_id)
    _, document_id_canon = _id_raw_and_canon(sid, document_id)

    with get_session() as db:
        st = (
            db.query(StoryRow)
            .filter(
                StoryRow.space_id == sid,
                StoryRow.id == story_id_canon,
                StoryRow.deleted_at.is_(None),
            )
            .one_or_none()
        )
        if not st:
            raise HTTPException(status_code=404, detail="story not found")

        row = (
            db.query(StoryDocumentRow)
            .filter(
                StoryDocumentRow.space_id == sid,
                StoryDocumentRow.story_id == story_id_canon,
                StoryDocumentRow.document_id == document_id_canon,
            )
            .one_or_none()
        )
        if not row:
            raise HTTPException(status_code=404, detail="document not in story")

        db.delete(row)
        st.updated_at = datetime.utcnow()
        db.commit()

    return {"ok": True}