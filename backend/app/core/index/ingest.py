import os
import io
import json
import hashlib
from typing import Any, Dict, Optional
from fastapi import UploadFile
from pypdf import PdfReader
from bs4 import BeautifulSoup
from contextlib import suppress
import docx  # python-docx

from app.core.config import settings
from app.core.storage.db import get_session
from app.core.storage.models import DocumentRow, ChunkRow, VectorRow, AssetRow
from app.core.utils.text import normalize_text, split_to_chunks, sha256_text
from app.core.utils.space import normalize_space_id, canon_id, split_canon_id
from app.core.providers.embeddings import get_embedding_provider
from app.core.index.faiss.content_index import get_content_index

from app.core.index.locks import CONTENT_INDEX_LOCK
from app.core.index.rebuild import rebuild_content_index
from app.core.vectorstores.qdrant_store import ensure_collection as qdrant_ensure_collection
from app.core.vectorstores.qdrant_store import upsert as qdrant_upsert
from app.core.vectorstores.qdrant_store import delete_points as qdrant_delete_points
from app.core.vectorstores.store_ids import stable_store_id
from app.core.upload_limits import assert_upload_size


def _extract_text_from_docx_bytes(raw: bytes) -> str:
    # python-docx can read from a file-like object (BytesIO).
    from docx import Document as DocxDocument

    bio = io.BytesIO(raw)
    doc = DocxDocument(bio)

    parts = []

    # 1) paragraphs
    for p in doc.paragraphs:
        t = (p.text or "").strip()
        if t:
            parts.append(t)

    # 2) tables (optional but very useful)
    for table in doc.tables:
        for row in table.rows:
            row_text = []
            for cell in row.cells:
                ct = (cell.text or "").strip()
                if ct:
                    row_text.append(ct)
            if row_text:
                parts.append(" | ".join(row_text))

    return "\n".join(parts)


def _extract_text_from_upload(upload: UploadFile, *, language: Optional[str] = None) -> tuple[str, dict]:
    filename = upload.filename or "uploaded"
    ext = os.path.splitext(filename.lower())[1]

    raw = upload.file.read()
    assert_upload_size(raw, label="File")

    # ---- 1) Image OCR ----
    image_exts = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
    if ext in image_exts:
        from app.core.providers.ocr import get_ocr_provider

        # English: determine mime as best-effort
        mime = (upload.content_type or "").strip().lower()
        if not mime:
            mime = {
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".webp": "image/webp",
                ".bmp": "image/bmp",
                ".tif": "image/tiff",
                ".tiff": "image/tiff",
            }.get(ext, "image/jpeg")

        ocr = get_ocr_provider()
        result = ocr.ocr_image_bytes(raw, mime=mime)

        text = (result.text or "").strip()
        if not text:
            raise ValueError("OCR returned empty text")

        md = {
            "filename": filename,
            "ext": ext,
            "mime": mime,
            "source_type": "upload_image_ocr",
            "ocr_provider": result.provider,
            "ocr_model": result.model,
        }
        return text, md

    # ---- 1.5) Audio ASR (NEW) ----
    audio_exts = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".webm", ".mp4"}
    if ext in audio_exts:
        from app.core.speech.service import asr_bytes

        mime = (upload.content_type or "").strip().lower()

        # English: Fix common cases where browsers send video/* for mp4/webm audio.
        if mime.startswith("video/") and ext in (".mp4", ".webm"):
            mime = "audio/mp4" if ext == ".mp4" else "audio/webm"

        if not mime:
            mime = {
                ".wav": "audio/wav",
                ".mp3": "audio/mpeg",
                ".m4a": "audio/mp4",
                ".mp4": "audio/mp4",
                ".aac": "audio/aac",
                ".flac": "audio/flac",
                ".ogg": "audio/ogg",
                ".opus": "audio/opus",
                ".webm": "audio/webm",
            }.get(ext, "application/octet-stream")

        try:
            r = asr_bytes(raw, mime=mime, language=language)
        except Exception as e:
            raise ValueError(f"ASR failed: {e}")

        text = (r.text or "").strip()
        if not text:
            raise ValueError("ASR returned empty text")

        md = {
            "filename": filename,
            "ext": ext,
            "mime": mime,
            "source_type": "upload_audio_asr",
            "asr_provider": r.provider,
            "asr_model": r.model,
            "asr_language": language,
        }
        return text, md

    # ---- 2) Existing: pdf/html/docx/txt ----
    if ext == ".pdf":
        pdf = PdfReader(io.BytesIO(raw))
        pages = []
        for p in pdf.pages:
            with suppress(Exception):
                pages.append(p.extract_text() or "")
        text = "\n".join(pages)
        return text, {"filename": filename, "ext": ext, "source_type": "pdf"}

    if ext in (".html", ".htm"):
        soup = BeautifulSoup(raw, "html.parser")
        return soup.get_text(" "), {"filename": filename, "ext": ext, "source_type": "html"}

    if ext == ".docx":
        doc = docx.Document(io.BytesIO(raw))
        text = "\n".join([p.text for p in doc.paragraphs if p.text])
        return text, {"filename": filename, "ext": ext, "source_type": "docx"}

    # Fallback: treat as plain text
    with suppress(Exception):
        return raw.decode("utf-8", errors="ignore"), {"filename": filename, "ext": ext, "source_type": "text"}

    raise ValueError(f"Unsupported file type: {ext}")


