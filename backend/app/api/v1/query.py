from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Request, File, Form, UploadFile, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.core.auth import SpaceAuthContext, require_space_role
from app.core.retrieval.pipeline import (
    retrieve_chunks,
    retrieve_images,
    answer_with_rag,
    get_system_prompt,
    build_generation_system_prompt,
    enforce_citations_if_needed,
    # Phase1: orchestrated entrypoints (meta-rag vs legacy switch is centralized in pipeline)
    answer_orchestrated,
    prepare_orchestrated_for_stream,
)
from app.core.speech.service import asr_bytes, tts_text_segments, tts_iter_segments
from app.core.speech.text_cleaner import build_tts_friendly_text
from app.core.storage.db import get_session
from app.core.config import settings
from app.core.upload_limits import UploadTooLargeError, assert_upload_size

from app.api.v1.id_utils import (
    _id_raw_and_canon,
    _augment_asset_fields,
    _augment_doc_fields,
    _augment_chunk_fields,
    _augment_image_item_fields,
)

from app.api.v1.openapi_models import (
    QueryAnswerResponse,
    QueryAnswerVoiceResponse,
    QueryDocsResponse,
    QueryImagesResponse,
    QuerySearchResponse,
)

# ---------------------------------------------------------------------
# Query schemas
# ---------------------------------------------------------------------


class QueryRequest(BaseModel):
    query: str
    top_k: int = 5
    include_reasoning: bool = False


class QueryAnswerRequest(QueryRequest):
    # English:
    # - None: auto-select based on generator policy / available images (default, backward compatible)
    # - True: force try VLM first
    # - False: force disable VLM
    use_vlm: Optional[bool] = None


class SearchRequest(BaseModel):
    query: str
    top_k_text: int = 5
    top_k_images: int = 5


router = APIRouter(tags=["query"])

# ---------------------------------------------------------------------
# Local helpers (kept here to avoid a large monolithic routes.py)
# ---------------------------------------------------------------------

# English: keep the same behavior as before (frontend expects /v1 prefix)
_ASSET_BACKEND_PREFIX = "/v1"


def _ensure_items_have_url(items: List[Dict[str, Any]]) -> None:
    """
    English:
    Backward-compatible fallback: if a result item doesn't contain 'url',
    fall back to backend /v1/assets/{asset_id}.

    Note:
    Prefer canonical IDs when available to avoid ambiguity across spaces.
    """
    for it in items:
        if it.get("url"):
            continue
        aid = it.get("asset_id_canon") or it.get("asset_id")
        if aid:
            it["url"] = f"{_ASSET_BACKEND_PREFIX}/assets/{aid}"


def _sse(event: str, data: Any) -> str:
    payload = json.dumps(data, ensure_ascii=False)
    return f"event: {event}\ndata: {payload}\n\n"


# -------------------------
# Safe-call wrappers (avoid breaking when function signatures are not fully synced)
# -------------------------


def _call_retrieve_chunks(query: str, *, top_k: int, space_id: str, user_id: str | None = None):
    try:
        return retrieve_chunks(query, top_k=top_k, space_id=space_id, user_id=user_id)  # type: ignore
    except TypeError:
        return retrieve_chunks(query, top_k=top_k)


def _call_retrieve_images(query: str, *, top_k: int, space_id: str, user_id: str | None = None):
    try:
        return retrieve_images(query, top_k=top_k, space_id=space_id, user_id=user_id)  # type: ignore
    except TypeError:
        return retrieve_images(query, top_k=top_k)


def _call_answer_with_rag(query: str, *, top_k: int, space_id: str, user_id: str | None = None):
    try:
        return answer_with_rag(query, top_k=top_k, space_id=space_id, user_id=user_id)  # type: ignore
    except TypeError:
        return answer_with_rag(query, top_k=top_k)


# -------------------------
# ID normalization helpers (raw + canonical)
# -------------------------


