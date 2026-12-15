"""Speech API endpoints.

English:
- /speech/asr: upload audio -> text
- /speech/tts: text -> audio (URL)
"""

from __future__ import annotations

from typing import Optional, List

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, Body
from fastapi.responses import Response
from starlette.requests import Request
from pydantic import BaseModel

from app.core.auth import SpaceAuthContext, require_space_role
from app.core.speech.service import asr_bytes, tts_text, tts_text_bytes, merge_tts_segments, merge_tts_segments_bytes
from app.core.speech.text_cleaner import build_tts_friendly_text
from app.core.storage.db import get_session
from app.core.upload_limits import UploadTooLargeError, assert_upload_size

from app.api.v1.openapi_models import SpeechASRResponse, SpeechTTSResponse, SpeechTTSMergeResponse


router = APIRouter(tags=["speech"])


@router.post("/speech/asr", responses={200: {"model": SpeechASRResponse}})
async def speech_asr(
    request: Request,
    audio: UploadFile = File(...),
    language: Optional[str] = Form(default=None),
    sctx: SpaceAuthContext = Depends(require_space_role("viewer")),
):
    sid = sctx.space_id
    raw = await audio.read()
    try:
        assert_upload_size(raw, label="Audio")
    except UploadTooLargeError as e:
        raise HTTPException(status_code=413, detail=str(e))
    mime = audio.content_type or "application/octet-stream"
    r = asr_bytes(raw, mime=mime, language=language)
    return {"space_id": sid, "text": r.text, "provider": r.provider, "model": r.model}


@router.post("/speech/tts", responses={200: {"model": SpeechTTSResponse}})
async def speech_tts(
    request: Request,
    text: str = Form(...),
    voice: Optional[str] = Form(default=None),
    language_type: Optional[str] = Form(default=None),
    fmt: Optional[str] = Form(default=None),
    store_mode: Optional[str] = Form(default=None),
    sctx: SpaceAuthContext = Depends(require_space_role("viewer")),
    db=Depends(get_session),
):
    sid = sctx.space_id
    # English: Standalone TTS should not read raw citation/asset IDs aloud.
    safe_text = build_tts_friendly_text(text, language=language_type)
    payload = tts_text(
        db,
        request,
        space_id=sid,
        text=safe_text,
        voice=voice,
        language_type=language_type,
        fmt=fmt,
        store_mode=store_mode,
    )
    payload["space_id"] = sid
    return payload


@router.post(
    "/speech/tts/file",
    response_class=Response,
    responses={200: {"content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}}}},
)
async def speech_tts_file(
    request: Request,
    text: str = Form(...),
    voice: Optional[str] = Form(default=None),
    language_type: Optional[str] = Form(default=None),
    fmt: Optional[str] = Form(default=None),
    sctx: SpaceAuthContext = Depends(require_space_role("viewer")),
):
    """English:
    TTS that returns raw audio bytes (no AssetRow persistence).

    Use this when you want "temporary" audio playback or download without adding a DB record.
    """
    sid = sctx.space_id
    # English: Standalone TTS file export should not read raw citation/asset IDs aloud.
    safe_text = build_tts_friendly_text(text, language=language_type)
    r = tts_text_bytes(text=safe_text, voice=voice, language_type=language_type, fmt=fmt)
    filename = f"tts.{r['format']}" if r.get("format") else "tts.wav"
    return Response(
        content=r["audio_bytes"],
        media_type=r.get("mime") or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


class TTSSegmentIn(BaseModel):
    audio_url: Optional[str] = None
    asset_id: Optional[str] = None
    mime: Optional[str] = None
    format: Optional[str] = None
    provider: Optional[str] = None
    model: Optional[str] = None
    index: Optional[int] = None


class TTSMergeIn(BaseModel):
    segments: List[TTSSegmentIn]


@router.post("/speech/tts/merge", responses={200: {"model": SpeechTTSMergeResponse}})
async def speech_tts_merge(
    request: Request,
    body: TTSMergeIn = Body(...),
    sctx: SpaceAuthContext = Depends(require_space_role("viewer")),
    db=Depends(get_session),
):
    """Merge TTS segments into one WAV asset (used by one-click export)."""
    sid = sctx.space_id
    segs = [s.model_dump(exclude_none=True) for s in (body.segments or [])]
    merged = merge_tts_segments(db, request, space_id=sid, segments=segs)
    merged["space_id"] = sid
    return merged


@router.post(
    "/speech/tts/merge/file",
    response_class=Response,
    responses={200: {"content": {"audio/wav": {"schema": {"type": "string", "format": "binary"}}}}},
)
async def speech_tts_merge_file(
    request: Request,
    body: TTSMergeIn = Body(...),
    sctx: SpaceAuthContext = Depends(require_space_role("viewer")),
    db=Depends(get_session),
):
    """English:
    Merge TTS segments and return raw WAV bytes (no AssetRow persistence).

    This is useful when you want export-like audio output but do NOT want to create an asset record.
    """
    sid = sctx.space_id
    segs = [s.model_dump(exclude_none=True) for s in (body.segments or [])]
    r = merge_tts_segments_bytes(db, request, space_id=sid, segments=segs)
    return Response(
        content=r["audio_bytes"],
        media_type=r.get("mime") or "audio/wav",
        headers={"Content-Disposition": 'attachment; filename="tts_merged.wav"'},
    )
