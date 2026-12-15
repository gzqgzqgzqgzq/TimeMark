from __future__ import annotations

from typing import Any, Dict, Optional
import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from uuid import uuid4

from app.core.index.ingest import ingest_text, ingest_file
from app.core.index.ingest_images import ingest_image
from app.core.storage.db import get_session
from app.core.storage.models import AssetRow, DocumentRow
from app.core.utils.space import canon_id

from app.core.auth import SpaceAuthContext, require_editor_strict
from app.api.v1.id_utils import _augment_asset_fields, _augment_doc_fields
from app.api.v1.openapi_models import IngestFileResponse, IngestImageResponse, IngestTextResponse
from app.core.upload_limits import UploadTooLargeError


class IngestTextRequest(BaseModel):
    document_id: Optional[str] = Field(
        default="",
        description="Optional stable identifier for the document. If empty, the server generates one.",
    )
    text: str = Field(..., description="Raw text content")
    metadata: Dict[str, Any] = Field(default_factory=dict)
    allow_overwrite: bool = Field(
        default=False,
        description="Set true only after the user confirms replacing an existing document id.",
    )


router = APIRouter(tags=["ingest"])




def _is_audio_upload_file(file: UploadFile) -> bool:
    filename = (getattr(file, "filename", None) or "").lower().strip()
    content_type = (getattr(file, "content_type", None) or "").lower().strip()
    audio_exts = (".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".webm", ".mp4")
    return content_type.startswith("audio/") or filename.endswith(audio_exts)

def _new_raw_id(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex[:12]}"


def _document_exists(space_id: str, document_id: str) -> bool:
    did = canon_id(space_id, document_id)
    with get_session() as db:
        return db.get(DocumentRow, did) is not None


def _asset_exists(space_id: str, asset_id: str) -> bool:
    aid = canon_id(space_id, asset_id)
    with get_session() as db:
        return db.get(AssetRow, aid) is not None


def _generate_unique_document_id(space_id: str, prefix: str = "doc") -> str:
    for _ in range(20):
        raw_id = _new_raw_id(prefix)
        if not _document_exists(space_id, raw_id):
            return raw_id
    raise HTTPException(status_code=500, detail="Failed to generate a unique document id")


def _generate_unique_asset_id(space_id: str, prefix: str = "asset") -> str:
    for _ in range(20):
        raw_id = _new_raw_id(prefix)
        if not _asset_exists(space_id, raw_id):
            return raw_id
    raise HTTPException(status_code=500, detail="Failed to generate a unique asset id")


def _reject_duplicate(kind: str, raw_id: str) -> None:
    raise HTTPException(
        status_code=409,
        detail=(
            f"{kind} id '{raw_id}' already exists. "
            "Choose another id, or confirm overwrite and retry with allow_overwrite=true."
        ),
    )


def _asset_is_system_audio_source(asset: AssetRow) -> bool:
    mime = str(getattr(asset, "mime", None) or "").strip().lower()
    if not mime.startswith("audio/"):
        return False

    try:
        meta = json.loads(getattr(asset, "metadata_json", None) or "{}")
    except Exception:
        meta = {}

    return (
        str(meta.get("source_type") or "").strip().lower() == "upload_audio_ingest"
        or str(meta.get("upload_source_type") or "").strip().lower() == "upload_audio_asr"
        or str(meta.get("kind") or "").strip().lower() == "ingest"
    )


def _document_has_system_audio_source(space_id: str, document_id: str) -> bool:
    doc_id_canon = canon_id(space_id, document_id)
    with get_session() as db:
        assets = (
            db.query(AssetRow)
            .filter(AssetRow.space_id == space_id, AssetRow.document_id == doc_id_canon)
            .all()
        )
        return any(_asset_is_system_audio_source(a) for a in assets)


def _reject_asr_overwrite_from_text_or_file(raw_id: str) -> None:
    raise HTTPException(
        status_code=409,
        detail=(
            f"Document id '{raw_id}' belongs to an audio ASR transcript. "
            "Edit the transcript with PATCH /documents/{document_id}, or re-upload audio with the same Audio ID."
        ),
    )


def _reject_audio_overwrite_of_normal_document(raw_id: str) -> None:
    raise HTTPException(
        status_code=409,
        detail=(
            f"Audio ID '{raw_id}' is already used as an existing Document ID. "
            "The linked source audio has been removed or this is a normal document, "
            "so audio ingest will not overwrite it. Delete or rename that document first, "
            "or choose a different Audio ID."
        ),
    )


@router.post("/ingest/text", responses={200: {"model": IngestTextResponse}})
def ingest_text_api(req: IngestTextRequest, request: Request, sctx: SpaceAuthContext = Depends(require_editor_strict)):
    sid = sctx.space_id
    provided_document_id = str(req.document_id or "").strip()
    real_document_id = provided_document_id or _generate_unique_document_id(sid, prefix="text")

    if provided_document_id and _document_has_system_audio_source(sid, provided_document_id):
        _reject_asr_overwrite_from_text_or_file(provided_document_id)

    if provided_document_id and not req.allow_overwrite and _document_exists(sid, provided_document_id):
        _reject_duplicate("Document", provided_document_id)

    try:
        resp = ingest_text(document_id=real_document_id, text=req.text, metadata=req.metadata, space_id=sid)  # type: ignore
    except TypeError:
        resp = ingest_text(document_id=real_document_id, text=req.text, metadata=req.metadata)

    if isinstance(resp, dict):
        _augment_doc_fields(sid, resp, key="document_id")
    return resp


@router.post("/ingest/file", responses={200: {"model": IngestFileResponse}})
def ingest_file_api(
    request: Request,
    sctx: SpaceAuthContext = Depends(require_editor_strict),
    document_id: str = Form("", description="Optional. If empty, server will generate one."),
    language: Optional[str] = Form(default=None, description="Optional. Only used for audio ASR."),
    allow_overwrite: bool = Form(False, description="Set true only after the user confirms replacing an existing document id."),
    file: UploadFile = File(...),
):
    sid = sctx.space_id
    provided_document_id = str(document_id or "").strip()
    is_audio_upload = _is_audio_upload_file(file)
    generated_prefix = "audio" if is_audio_upload else "file"
    real_document_id = provided_document_id or _generate_unique_document_id(sid, prefix=generated_prefix)

    existing_document = bool(provided_document_id and _document_exists(sid, provided_document_id))
    existing_is_asr = bool(provided_document_id and _document_has_system_audio_source(sid, provided_document_id))

    if provided_document_id and existing_is_asr and not is_audio_upload:
        _reject_asr_overwrite_from_text_or_file(provided_document_id)

    if provided_document_id and is_audio_upload and existing_document and not existing_is_asr:
        _reject_audio_overwrite_of_normal_document(provided_document_id)

    if provided_document_id and not allow_overwrite and existing_document:
        _reject_duplicate("Document", provided_document_id)

    try:
        resp = ingest_file(document_id=real_document_id, upload=file, space_id=sid, language=language)  # type: ignore
    except TypeError:
        # Backward-compat: older ingest_file signature without language/space_id
        try:
            resp = ingest_file(document_id=real_document_id, upload=file)
        except UploadTooLargeError as e:
            raise HTTPException(status_code=413, detail=str(e))
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    except UploadTooLargeError as e:
        raise HTTPException(status_code=413, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        # English: upstream ASR/TTS failures look like gateway errors
        raise HTTPException(status_code=502, detail=str(e))

    if isinstance(resp, dict):
        _augment_doc_fields(sid, resp, key="document_id")
        if resp.get("audio_asset_id") is not None:
            _augment_asset_fields(sid, resp, key="audio_asset_id")
        if resp.get("audio_asset_document_id") is not None:
            _augment_doc_fields(sid, resp, key="audio_asset_document_id")
    return resp


@router.post("/ingest/image", responses={200: {"model": IngestImageResponse}})
def ingest_image_api(
    request: Request,
    sctx: SpaceAuthContext = Depends(require_editor_strict),
    file: UploadFile = File(...),
    asset_id: str = Form("", description="Optional. If empty, server will generate one."),
    document_id: str = Form("", description="Deprecated. Image-to-document linking is disabled; use stories instead."),
    caption: str = Form("", description="Optional short caption for UI/search."),
    captured_at: str = Form(
        "",
        description="Optional. Capture time (e.g. ISO string or 'YYYY-MM-DDTHH:MM'). User input overrides EXIF.",
    ),
    auto_exif: bool = Form(
        False,
        description="Optional. If true, server will try to extract EXIF and fill captured_at / append GPS/camera to caption based on settings.",
    ),
    allow_overwrite: bool = Form(False, description="Set true only after the user confirms replacing an existing asset id."),
):
    sid = sctx.space_id
    provided_asset_id = str(asset_id or "").strip()
    real_asset_id = provided_asset_id or _generate_unique_asset_id(sid, prefix="asset")

    if provided_asset_id and not allow_overwrite and _asset_exists(sid, provided_asset_id):
        _reject_duplicate("Asset", provided_asset_id)

    if str(document_id or "").strip():
        raise HTTPException(
            status_code=400,
            detail="Image-to-document linking is disabled. Use stories to connect images and documents.",
        )

    try:
        resp = ingest_image(
            upload=file,
            asset_id=real_asset_id,
            document_id=None,
            caption=(caption or ""),
            captured_at=(captured_at or ""),
            auto_exif=bool(auto_exif),
            space_id=sid,
        )
    except UploadTooLargeError as e:
        raise HTTPException(status_code=413, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))

    if isinstance(resp, dict):
        _augment_asset_fields(sid, resp, key="asset_id")
        if "document_id" in resp and resp.get("document_id") is not None:
            _augment_doc_fields(sid, resp, key="document_id")
    return resp