def _normalize_chunk_list(space_id: str, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    for it in items:
        if isinstance(it, dict):
            _augment_chunk_fields(space_id, it)
    return items


def _normalize_image_list(space_id: str, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    for it in items:
        if isinstance(it, dict):
            _augment_image_item_fields(space_id, it)
    return items


def _chunk_meta_for_export(c: Dict[str, Any]) -> Dict[str, Any]:
    """English: Keep stream/export source payload compact but useful for UI and PDF evidence sections."""
    text = c.get("text") or c.get("snippet") or c.get("content") or c.get("excerpt") or c.get("passage")
    metadata = c.get("metadata") if isinstance(c.get("metadata"), dict) else {}
    return {
        "chunk_id": c.get("chunk_id"),
        "chunk_id_raw": c.get("chunk_id_raw"),
        "chunk_id_canon": c.get("chunk_id_canon"),
        "score": c.get("score"),
        "document_id": c.get("document_id"),
        "document_id_canon": c.get("document_id_canon"),
        "text": text,
        "snippet": text,
        "title": c.get("title") or metadata.get("title") or metadata.get("file_name") or metadata.get("filename"),
        "document_title": c.get("document_title") or metadata.get("document_title") or metadata.get("title"),
        "metadata": metadata,
    }


def _image_meta_for_export(i: Dict[str, Any]) -> Dict[str, Any]:
    """English: Preserve enough image metadata for previews and high-quality PDF captions."""
    return {
        "asset_id": i.get("asset_id"),
        "asset_id_canon": i.get("asset_id_canon"),
        "document_id": i.get("document_id"),
        "document_id_canon": i.get("document_id_canon"),
        "score": i.get("score"),
        "vec_score": i.get("vec_score"),
        "vec_score_norm": i.get("vec_score_norm"),
        "face_score": i.get("face_score"),
        "caption_score": i.get("caption_score"),
        "caption_vec_score": i.get("caption_vec_score"),
        "caption_vec_score_norm": i.get("caption_vec_score_norm"),
        "path": i.get("path"),
        "mime": i.get("mime"),
        "url": i.get("url"),
        "caption": i.get("caption"),
        "captured_at": i.get("captured_at"),
    }


def _generate_answer_detailed(
    *,
    query_original: str,
    query_for_generation: str,
    chunks: List[Dict[str, Any]],
    images: List[Dict[str, Any]],
    images_for_generation: List[Dict[str, Any]],
    generator_mode: str,
    include_reasoning: bool,
    force_vlm: Optional[bool] = None,
    relation_context_text: Optional[str] = None,
) -> Dict[str, Any]:
    from app.core.providers.llm import get_chat_provider
    from app.core.providers.vlm import get_vlm_provider

    system_prompt = build_generation_system_prompt(
        query_original,
        relation_context_text=relation_context_text,
    )
    gm = str(generator_mode or "llm").lower()

    if force_vlm is False:
        use_vlm_now = False
    elif force_vlm is True:
        use_vlm_now = True
    else:
        use_vlm_now = gm in ("vlm", "dual", "auto")

    vlm = None
    if use_vlm_now and images_for_generation:
        try:
            vlm = get_vlm_provider()
        except Exception:
            vlm = None
            use_vlm_now = False
    else:
        use_vlm_now = False

    if use_vlm_now and vlm is not None and images_for_generation:
        result = vlm.chat_mm_detailed(
            system=system_prompt,
            user=query_for_generation,
            context_chunks=chunks,
            images=images_for_generation,
            include_reasoning=include_reasoning,
        )
        return {
            "answer": str(result.get("answer") or ""),
            "reasoning": result.get("reasoning"),
            "used_vlm": True,
        }

    llm = get_chat_provider()
    result = llm.chat_detailed(
        system=system_prompt,
        user=query_for_generation,
        context_chunks=chunks,
        include_reasoning=include_reasoning,
    )
    return {
        "answer": str(result.get("answer") or ""),
        "reasoning": result.get("reasoning"),
        "used_vlm": False,
    }


def _build_answer_response_with_optional_reasoning(
    *,
    sid: str,
    user_id: Optional[str],
    query_original: str,
    top_k: int,
    has_audio: bool,
    include_reasoning: bool,
    force_vlm: Optional[bool] = None,
) -> Dict[str, Any]:
    prep = prepare_orchestrated_for_stream(query_original, top_k=top_k, space_id=sid, user_id=user_id, has_audio=has_audio)

    q_for_generation = str(prep.get("query_used") or query_original)
    chunks = prep.get("chunks") or []
    images = prep.get("images") or []
    images_for_generation = prep.get("images_for_generation") or images
    generator_mode = str(prep.get("generator_mode") or "llm")
    relation_context_text = str(prep.get("relation_context_text") or "")

    meta_extra = {
        "strategy": prep.get("strategy") or prep.get("retrieval_plan"),
        "verifier": prep.get("verifier") or {"pre": prep.get("verifier_pre"), "post": None},
        "retry_count": prep.get("retry_count"),
        "evidence_stats": prep.get("evidence_stats"),
        "trace": prep.get("trace"),
        "query_retrieval": prep.get("query_retrieval"),
        "query_used": q_for_generation if q_for_generation != query_original else None,
        "relation_context_text": relation_context_text or None,
    }

    _normalize_chunk_list(sid, chunks)
    _normalize_image_list(sid, images)
    _ensure_items_have_url(images)

    generated = _generate_answer_detailed(
        query_original=query_original,
        query_for_generation=q_for_generation,
        chunks=chunks,
        images=images,
        images_for_generation=images_for_generation,
        generator_mode=generator_mode,
        include_reasoning=include_reasoning,
        force_vlm=force_vlm,
        relation_context_text=relation_context_text,
    )

    final_answer = enforce_citations_if_needed(
        query=query_original,
        draft_answer=str(generated.get("answer") or ""),
        chunks=chunks,
        images=images,
        relation_context_text=relation_context_text,
    )

    resp: Dict[str, Any] = {
        "space_id": sid,
        "query": query_original,
        "answer": final_answer,
        "chunks": chunks,
        "images": images,
        **{k: v for k, v in meta_extra.items() if v is not None},
    }

    if include_reasoning:
        reasoning_text = generated.get("reasoning")
        if reasoning_text:
            resp["reasoning"] = str(reasoning_text)
        resp["reasoning_enabled"] = True

    return resp

# ---------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------


@router.post("/query/docs", responses={200: {"model": QueryDocsResponse}})
def query_docs(req: QueryRequest, request: Request, sctx: SpaceAuthContext = Depends(require_space_role("viewer"))):
    sid = sctx.space_id
    chunks = _call_retrieve_chunks(req.query, top_k=req.top_k, space_id=sid, user_id=sctx.user_id)
    _normalize_chunk_list(sid, chunks)
    return {"space_id": sid, "query": req.query, "chunks": chunks}


@router.post("/query/images", responses={200: {"model": QueryImagesResponse}})
def query_images(req: QueryRequest, request: Request, sctx: SpaceAuthContext = Depends(require_space_role("viewer"))):
    sid = sctx.space_id
    images = _call_retrieve_images(req.query, top_k=req.top_k, space_id=sid, user_id=sctx.user_id)
    _normalize_image_list(sid, images)
    _ensure_items_have_url(images)
    return {"space_id": sid, "query": req.query, "images": images}


@router.post("/query/search", responses={200: {"model": QuerySearchResponse}})
def query_search(req: SearchRequest, request: Request, sctx: SpaceAuthContext = Depends(require_space_role("viewer"))):
    sid = sctx.space_id
    chunks = _call_retrieve_chunks(req.query, top_k=req.top_k_text, space_id=sid, user_id=sctx.user_id)
    images = _call_retrieve_images(req.query, top_k=req.top_k_images, space_id=sid, user_id=sctx.user_id)
    _normalize_chunk_list(sid, chunks)
    _normalize_image_list(sid, images)
    _ensure_items_have_url(images)
    return {"space_id": sid, "query": req.query, "text_chunks": chunks, "images": images}


@router.post("/query/answer", responses={200: {"model": QueryAnswerResponse}})
def query_answer(req: QueryAnswerRequest, request: Request, sctx: SpaceAuthContext = Depends(require_space_role("viewer"))):
    sid = sctx.space_id

    if req.include_reasoning or req.use_vlm is not None:
        return _build_answer_response_with_optional_reasoning(
            sid=sid,
            user_id=sctx.user_id,
            query_original=req.query,
            top_k=req.top_k,
            has_audio=False,
            include_reasoning=bool(req.include_reasoning),
            force_vlm=req.use_vlm,
        )

    # Phase1: switch meta-rag vs legacy inside pipeline (not in route)
    resp = answer_orchestrated(req.query, top_k=req.top_k, space_id=sid, user_id=sctx.user_id, has_audio=False)

    if isinstance(resp, dict):
        chunks = resp.get("chunks")
        images = resp.get("images")
        if isinstance(chunks, list):
            _normalize_chunk_list(sid, chunks)  # type: ignore[arg-type]
        if isinstance(images, list):
            _normalize_image_list(sid, images)  # type: ignore[arg-type]
            _ensure_items_have_url(images)  # type: ignore[arg-type]
    return resp


@router.post("/query/answer/voice", responses={200: {"model": QueryAnswerVoiceResponse}})
async def query_answer_voice(
    request: Request,
    audio: Optional[UploadFile] = File(default=None),
    query: Optional[str] = Form(default=None),
    top_k: int = Form(5),
    language: Optional[str] = Form(default=None),
    with_tts: bool = Form(default=True),
    include_reasoning: bool = Form(default=False),
    use_vlm: Optional[bool] = Form(default=None),
    tts_voice: Optional[str] = Form(default=None),
    tts_language_type: Optional[str] = Form(default=None),
    tts_format: Optional[str] = Form(default=None),
    tts_store_mode: Optional[str] = Form(default=None),
    sctx: SpaceAuthContext = Depends(require_space_role("viewer")),
    db=Depends(get_session),
):
    """Voice RAG: audio input -> ASR -> RAG answer -> optional TTS.

    English:
    - This is a new endpoint and does not change existing /query/answer behavior.
    - It returns the same answer payload, plus a `speech` field.
    """
    sid = sctx.space_id

    # 1) Decide input: text or audio
    q = (query or "").strip()

    asr = None
    if not q:
        if audio is None:
            raise HTTPException(status_code=400, detail="Either 'audio' file or 'query' text must be provided.")
        raw = await audio.read()
        try:
            assert_upload_size(raw, label="Audio")
        except UploadTooLargeError as e:
            raise HTTPException(status_code=413, detail=str(e))
        mime = audio.content_type or "application/octet-stream"
        asr = asr_bytes(raw, mime=mime, language=language)
        q = asr.text.strip() or ""

    # 2) RAG answer (Phase1: orchestrated switch in pipeline)
    if include_reasoning or use_vlm is not None:
        resp = _build_answer_response_with_optional_reasoning(
            sid=sid,
            user_id=sctx.user_id,
            query_original=q,
            top_k=top_k,
            has_audio=bool(asr),
            include_reasoning=bool(include_reasoning),
            force_vlm=use_vlm,
        )
    else:
        resp = answer_orchestrated(q, top_k=top_k, space_id=sid, user_id=sctx.user_id, has_audio=bool(asr))

        # Normalize IDs + image URLs (keep consistent with /query/answer)
        if isinstance(resp, dict):
            chunks = resp.get("chunks")
            images = resp.get("images")
            if isinstance(chunks, list):
                _normalize_chunk_list(sid, chunks)  # type: ignore[arg-type]
            if isinstance(images, list):
                _normalize_image_list(sid, images)  # type: ignore[arg-type]
                _ensure_items_have_url(images)  # type: ignore[arg-type]

    # 3) Optional TTS
    speech_meta = {
        "asr": {"text": q, "provider": (asr.provider if asr else "text"), "model": (asr.model if asr else None)},
        "tts": None,
    }

    if with_tts and isinstance(resp, dict):
        # English: Keep raw citation IDs in the visible answer/PDF, but do not let TTS read them aloud.
        answer_text = build_tts_friendly_text(
            str(resp.get("answer", "")),
            chunks=resp.get("chunks") if isinstance(resp.get("chunks"), list) else [],
            images=resp.get("images") if isinstance(resp.get("images"), list) else [],
            query=q,
            language=tts_language_type,
        )
        tts_payload = tts_text_segments(
            db,
            request,
            space_id=sid,
            text=answer_text,
            voice=tts_voice,
            language_type=tts_language_type,
            fmt=tts_format,
            store_mode=tts_store_mode,
        )
        speech_meta["tts"] = tts_payload

    if isinstance(resp, dict):
        resp["speech"] = speech_meta

    return resp


@router.post(
    "/query/answer/stream",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {"schema": {"type": "string"}}}}},
)
def query_answer_stream(req: QueryAnswerRequest, request: Request, sctx: SpaceAuthContext = Depends(require_space_role("viewer"))):
    from app.core.providers.llm import get_chat_provider
    from app.core.providers.vlm import get_vlm_provider

    sid = sctx.space_id

    def event_gen():
        try:
            yield _sse("status", {"stage": "retrieval", "message": "Retrieving evidence...", "space_id": sid})

            # Phase1: preparation (meta-rag vs legacy) is centralized in pipeline
            prep = prepare_orchestrated_for_stream(req.query, top_k=req.top_k, space_id=sid, user_id=sctx.user_id, has_audio=False)

            q_for_generation = str(prep.get("query_used") or req.query)
            chunks = prep.get("chunks") or []
            images = prep.get("images") or []
            images_for_generation = prep.get("images_for_generation") or images
            generator_mode = str(prep.get("generator_mode") or "llm")
            relation_context_text = str(prep.get("relation_context_text") or "")

            meta_extra = {
                # keep optional meta fields (backward compatible - frontend may ignore)
                "strategy": prep.get("strategy") or prep.get("retrieval_plan"),
                "verifier": prep.get("verifier") or {"pre": prep.get("verifier_pre"), "post": None},
                "retry_count": prep.get("retry_count"),
                "evidence_stats": prep.get("evidence_stats"),
                "trace": prep.get("trace"),
                "query_retrieval": prep.get("query_retrieval"),
                "query_used": q_for_generation if q_for_generation != req.query else None,
                "relation_context_text": relation_context_text or None,
            }

            _normalize_chunk_list(sid, chunks)
            _normalize_image_list(sid, images)
            _ensure_items_have_url(images)

            yield _sse(
                "meta",
                {
                    "space_id": sid,
                    "query": req.query,
                    "chunks": [_chunk_meta_for_export(c) for c in chunks],
                    "images": [_image_meta_for_export(i) for i in images],
                    **{k: v for k, v in (meta_extra or {}).items() if v is not None},
                },
            )

            system_prompt = build_generation_system_prompt(
                req.query,
                relation_context_text=relation_context_text,
            )
            answer_parts: List[str] = []

            # English: generator_mode may be "vlm"/"llm"/"dual" or "auto" (legacy)
            gm = str(generator_mode).lower()
            use_vlm_now = gm in ("vlm", "dual", "auto")

            # English: Resolve VLM provider lazily to avoid failing the stream when VLM config is missing.
            vlm = None
            if use_vlm_now and images_for_generation:
                try:
                    vlm = get_vlm_provider()
                except Exception as e:
                    vlm = None
                    use_vlm_now = False
                    yield _sse(
                        "status",
                        {
                            "stage": "generation",
                            "message": f"VLM unavailable ({str(e)}); falling back to LLM streaming...",
                            "space_id": sid,
                        },
                    )
            else:
                use_vlm_now = False

            if use_vlm_now and vlm is not None and images_for_generation:
                yield _sse("status", {"stage": "generation", "message": "Generating answer (VLM streaming)...", "space_id": sid})
                for ev in vlm.chat_mm_stream_detailed(
                    system=system_prompt,
                    user=q_for_generation,
                    context_chunks=chunks,
                    images=images_for_generation,
                    include_reasoning=req.include_reasoning,
                ):
                    if ev.get("type") == "reasoning" and req.include_reasoning:
                        piece = str(ev.get("content") or "")
                        if piece:
                            yield _sse("reasoning", {"text": piece})
                    elif ev.get("type") == "delta":
                        piece = str(ev.get("content") or "")
                        if piece:
                            answer_parts.append(piece)
                            yield _sse("delta", {"text": piece})
                    elif ev.get("type") == "usage":
                        yield _sse("usage", ev["usage"])
            else:
                llm = get_chat_provider()
                yield _sse("status", {"stage": "generation", "message": "Generating answer (LLM streaming)...", "space_id": sid})
                for ev in llm.chat_stream_detailed(
                    system=system_prompt,
                    user=q_for_generation,
                    context_chunks=chunks,
                    include_reasoning=req.include_reasoning,
                ):
                    if ev.get("type") == "reasoning" and req.include_reasoning:
                        piece = str(ev.get("content") or "")
                        if piece:
                            yield _sse("reasoning", {"text": piece})
                    elif ev.get("type") == "delta":
                        piece = str(ev.get("content") or "")
                        if piece:
                            answer_parts.append(piece)
                            yield _sse("delta", {"text": piece})
                    elif ev.get("type") == "usage":
                        yield _sse("usage", ev["usage"])

            full_answer = "".join(answer_parts).strip()
            if full_answer:
                corrected = enforce_citations_if_needed(query=req.query, draft_answer=full_answer, chunks=chunks, images=images)
                if corrected.strip() != full_answer:
                    # English: Optional event so frontend can replace the streamed text with a citation-enforced final answer.
                    yield _sse("final", {"space_id": sid, "answer": corrected, "replace": True})

            yield _sse("done", {"ok": True, "space_id": sid})
        except (GeneratorExit, BrokenPipeError, ConnectionResetError):
            return
        except Exception as e:
            yield _sse("error", {"ok": False, "space_id": sid, "message": str(e)})

    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return StreamingResponse(event_gen(), media_type="text/event-stream", headers=headers)


