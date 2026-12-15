# app/core/index/delete_ops.py
from __future__ import annotations

import os
import glob
import json
from datetime import datetime
from contextlib import nullcontext
from typing import Dict, Any

from app.core.config import settings
from app.core.index.locks import CONTENT_INDEX_LOCK, IMAGE_INDEX_LOCK
from app.core.index.rebuild import rebuild_content_index, rebuild_image_index
from app.core.vectorstores.qdrant_store import delete_points as qdrant_delete_points
from app.core.vectorstores.store_ids import stable_store_id
from app.core.storage.db import get_session
from app.core.storage.models import (
    DocumentRow,
    ChunkRow,
    VectorRow,
    AssetRow,
    AssetFaceRow,
    AssetVectorRow,
    AssetPersonRow,
)
from app.core.storage.oss_client import parse_oss_uri, delete_object
from app.core.storage import imm_client

try:
    from app.core.utils.space import normalize_space_id, DEFAULT_SPACE_ID, canon_id, split_canon_id
except Exception:
    DEFAULT_SPACE_ID = "space_default"
    SEP = "::"

    def normalize_space_id(v):
        vv = (v or "").strip()
        return vv or DEFAULT_SPACE_ID

    def canon_id(space_id, raw_id: str) -> str:
        sid = normalize_space_id(space_id)
        rid = str(raw_id).strip()
        if not rid:
            raise ValueError("raw_id must be a non-empty string")
        if sid == DEFAULT_SPACE_ID:
            return rid
        if rid.startswith(f"{sid}{SEP}"):
            return rid
        if SEP in rid:
            return rid
        return f"{sid}{SEP}{rid}"

    def split_canon_id(canonical_id: str):
        cid = str(canonical_id).strip()
        if not cid:
            raise ValueError("canonical_id must be a non-empty string")
        if SEP not in cid:
            return DEFAULT_SPACE_ID, cid
        sid, rid = cid.split(SEP, 1)
        sid = sid.strip() or DEFAULT_SPACE_ID
        rid = rid.strip()
        if not rid:
            raise ValueError("canonical_id has empty raw_id part")
        return sid, rid


def _abs_asset_path(rel_path: str) -> str:
    # rel_path is like "assets/<sha>.jpg" stored under storage_dir
    return os.path.join(settings.storage_dir, rel_path)


def _maybe_delete_file_if_unreferenced(*, rel_path: str) -> bool:
    """
    English:
    Delete the physical file only if no AssetRow still references this rel_path (GLOBAL across spaces).
    This prevents deleting a deduplicated file used by other spaces/users.
    """
    if not rel_path:
        return False

    # OSS path: oss://bucket/key
    if rel_path.startswith("oss://"):
        with get_session() as db:
            cnt = db.query(AssetRow).filter(AssetRow.path == rel_path).count()
        if cnt == 0:
            bucket, key = parse_oss_uri(rel_path)
            delete_object(key=key, bucket_name=bucket)
            return True
        return False

    abs_path = _abs_asset_path(rel_path)
    with get_session() as db:
        cnt = db.query(AssetRow).filter(AssetRow.path == rel_path).count()
    if cnt == 0 and os.path.exists(abs_path):
        os.remove(abs_path)
        return True
    return False


def _maybe_delete_local_asset_cache_if_unreferenced(*, sha256: str) -> bool:
    """
    English:
    Delete local normalized JPEG cache file: rag_storage/assets/<sha256>.jpg
    ONLY if no AssetRow remains referencing this sha256 (GLOBAL).
    """
    if not sha256:
        return False

    with get_session() as db:
        cnt = db.query(AssetRow).filter(AssetRow.sha256 == sha256).count()
    if cnt > 0:
        return False

    rel_path = f"assets/{sha256}.jpg"
    abs_path = os.path.join(settings.storage_dir, rel_path)
    if os.path.exists(abs_path):
        try:
            os.remove(abs_path)
            return True
        except OSError:
            return False
    return False