def _stable_ingest_audio_asset_id(document_id_canon: str) -> str:
    """Return one stable audio AssetRow raw id for one ASR document.

    English:
    - Older code used sha(audio bytes) in the asset id, so overwriting the same
      Audio ID with different bytes created multiple source-audio assets linked
      to the same ASR document.
    - This id is derived only from the canonical document id, so the same Audio ID
      updates the same audio asset row.
    """
    doc_scope = hashlib.sha256(str(document_id_canon).encode("utf-8")).hexdigest()[:20]
    return f"ingest_audio_{doc_scope}"


def _is_auto_ingest_audio_asset(asset: AssetRow) -> bool:
    mime = str(getattr(asset, "mime", None) or "").strip().lower()
    if not mime.startswith("audio/"):
        return False

    try:
        meta = json.loads(getattr(asset, "metadata_json", None) or "{}")
    except Exception:
        meta = {}

    source_type = str(meta.get("source_type") or "").strip().lower()
    upload_source_type = str(meta.get("upload_source_type") or "").strip().lower()
    kind = str(meta.get("kind") or "").strip().lower()

    return (
        source_type == "upload_audio_ingest"
        or upload_source_type == "upload_audio_asr"
        or kind == "ingest"
    )


def cleanup_auto_audio_assets_for_document(
    *,
    space_id: str,
    document_id_canon: str,
    keep_asset_id_raw: Optional[str] = None,
) -> Dict[str, Any]:
    """Delete stale auto-created source-audio assets linked to one ASR document.

    中文说明：这里不会删除普通图片或用户手动关联的资料，只删除由 audio ingest 自动生成的
    原始音频 asset。这样在同一个 Audio ID 被覆写时，不会留下多个旧音频 asset 指向同一个
    ASR 文档。
    """
    sid = normalize_space_id(space_id)
    keep_canon = canon_id(sid, keep_asset_id_raw) if (keep_asset_id_raw or "").strip() else ""

    stale_raw_ids: list[str] = []
    with get_session() as db:
        rows = (
            db.query(AssetRow)
            .filter(AssetRow.space_id == sid, AssetRow.document_id == document_id_canon)
            .all()
        )
        for row in rows:
            if keep_canon and row.id == keep_canon:
                continue
            if not _is_auto_ingest_audio_asset(row):
                continue
            try:
                _sid2, raw = split_canon_id(row.id)
            except Exception:
                raw = row.id
            if raw:
                stale_raw_ids.append(raw)

    deleted: list[Dict[str, Any]] = []
    for raw_id in stale_raw_ids:
        try:
            from app.core.index.delete_ops import delete_asset

            deleted.append(delete_asset(asset_id=raw_id, space_id=sid, detach_document_on_source_audio_delete=False))
        except Exception as e:
            deleted.append({"ok": False, "asset_id": raw_id, "error": str(e)})

    return {
        "audio_replaced_assets_deleted": sum(1 for item in deleted if item.get("ok")),
        "audio_replaced_asset_ids": stale_raw_ids,
        "audio_replaced_asset_delete_results": deleted,
    }