@router.post(
    "/query/answer/voice/stream",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {"schema": {"type": "string"}}}}},
)
def query_answer_voice_stream(
    request: Request,
    audio: Optional[UploadFile] = File(default=None),
    query: Optional[str] = Form(default=None),
    top_k: int = Form(5),
    language: Optional[str] = Form(default=None),
    with_tts: bool = Form(default=True),
    include_reasoning: bool = Form(default=False),
    tts_voice: Optional[str] = Form(default=None),
    tts_language_type: Optional[str] = Form(default=None),
    tts_format: Optional[str] = Form(default=None),
    tts_store_mode: Optional[str] = Form(default=None),
    use_vlm: Optional[bool] = Form(default=None),
    sctx: SpaceAuthContext = Depends(require_space_role("viewer")),
    db=Depends(get_session),
):
    """Voice RAG (stream): optional audio input -> ASR -> RAG answer stream -> optional TTS.

    English:
    - This endpoint streams SSE events, compatible with the existing /query/answer/stream UI.
    - Event types: status, asr, meta, delta, usage, tts_segment, tts, final, done, error.
    - We implement the generator as a *sync* iterator so Starlette runs it in a threadpool.
    """

    from app.core.providers.llm import get_chat_provider
    from app.core.providers.vlm import get_vlm_provider

    sid = sctx.space_id

    # -----------------------------------------------------------------
    # English: Pre-read audio bytes BEFORE StreamingResponse starts.
    # -----------------------------------------------------------------
    q0 = (query or "").strip()
    audio_bytes: Optional[bytes] = None
    audio_mime = "application/octet-stream"

    if not q0 and audio is not None:
        try:
            audio.file.seek(0)
        except Exception:
            pass

        try:
            audio_bytes = audio.file.read()
            assert_upload_size(audio_bytes, label="Audio")
        except UploadTooLargeError as e:
            raise HTTPException(status_code=413, detail=str(e))
        except Exception:
            audio_bytes = None

        audio_mime = audio.content_type or "application/octet-stream"

    def event_gen():
        try:
            # 1) Decide input: text or audio (ASR)
            q = q0
            asr = None

            if not q:
                if audio_bytes is None:
                    yield _sse(
                        "error",
                        {"ok": False, "space_id": sid, "message": "Either 'audio' file or 'query' text must be provided."},
                    )
                    return

                yield _sse("status", {"stage": "asr", "message": "Transcribing audio...", "space_id": sid})

                asr = asr_bytes(audio_bytes, mime=audio_mime, language=language)
                q = (asr.text or "").strip()

            if not q:
                yield _sse("error", {"ok": False, "space_id": sid, "message": "Empty query after ASR."})
                return

            yield _sse(
                "asr",
                {"text": q, "provider": (asr.provider if asr else "text"), "model": (asr.model if asr else None)},
            )

            # 2) Retrieval
            yield _sse("status", {"stage": "retrieval", "message": "Retrieving evidence...", "space_id": sid})

            prep = prepare_orchestrated_for_stream(q, top_k=top_k, space_id=sid, user_id=sctx.user_id, has_audio=bool(asr))

            q_for_generation = str(prep.get("query_used") or q)
            chunks = prep.get("chunks") or []
            images = prep.get("images") or []
            images_for_generation = prep.get("images_for_generation") or images
            generator_mode = str(prep.get("generator_mode") or "llm")
            relation_context_text = str(prep.get("relation_context_text") or "")

            meta_extra = {
                "strategy": prep.get("strategy") or prep.get("retrieval_plan"),
                "verifier": prep.get("verifier") or {"pre": prep.get("verifier_pre"), "post": None},
                "retry_count": prep.get("retry_count"),
                "evidence_stats": prep.get("evidence_stats"),
                "trace": prep.get("trace"),
                "query_retrieval": prep.get("query_retrieval"),
                "query_used": q_for_generation if q_for_generation != q else None,
                "relation_context_text": relation_context_text or None,
            }

            _normalize_chunk_list(sid, chunks)
            _normalize_image_list(sid, images)
            _ensure_items_have_url(images)

            yield _sse(
                "meta",
                {
                    "space_id": sid,
                    "query": q,
                    "chunks": [_chunk_meta_for_export(c) for c in chunks],
                    "images": [_image_meta_for_export(i) for i in images],
                    **{k: v for k, v in (meta_extra or {}).items() if v is not None},
                },
            )

            # 3) Generation (streaming)
            system_prompt = build_generation_system_prompt(
                q,
                relation_context_text=relation_context_text,
            )

            answer_parts: List[str] = []

            # English:
            # - Default (use_vlm=None): auto (use VLM if generator_mode suggests and images exist)
            # - use_vlm=True: force try VLM
            # - use_vlm=False: force disable VLM
            if use_vlm is False:
                use_vlm_now = False
            elif use_vlm is True:
                use_vlm_now = True
            else:
                gm = str(generator_mode).lower()
                use_vlm_now = gm in ("vlm", "dual", "auto")

            # English: Resolve VLM provider lazily; if unavailable, fall back to LLM streaming.
            vlm = None
            if use_vlm_now and images_for_generation:
                try:
                    vlm = get_vlm_provider()
                except Exception as e:
                    vlm = None
                    use_vlm_now = False
                    yield _sse(
                        "status",
                        {
                            "stage": "generation",
                            "message": f"VLM unavailable ({str(e)}); falling back to LLM streaming...",
                            "space_id": sid,
                        },
                    )
            else:
                use_vlm_now = False

            if use_vlm_now and (vlm is None):
                use_vlm_now = False

            if use_vlm_now:
                yield _sse("status", {"stage": "generation", "message": "Generating answer (VLM streaming)...", "space_id": sid})
                for ev in vlm.chat_mm_stream_detailed(
                    system=system_prompt,
                    user=q_for_generation,
                    context_chunks=chunks,
                    images=images_for_generation,
                    include_reasoning=include_reasoning,
                ):
                    if ev.get("type") == "reasoning" and include_reasoning:
                        piece = str(ev.get("content") or "")
                        if piece:
                            yield _sse("reasoning", {"text": piece})
                    elif ev.get("type") == "delta":
                        piece = str(ev.get("content") or "")
                        if piece:
                            answer_parts.append(piece)
                            yield _sse("delta", {"text": piece})
                    elif ev.get("type") == "usage":
                        yield _sse("usage", ev["usage"])
            else:
                llm = get_chat_provider()
                yield _sse("status", {"stage": "generation", "message": "Generating answer (LLM streaming)...", "space_id": sid})
                for ev in llm.chat_stream_detailed(
                    system=system_prompt,
                    user=q_for_generation,
                    context_chunks=chunks,
                    include_reasoning=include_reasoning,
                ):
                    if ev.get("type") == "reasoning" and include_reasoning:
                        piece = str(ev.get("content") or "")
                        if piece:
                            yield _sse("reasoning", {"text": piece})
                    elif ev.get("type") == "delta":
                        piece = str(ev.get("content") or "")
                        if piece:
                            answer_parts.append(piece)
                            yield _sse("delta", {"text": piece})
                    elif ev.get("type") == "usage":
                        yield _sse("usage", ev["usage"])

            full_answer = "".join(answer_parts).strip()

            # English: Enforce citation tokens for stable UI/PDF export; optionally emit a final replacement.
            if full_answer:
                corrected = enforce_citations_if_needed(query=q, draft_answer=full_answer, chunks=chunks, images=images)
                if corrected.strip() != full_answer:
                    full_answer = corrected
                    yield _sse("final", {"space_id": sid, "answer": corrected, "replace": True})

            # 4) Optional TTS (after generation completes)
            if with_tts and full_answer:
                yield _sse("status", {"stage": "tts", "message": "Synthesizing audio...", "space_id": sid})
                segs = []
                try:
                    # English: Keep streamText unchanged for UI/PDF, but use a speech-friendly copy for TTS.
                    tts_answer_text = build_tts_friendly_text(
                        full_answer,
                        chunks=chunks,
                        images=images,
                        query=q,
                        language=tts_language_type,
                    )
                    for seg in tts_iter_segments(
                        db,
                        request,
                        space_id=sid,
                        text=tts_answer_text,
                        voice=tts_voice,
                        language_type=tts_language_type,
                        fmt=tts_format,
                        store_mode=tts_store_mode,
                    ):
                        segs.append(seg)
                        # Send each segment immediately so frontend can play progressively.
                        yield _sse("tts_segment", {"space_id": sid, **seg})

                    mode = (tts_store_mode or settings.speech_tts_store_mode or "external").lower().strip()
                    tts_payload = {
                        "provider": segs[0].get("provider") if segs else "",
                        "model": segs[0].get("model") if segs else "",
                        "format": segs[0].get("format") if segs else (tts_format or "wav"),
                        "mime": segs[0].get("mime") if segs else "audio/wav",
                        "mode": mode,
                        "segments": segs,
                        "done": True,
                    }
                    if len(segs) == 1 and segs[0].get("audio_url"):
                        tts_payload["audio_url"] = segs[0].get("audio_url")
                    if len(segs) == 1 and segs[0].get("asset_id"):
                        tts_payload["asset_id"] = segs[0].get("asset_id")

                    yield _sse("tts", tts_payload)
                except Exception as e:
                    yield _sse("status", {"stage": "tts_error", "message": str(e), "space_id": sid})

            yield _sse("done", {"ok": True, "space_id": sid})
        except (GeneratorExit, BrokenPipeError, ConnectionResetError):
            return
        except Exception as e:
            yield _sse("error", {"ok": False, "space_id": sid, "message": str(e)})

    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return StreamingResponse(event_gen(), media_type="text/event-stream", headers=headers)
