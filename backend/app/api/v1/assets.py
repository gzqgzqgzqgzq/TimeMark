from __future__ import annotations

import os

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse, RedirectResponse, Response
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.storage.asset_urls import asset_best_url
from app.core.storage.db import get_session
from app.core.storage.models import AssetRow
from app.core.utils.space import canon_id, split_canon_id

from app.core.auth import SpaceAuthContext, require_editor_strict, require_viewer
from app.api.v1.id_utils import _id_raw_and_canon

from app.api.v1.openapi_models import AssetListResponse, AssetSignedUrlResponse, DeleteAssetResponse

# English: keep consistent with frontend expectation and other modules
_ASSET_BACKEND_PREFIX = "/v1"
_ASSET_REDIRECT_TTL_S = 600
_ASSET_DEFAULT_TTL_S = 3600


def _asset_url(asset: AssetRow, *, expires_s: int = _ASSET_DEFAULT_TTL_S) -> str:
    """English: OSS -> signed URL; local -> backend /v1/assets/{id}."""
    return asset_best_url(asset, expires_s=expires_s, backend_prefix=_ASSET_BACKEND_PREFIX)


router = APIRouter(tags=["assets"])

# NOTE(important): Define more specific routes BEFORE the catch-all "/assets/{asset_id}"
# so that paths like "/assets/audio" are not swallowed by the dynamic route.