def _maybe_delete_local_audio_cache_if_unreferenced(*, sha256: str) -> Dict[str, Any]:
    """English:
    Delete local audio cache files under STORAGE_DIR/assets/audio/** that match this sha256,
    ONLY if no AssetRow remains referencing this sha256 (GLOBAL).

    Why:
    - TTS audio is always written to local disk first for playback.
    - When oss upload is enabled, AssetRow.path becomes oss://..., so deleting the asset
      would otherwise leave the local cached wav/mp3 behind.

    Returns:
      {"deleted": bool, "deleted_count": int, "deleted_paths_sample": [..]}
    """
    sha = (sha256 or "").strip().lower()
    if not sha:
        return {"deleted": False, "deleted_count": 0, "deleted_paths_sample": []}

    with get_session() as db:
        cnt = db.query(AssetRow).filter(AssetRow.sha256 == sha).count()
    if cnt > 0:
        return {"deleted": False, "deleted_count": 0, "deleted_paths_sample": []}

    base_dir = os.path.join(os.path.abspath(settings.storage_dir), "assets", "audio")
    pattern = os.path.join(base_dir, "**", f"{sha}.*")
    matches = glob.glob(pattern, recursive=True)

    deleted_paths: list[str] = []
    for p in matches:
        try:
            if os.path.isfile(p):
                os.remove(p)
                deleted_paths.append(p.replace("\\", "/"))
        except OSError:
            # Best-effort cleanup.
            continue

    return {
        "deleted": bool(deleted_paths),
        "deleted_count": len(deleted_paths),
        "deleted_paths_sample": deleted_paths[:10],
    }


def cleanup_asset_storage_if_unreferenced(*, path: str | None, sha256: str | None) -> Dict[str, bool]:
    """
    Best-effort cleanup for an asset's physical storage after its DB row
    has already been removed or replaced.

    - path may be a local relative path or an oss:// URI
    - sha256 is used to clean the local normalized cache: assets/<sha>.jpg
    """
    deleted_file = False
    deleted_local_cache = False

    if path:
        try:
            deleted_file = _maybe_delete_file_if_unreferenced(rel_path=path)
        except Exception:
            deleted_file = False

    if sha256:
        deleted_local_cache = _maybe_delete_local_asset_cache_if_unreferenced(sha256=sha256)

    return {
        "deleted_file": deleted_file,
        "deleted_local_cache": deleted_local_cache,
    }


def _is_image_asset_mime_or_path(*, mime: str | None, path: str | None) -> bool:
    mime_s = str(mime or '').lower().strip()
    path_s = str(path or '').lower().strip()
    image_exts = ('.jpg', '.jpeg', '.png', '.webp', '.bmp', '.gif', '.tif', '.tiff')
    return mime_s.startswith('image/') or any(path_s.endswith(ext) for ext in image_exts)




def _asset_is_system_audio_source(asset: AssetRow) -> bool:
    """Return True for source-audio assets created internally by audio ingest/ASR."""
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


def _load_json_object(raw: str | None) -> dict[str, Any]:
    try:
        value = json.loads(raw or "{}")
        return value if isinstance(value, dict) else {}
    except Exception:
        return {}