def _maybe_persist_ingest_audio_asset(
    *,
    upload: UploadFile,
    auto_md: Dict[str, Any],
    text: str,
    space_id: str,
    document_id_canon: str,
) -> Dict[str, Any]:
    """Best-effort: persist the original uploaded audio as an AssetRow linked to the ingested document."""
    src_type = str((auto_md or {}).get("source_type") or "").strip().lower()
    if src_type != "upload_audio_asr":
        return {}

    try:
        with suppress(Exception):
            upload.file.seek(0)
        raw = upload.file.read()
    except Exception as e:
        return {"audio_asset_saved": False, "audio_asset_error": f"Read upload bytes failed: {e}"}

    if not raw:
        return {"audio_asset_saved": False, "audio_asset_error": "Original audio bytes missing after ASR extraction."}

    mime = str((auto_md or {}).get("mime") or (upload.content_type or "application/octet-stream")).strip() or "application/octet-stream"
    ext = str((auto_md or {}).get("ext") or os.path.splitext((upload.filename or "").lower())[1] or ".bin")

    meta_extra = {
        "source_type": "upload_audio_ingest",
        "upload_source_type": src_type,
        "filename": (upload.filename or "uploaded"),
        "asr_provider": (auto_md or {}).get("asr_provider"),
        "asr_model": (auto_md or {}).get("asr_model"),
        "asr_language": (auto_md or {}).get("asr_language"),
        "linked_document_id": document_id_canon,
        "transcript_chars": len(text or ""),
    }

    # English: Keep caption short to avoid duplicating the full transcript in assets table.
    preview = (text or "").strip().replace("\r\n", "\n").replace("\r", "\n")
    if len(preview) > 240:
        preview = preview[:240].rstrip() + "…"

    try:
        from app.core.speech.audio_assets import persist_audio_asset

        with get_session() as db:
            asset_id_override = _stable_ingest_audio_asset_id(document_id_canon)

            asset_id_raw, asset_row = persist_audio_asset(
                db,
                space_id=space_id,
                audio_bytes=raw,
                mime=mime,
                ext=ext,
                kind="ingest",
                document_id=document_id_canon,
                caption=preview,
                metadata_extra=meta_extra,
                asset_id_raw_override=asset_id_override,
            )

        cleanup = cleanup_auto_audio_assets_for_document(
            space_id=space_id,
            document_id_canon=document_id_canon,
            keep_asset_id_raw=asset_id_raw,
        )

        return {
            "audio_asset_saved": True,
            "audio_asset_id": asset_id_raw,
            "audio_asset_document_id": document_id_canon,
            "audio_asset_kind": "ingest",
            "audio_asset_mime": getattr(asset_row, "mime", mime),
            "audio_asset_path": getattr(asset_row, "path", None),
            "audio_asset_storage_backend": getattr(asset_row, "storage_backend", None),
            **cleanup,
        }
    except Exception as e:
        return {"audio_asset_saved": False, "audio_asset_error": f"Persist audio asset failed: {e}"}


def ingest_file(
    *,
    document_id: str,
    upload: UploadFile,
    metadata: Dict[str, Any] | None = None,
    space_id: str | None = None,
    language: Optional[str] = None,
):
    with CONTENT_INDEX_LOCK:
        sid = normalize_space_id(space_id)
        doc_id = canon_id(sid, document_id)

        text, auto_md = _extract_text_from_upload(upload, language=language)
        md = dict(metadata or {})
        md.update(auto_md)

        # English: Keep legacy source_type="upload" for UI/filters,
        # but preserve detailed type in upload_source_type.
        if isinstance(auto_md, dict) and auto_md.get("source_type"):
            md["upload_source_type"] = auto_md.get("source_type")

        md["source_type"] = "upload"

        resp = ingest_text(document_id=doc_id, text=text, metadata=md, space_id=sid)

        # English: Audio uploads also persist the original source audio as one stable AssetRow
        # linked to the ASR document. Re-uploading with the same Audio ID updates this asset
        # instead of creating another source-audio row.
        if isinstance(resp, dict):
            is_audio_asr = str((auto_md or {}).get("source_type") or "").strip().lower() == "upload_audio_asr"
            if is_audio_asr:
                extra = _maybe_persist_ingest_audio_asset(
                    upload=upload,
                    auto_md=auto_md if isinstance(auto_md, dict) else {},
                    text=text,
                    space_id=sid,
                    document_id_canon=doc_id,
                )
                if extra:
                    resp.update(extra)

        return resp