@router.get("/assets", responses={200: {"model": AssetListResponse}})
def list_assets(
    request: Request,
    sctx: SpaceAuthContext = Depends(require_viewer),
    mime_prefix: str | None = Query(None, description="Filter by MIME prefix, e.g. 'audio/' or 'image/'"),
    kind: str | None = Query(None, description="Filter by metadata_json.kind (best-effort, substring match)"),
    document_id: str | None = Query(None, description="Filter by document id (raw or canonical)"),
    include_url: bool = Query(False, description="If true, include a best-effort url for each asset"),
    include_total: bool = Query(False, description="If true, include db_total count for the filtered query"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    order: str = Query("desc", pattern="^(asc|desc)$"),
):
    """English:
    List assets within the current space.

    Notes:
    - This is primarily for management UI (e.g. list TTS audio assets).
    - By default it does NOT generate signed URLs (set include_url=1 if needed).
    """
    sid = sctx.space_id

    doc_id_canon = None
    if document_id:
        # English: Accept both raw and canonical document id.
        doc_id_canon = canon_id(sid, document_id)

    with get_session() as db:
        q = db.query(AssetRow).filter(AssetRow.space_id == sid)
        if mime_prefix:
            q = q.filter(AssetRow.mime.like(f"{mime_prefix}%"))
        if doc_id_canon:
            q = q.filter(AssetRow.document_id == doc_id_canon)
        if kind:
            # English: Best-effort filter. We store JSON as TEXT, so use substring match.
            # Example stored: {"type":"audio","kind":"tts"...}
            q = q.filter(AssetRow.metadata_json.like(f'%"kind":"{kind}"%'))

        if order == "asc":
            q = q.order_by(AssetRow.created_at.asc(), AssetRow.id.asc())
        else:
            q = q.order_by(AssetRow.created_at.desc(), AssetRow.id.desc())

        db_total = int(q.count()) if include_total else None
        rows = q.offset(offset).limit(limit).all()

    items = []
    for a in rows:
        try:
            _sid2, aid_raw = split_canon_id(a.id)
        except Exception:
            aid_raw = a.id

        url = None
        if include_url:
            p = str(a.path or "")
            is_oss = (a.storage_backend == "oss") or p.startswith("oss://")
            if is_oss:
                url = _asset_url(a, expires_s=_ASSET_DEFAULT_TTL_S)
            else:
                url = f"{_ASSET_BACKEND_PREFIX}/assets/{aid_raw}"

        items.append(
            {
                "asset_id": aid_raw,
                "asset_id_canon": a.id,
                "document_id": getattr(a, "document_id", None),
                "mime": getattr(a, "mime", ""),
                "path": getattr(a, "path", ""),
                "created_at": getattr(a, "created_at", None).isoformat() if getattr(a, "created_at", None) else None,
                "captured_at": getattr(a, "captured_at", None).isoformat() if getattr(a, "captured_at", None) else None,
                "storage_backend": getattr(a, "storage_backend", "local"),
                "url": url,
                "caption": getattr(a, "caption", ""),
            }
        )

    return {
        "ok": True,
        "space_id": sid,
        "db_total": db_total,
        "limit": limit,
        "offset": offset,
        "returned": len(items),
        "items": items,
    }


@router.get("/assets/audio", responses={200: {"model": AssetListResponse}})
def list_audio_assets(
    request: Request,
    sctx: SpaceAuthContext = Depends(require_viewer),
    kind: str | None = Query(None, description="Filter by metadata_json.kind (e.g. tts, tts_merged)"),
    include_url: bool = Query(True, description="Include url for each audio asset"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    """English: Convenience wrapper for listing audio assets."""
    return list_assets(
        request=request,
        sctx=sctx,
        mime_prefix="audio/",
        kind=kind,
        document_id=None,
        include_url=include_url,
        include_total=False,
        limit=limit,
        offset=offset,
        order="desc",
    )


@router.get(
    "/assets/{asset_id}",
    response_class=Response,
    responses={
        200: {
            "content": {
                "application/octet-stream": {
                    "schema": {"type": "string", "format": "binary"}
                }
            }
        },
        302: {"description": "Redirect to signed URL (OSS-backed assets)."},
    },
)
def get_asset(asset_id: str, request: Request, sctx: SpaceAuthContext = Depends(require_viewer)):
    """English:
    Return an asset file (local) or redirect to a signed URL (OSS).
    """
    sid = sctx.space_id
    asset_id_canon = canon_id(sid, asset_id)

    with get_session() as db:
        asset = db.query(AssetRow).filter(AssetRow.space_id == sid, AssetRow.id == asset_id_canon).one_or_none()
        if not asset:
            raise HTTPException(status_code=404, detail="asset not found")

        path_str = str(asset.path or "")
        is_oss = (asset.storage_backend == "oss") or path_str.startswith("oss://")
        if is_oss:
            signed = _asset_url(asset, expires_s=_ASSET_REDIRECT_TTL_S)
            if signed.startswith(f"{_ASSET_BACKEND_PREFIX}/assets/"):
                raise HTTPException(status_code=500, detail="OSS mapping missing")
            return RedirectResponse(signed, status_code=302)

        abs_path = os.path.join(settings.storage_dir, asset.path)
        if not os.path.exists(abs_path):
            raise HTTPException(status_code=404, detail="asset file missing on disk")

        filename = os.path.basename(abs_path)
        return FileResponse(abs_path, media_type=asset.mime, filename=filename)


@router.get("/assets/{asset_id}/url", responses={200: {"model": AssetSignedUrlResponse}})
def get_asset_signed_url(
    asset_id: str,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_viewer),
    expires_s: int = Query(_ASSET_DEFAULT_TTL_S, ge=60, le=86400),
):
    """English: Get a best-effort url for an asset (signed URL for OSS, backend URL for local)."""
    sid = sctx.space_id
    asset_id_raw, asset_id_canon = _id_raw_and_canon(sid, asset_id)

    with get_session() as db:
        asset = db.query(AssetRow).filter(AssetRow.space_id == sid, AssetRow.id == asset_id_canon).one_or_none()
        if not asset:
            raise HTTPException(status_code=404, detail="asset not found")

        path_str = str(asset.path or "")
        is_oss = (asset.storage_backend == "oss") or path_str.startswith("oss://")

        url = _asset_url(asset, expires_s=expires_s)
        return {
            "space_id": sid,
            "asset_id": asset_id_raw,
            "asset_id_canon": asset_id_canon,
            "url": url,
            "expires_s": (expires_s if is_oss else None),
        }


class UpdateAssetCaptionRequest(BaseModel):
    caption: str = Field(default="", max_length=10000)


@router.patch("/assets/{asset_id}")
def update_asset_caption(
    asset_id: str,
    body: UpdateAssetCaptionRequest,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_editor_strict),
):
    """Update the caption field of an asset."""
    sid = sctx.space_id
    _asset_id_raw, asset_id_canon = _id_raw_and_canon(sid, asset_id)

    with get_session() as db:
        asset = db.query(AssetRow).filter(
            AssetRow.space_id == sid, AssetRow.id == asset_id_canon
        ).one_or_none()
        if not asset:
            raise HTTPException(status_code=404, detail="asset not found")

        asset.caption = body.caption
        db.commit()

    return {"ok": True, "asset_id": asset_id, "caption": body.caption}


@router.delete("/assets/{asset_id}", responses={200: {"model": DeleteAssetResponse}})
def delete_asset_api(asset_id: str, request: Request, sctx: SpaceAuthContext = Depends(require_editor_strict)):
    from app.core.index.delete_ops import delete_asset

    sid = sctx.space_id
    try:
        return delete_asset(asset_id=asset_id, space_id=sid)  # type: ignore
    except TypeError:
        return delete_asset(asset_id=asset_id)