def delete_document(*, document_id: str, delete_assets: bool = False, space_id: str | None = None) -> Dict[str, Any]:
    """
    English:
    Scheme-4 delete for text (space-aware):
    - Delete chunks/vectors in this space
    - Optionally delete associated assets in this space (asset rows + asset vectors + face links + asset_people)
    - Physical deletion is GLOBAL unreferenced check (safe for shared OSS/local cache)
    - Rebuild indices
    """
    sid = normalize_space_id(space_id or DEFAULT_SPACE_ID)
    doc_id_canon = canon_id(sid, document_id)
    _sid2, doc_id_raw = split_canon_id(doc_id_canon)
    store = str(getattr(settings, "vector_store", "faiss") or "faiss").lower()
    qdrant_image_collection = str(getattr(settings, "qdrant_image_collection", "rag_images") or "rag_images")
    qdrant_caption_collection = str(getattr(settings, "qdrant_caption_collection", "rag_captions") or "rag_captions")
    caption_vec_enabled = bool(getattr(settings, "image_caption_vec_enable", False))
    image_lock_ctx = IMAGE_INDEX_LOCK if delete_assets else nullcontext()

    with image_lock_ctx, CONTENT_INDEX_LOCK:
        deleted_chunks = 0
        deleted_vectors = 0
        deleted_assets = 0
        deleted_asset_vectors = 0
        deleted_faces = 0
        deleted_asset_people = 0
        unlinked_assets = 0
        forced_audio_asset_delete = False
        forced_audio_asset_ids: list[str] = []

        old_paths: list[str] = []
        asset_shas: list[str] = []

        qdrant_content_collection = str(getattr(settings, "qdrant_content_collection", "rag_content") or "rag_content")

        # English: Capture vector-store IDs before deleting DB rows.
        content_store_ids: list[str] = []
        image_store_ids: list[str] = []
        caption_store_ids: list[str] = []

        with get_session() as db:
            doc = (
                db.query(DocumentRow)
                .filter(DocumentRow.space_id == sid, DocumentRow.id == doc_id_canon)
                .one_or_none()
            )
            if not doc:
                return {"ok": True, "space_id": sid, "document_id": doc_id_raw, "document_id_canon": doc_id_canon, "status": "not_found"}

            # 1) delete chunks + vectors (this space only)
            chunks = (
                db.query(ChunkRow)
                .filter(ChunkRow.space_id == sid, ChunkRow.document_id == doc_id_canon)
                .all()
            )
            deleted_chunks = len(chunks)

            chunk_ids = [c.id for c in chunks]
            if chunk_ids:
                content_store_ids = [
                    v.store_id
                    for v in db.query(VectorRow)
                    .filter(VectorRow.space_id == sid, VectorRow.chunk_id.in_(chunk_ids))
                    .all()
                ]

            for c in chunks:
                deleted_vectors += (
                    db.query(VectorRow)
                    .filter(VectorRow.space_id == sid, VectorRow.chunk_id == c.id)
                    .delete(synchronize_session=False)
                )
                db.delete(c)

            # 2) assets
            # English:
            # - User-facing links are deprecated, but legacy assets may still have document_id.
            # - For normal documents, delete_assets=False still unlinks those legacy assets.
            # - For ASR documents, the internally created source-audio asset must be deleted
            #   with the document even when delete_assets=False.
            linked_assets = (
                db.query(AssetRow)
                .filter(AssetRow.space_id == sid, AssetRow.document_id == doc_id_canon)
                .all()
            )
            source_audio_assets = [a for a in linked_assets if _asset_is_system_audio_source(a)]
            forced_audio_asset_delete = bool(source_audio_assets) and not delete_assets
            forced_audio_asset_ids = [a.id for a in source_audio_assets]

            assets_to_delete = linked_assets if delete_assets else source_audio_assets
            asset_ids = [a.id for a in assets_to_delete]

            for a in assets_to_delete:
                if a.path:
                    old_paths.append(a.path)
                if a.sha256:
                    asset_shas.append(a.sha256)

            if asset_ids:
                image_store_ids = [
                    v.store_id
                    for v in db.query(AssetVectorRow)
                    .filter(AssetVectorRow.space_id == sid, AssetVectorRow.asset_id.in_(asset_ids))
                    .all()
                ]
                if caption_vec_enabled:
                    caption_store_ids = [stable_store_id("caption", sid, aid) for aid in asset_ids]
                deleted_asset_vectors = (
                    db.query(AssetVectorRow)
                    .filter(AssetVectorRow.space_id == sid, AssetVectorRow.asset_id.in_(asset_ids))
                    .delete(synchronize_session=False)
                )
                deleted_faces = (
                    db.query(AssetFaceRow)
                    .filter(AssetFaceRow.space_id == sid, AssetFaceRow.asset_id.in_(asset_ids))
                    .delete(synchronize_session=False)
                )
                deleted_asset_people = (
                    db.query(AssetPersonRow)
                    .filter(AssetPersonRow.space_id == sid, AssetPersonRow.asset_id.in_(asset_ids))
                    .delete(synchronize_session=False)
                )
                deleted_assets = (
                    db.query(AssetRow)
                    .filter(AssetRow.space_id == sid, AssetRow.id.in_(asset_ids))
                    .delete(synchronize_session=False)
                )

            if not delete_assets:
                unlink_ids = [a.id for a in linked_assets if a.id not in set(asset_ids)]
                if unlink_ids:
                    unlinked_assets = (
                        db.query(AssetRow)
                        .filter(AssetRow.space_id == sid, AssetRow.id.in_(unlink_ids))
                        .update({AssetRow.document_id: None}, synchronize_session=False)
                    )

            # 3) delete doc row itself
            db.delete(doc)
            db.commit()

        # 4) physical deletion (after commit) - GLOBAL safety checks
        deleted_files = 0
        deleted_local_cache = 0
        deleted_local_audio = 0

        for p in set(old_paths):
            if _maybe_delete_file_if_unreferenced(rel_path=p):
                deleted_files += 1

        for sha in set(asset_shas):
            if _maybe_delete_local_asset_cache_if_unreferenced(sha256=sha):
                deleted_local_cache += 1
            # English: Also remove local audio cache written by TTS/ASR when unreferenced.
            try:
                info = _maybe_delete_local_audio_cache_if_unreferenced(sha256=sha)
                if info.get("deleted"):
                    deleted_local_audio += int(info.get("deleted_count") or 0)
            except Exception:
                pass

        # 5) update vector store / indices
        if store == "qdrant":
            if content_store_ids:
                qdrant_delete_points(qdrant_content_collection, content_store_ids)
            if delete_assets and image_store_ids:
                qdrant_delete_points(qdrant_image_collection, image_store_ids)
            if delete_assets and caption_vec_enabled and caption_store_ids:
                qdrant_delete_points(qdrant_caption_collection, caption_store_ids)
        else:
            # FAISS (or any local index without true deletes): rebuild
            if delete_assets:
                rebuild_image_index()
            rebuild_content_index()

        return {
            "ok": True,
            "space_id": sid,
            "document_id": doc_id_raw,
            "document_id_canon": doc_id_canon,
            "deleted_chunks": deleted_chunks,
            "deleted_vectors": deleted_vectors,
            "deleted_assets": deleted_assets,
            "deleted_asset_vectors": deleted_asset_vectors,
            "deleted_faces": deleted_faces,
            "deleted_asset_people": deleted_asset_people,
            "unlinked_assets": unlinked_assets,
            "forced_audio_asset_delete": forced_audio_asset_delete,
            "forced_audio_asset_ids": forced_audio_asset_ids,
            "deleted_files": deleted_files,
            "deleted_local_cache": deleted_local_cache,
            "deleted_local_audio_files": deleted_local_audio,
            "note": (
                "Space-aware delete; physical deletion is global unreferenced check; "
                + ("Qdrant points deleted incrementally." if store == "qdrant" else "indices rebuilt.")
            ),
        }