def ingest_text(
    *,
    document_id: str,
    text: str,
    metadata: Dict[str, Any] | None = None,
    space_id: str | None = None,
):
    """
    English:
    - New doc: add FAISS vectors + write VectorRow mapping; if VECTOR_STORE=qdrant, upsert points to Qdrant with payload {space_id,...}.
    - Update doc: delete old chunks (cascade vectors), insert new chunks, then rebuild to purge stale vectors.
    """
    with CONTENT_INDEX_LOCK:
        sid = normalize_space_id(space_id)
        doc_id = canon_id(sid, document_id)

        store = str(getattr(settings, "vector_store", "faiss") or "faiss").lower()
        qdrant_coll = str(getattr(settings, "qdrant_content_collection", "rag_content") or "rag_content")

        metadata = metadata or {}
        norm = normalize_text(text)
        doc_hash = sha256_text(norm)
        chunks = split_to_chunks(norm, chunk_size=1000, chunk_overlap=150)

        embedder = get_embedding_provider()

        # 0) Detect create vs update
        with get_session() as db:
            existing = db.get(DocumentRow, doc_id)
            is_update = existing is not None

            if existing is None:
                doc_row = DocumentRow(
                    id=doc_id,
                    space_id=sid,
                    content_hash=doc_hash,
                    source_type=metadata.get("source_type", "manual_text"),
                    metadata_json=json.dumps(metadata, ensure_ascii=False),
                )
                db.add(doc_row)
                db.commit()
            else:
                existing.content_hash = doc_hash
                existing.source_type = metadata.get("source_type", "manual_text")
                existing.metadata_json = json.dumps(metadata, ensure_ascii=False)

                # English: ensure space_id is consistent even if the row was created before migrations.
                existing.space_id = sid

                # English: For Qdrant, delete old points first (avoid stale hits after DB deletion).
                if store == "qdrant":
                    old_chunk_ids = [ch.id for ch in list(existing.chunks)]
                    old_point_ids = [stable_store_id("chunk", sid, cid) for cid in old_chunk_ids]
                    if old_point_ids:
                        try:
                            qdrant_delete_points(qdrant_coll, old_point_ids)
                        except Exception:
                            # English: Qdrant might be temporarily unavailable; DB update still proceeds.
                            pass

                # Delete old chunks (ChunkRow -> VectorRow will cascade delete)
                for ch in list(existing.chunks):
                    db.delete(ch)
                db.commit()

            # Insert new chunks (VectorRow will be rebuilt on updates)
            for i, chunk_text in enumerate(chunks):
                chunk_id = f"{doc_id}::c{i:04d}"
                chunk_row = ChunkRow(
                    id=chunk_id,
                    space_id=sid,
                    document_id=doc_id,
                    chunk_index=i,
                    text=chunk_text,
                    chunk_hash=sha256_text(chunk_text),
                    metadata_json=json.dumps(metadata, ensure_ascii=False),
                )
                db.add(chunk_row)
            db.commit()

            # 1) Embed current chunks (both stores)
            vectors = embedder.embed_documents(chunks) if chunks else []

            if store == "qdrant":
                # Qdrant: deterministic point IDs -> incremental upsert for both create and update
                qdrant_ensure_collection(qdrant_coll, dim=embedder.dim)

                ids: list[str] = []
                payloads: list[dict[str, object]] = []
                for i in range(len(chunks)):
                    chunk_id = f"{doc_id}::c{i:04d}"
                    pid = stable_store_id("chunk", sid, chunk_id)
                    ids.append(pid)
                    payloads.append({"space_id": sid, "document_id": doc_id, "chunk_id": chunk_id})

                if ids:
                    qdrant_upsert(qdrant_coll, ids, vectors, payloads)

                # Refresh mapping for this document (idempotent)
                db.query(VectorRow).filter(VectorRow.space_id == sid, VectorRow.chunk_id.like(f"{doc_id}::c%"))\
                    .delete(synchronize_session=False)
                for i, pid in enumerate(ids):
                    chunk_id = f"{doc_id}::c{i:04d}"
                    db.add(VectorRow(space_id=sid, chunk_id=chunk_id, store_id=pid))
                db.commit()

            else:
                # FAISS: keep legacy behavior (incremental add for create; full rebuild for updates)
                if not is_update:
                    index = get_content_index(embedder.dim)
                    faiss_ids = index.add(vectors)
                    for i, fid in enumerate(faiss_ids):
                        chunk_id = f"{doc_id}::c{i:04d}"
                        db.add(VectorRow(space_id=sid, chunk_id=chunk_id, store_id=str(int(fid))))
                    db.commit()

        # Update document: FAISS needs a full rebuild to purge stale vectors / holes.
        rebuilt = False
        if is_update and store != "qdrant":
            rebuild_content_index(batch_size=64)
            rebuilt = True

        return {
            "document_id": document_id,
            "document_id_canon": doc_id,
            "space_id": sid,
            "chunks_created": len(chunks),
            "status": "updated" if is_update else "created",
            "rebuild": bool(rebuilt),
        "vector_index": f"qdrant:{qdrant_coll}" if store == "qdrant" else "content.index.faiss",
        }