def delete_asset(*, asset_id: str, space_id: str | None = None, detach_document_on_source_audio_delete: bool = True) -> Dict[str, Any]:
    """English:
    Space-aware delete for a single asset:
    - Always deletes DB rows in this space (assets + asset_vectors + faces + asset_people)
    - Physical deletion uses GLOBAL unreferenced checks (safe for dedup)
    - Only triggers image-index maintenance when the deleted asset is an image

    Why:
    - TTS audio is stored in assets too, but should NOT force rebuild_image_index().
    """
    sid = normalize_space_id(space_id or DEFAULT_SPACE_ID)
    asset_id_canon = canon_id(sid, asset_id)
    _sid2, asset_id_raw = split_canon_id(asset_id_canon)

    store = str(getattr(settings, "vector_store", "faiss") or "faiss").lower()
    qdrant_image_collection = str(getattr(settings, "qdrant_image_collection", "rag_images") or "rag_images")
    qdrant_caption_collection = str(getattr(settings, "qdrant_caption_collection", "rag_captions") or "rag_captions")
    caption_vec_enabled = bool(getattr(settings, "image_caption_vec_enable", False))

    # English: Peek mime/path first so we don't block image index lock for non-images.
    with get_session() as db:
        asset0 = (
            db.query(AssetRow.mime, AssetRow.path)
            .filter(AssetRow.space_id == sid, AssetRow.id == asset_id_canon)
            .one_or_none()
        )
        if not asset0:
            return {
                "ok": True,
                "space_id": sid,
                "asset_id": asset_id_raw,
                "asset_id_canon": asset_id_canon,
                "status": "not_found",
            }
        asset_mime0 = str(asset0[0] or "").lower().strip()
        asset_path0 = str(asset0[1] or "").lower().strip()

    is_image = _is_image_asset_mime_or_path(mime=asset_mime0, path=asset_path0)
    lock_ctx = IMAGE_INDEX_LOCK if is_image else nullcontext()

    old_path = ""
    asset_sha = ""
    asset_mime = asset_mime0
    image_store_ids: list[str] = []
    linked_document_id = ""
    detached_document_id = ""
    converted_source_audio_document = False

    with lock_ctx:
        with get_session() as db:
            asset = (
                db.query(AssetRow)
                .filter(AssetRow.space_id == sid, AssetRow.id == asset_id_canon)
                .one_or_none()
            )
            if not asset:
                return {
                    "ok": True,
                    "space_id": sid,
                    "asset_id": asset_id_raw,
                    "asset_id_canon": asset_id_canon,
                    "status": "not_found",
                }

            old_path = asset.path or ""
            asset_sha = asset.sha256 or ""
            asset_mime = (asset.mime or "").lower().strip()
            linked_document_id = asset.document_id or ""
            is_system_source_audio = _asset_is_system_audio_source(asset)

            # English: If the user deletes the source audio directly, keep the transcript document
            # but convert it into a normal editable document. This does not run during stale-audio
            # cleanup or document deletion.
            if is_system_source_audio and linked_document_id and detach_document_on_source_audio_delete:
                doc = (
                    db.query(DocumentRow)
                    .filter(DocumentRow.space_id == sid, DocumentRow.id == linked_document_id)
                    .one_or_none()
                )
                if doc is not None:
                    meta = _load_json_object(doc.metadata_json)
                    meta["detached_from_audio"] = True
                    meta["previous_source_type"] = doc.source_type or meta.get("source_type")
                    meta["previous_upload_source_type"] = meta.get("upload_source_type")
                    meta["source_audio_deleted_at"] = datetime.utcnow().isoformat(timespec="seconds") + "Z"
                    meta["source_type"] = "manual_text"
                    doc.source_type = "manual_text"
                    doc.metadata_json = json.dumps(meta, ensure_ascii=False)
                    detached_document_id = linked_document_id
                    converted_source_audio_document = True

            # English: Collect image-vector store ids if they exist (even for non-images, to avoid stale points).
            image_store_ids = [
                r.store_id
                for r in db.query(AssetVectorRow)
                .filter(AssetVectorRow.space_id == sid, AssetVectorRow.asset_id == asset_id_canon)
                .all()
            ]

            db.query(AssetVectorRow).filter(
                AssetVectorRow.space_id == sid, AssetVectorRow.asset_id == asset_id_canon
            ).delete()
            db.query(AssetFaceRow).filter(
                AssetFaceRow.space_id == sid, AssetFaceRow.asset_id == asset_id_canon
            ).delete()
            db.query(AssetPersonRow).filter(
                AssetPersonRow.space_id == sid, AssetPersonRow.asset_id == asset_id_canon
            ).delete()

            db.delete(asset)
            db.commit()

    cleanup = cleanup_asset_storage_if_unreferenced(path=old_path, sha256=asset_sha)
    deleted_cloud = cleanup["deleted_file"]
    deleted_local_cache = cleanup["deleted_local_cache"]

    # English: Audio is always persisted locally under assets/audio/** regardless of OSS upload.
    is_audio = asset_mime.startswith("audio/")
    audio_cleanup = _maybe_delete_local_audio_cache_if_unreferenced(sha256=asset_sha) if (is_audio and asset_sha) else {
        "deleted": False,
        "deleted_count": 0,
        "deleted_paths_sample": [],
    }

    # English: Clean up Qdrant points if they exist.
    if store == "qdrant" and image_store_ids:
        try:
            qdrant_delete_points(qdrant_image_collection, image_store_ids)
        except Exception:
            # English: Best-effort; fallback to rebuild only when it was an image.
            if is_image:
                rebuild_image_index()

    # English: Only images should trigger index maintenance.
    if is_image:
        if store == "qdrant" and caption_vec_enabled:
            try:
                cap_id = stable_store_id("caption", sid, asset_id_canon)
                qdrant_delete_points(qdrant_caption_collection, [cap_id])
            except Exception:
                pass

        if store != "qdrant":
            rebuild_image_index()

    imm_meta = {
        "attempted": False,
        "deleted": False,
        "skipped_reason": None,
        "error": None,
    }

    if (
        is_image
        and deleted_cloud
        and old_path.startswith("oss://")
        and settings.imm_project_name
        and settings.imm_dataset_name
    ):
        try:
            imm_meta["attempted"] = True
            imm_client.delete_file_meta(
                project_name=settings.imm_project_name,
                dataset_name=settings.imm_dataset_name,
                uri=old_path,
            )
            imm_meta["deleted"] = True
        except Exception as e:
            imm_meta["error"] = str(e)
    else:
        if not is_image:
            imm_meta["skipped_reason"] = "not_image"
        elif not old_path.startswith("oss://"):
            imm_meta["skipped_reason"] = "not_oss_uri"
        elif not deleted_cloud:
            imm_meta["skipped_reason"] = "still_referenced_globally"
        else:
            imm_meta["skipped_reason"] = "imm_not_configured"

    return {
        "ok": True,
        "space_id": sid,
        "asset_id": asset_id_raw,
        "asset_id_canon": asset_id_canon,
        "mime": asset_mime,
        "deleted_file": deleted_cloud,
        "deleted_cloud": deleted_cloud,
        "deleted_local_cache": deleted_local_cache,
        "deleted_local_audio_cache": bool(audio_cleanup.get("deleted")),
        "deleted_local_audio_count": int(audio_cleanup.get("deleted_count") or 0),
        "deleted_local_audio_sample": audio_cleanup.get("deleted_paths_sample") or [],
        "touched_image_index": bool(is_image),
        "linked_document_id": linked_document_id or None,
        "detached_document_id": detached_document_id or None,
        "converted_source_audio_document": converted_source_audio_document,
        "imm_meta": imm_meta,
        "note": "Space-aware delete; image index maintenance only for image assets.",
    }
