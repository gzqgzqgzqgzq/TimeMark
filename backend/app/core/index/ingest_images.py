# app/core/index/ingest_images.py
import os
from typing import Optional

from fastapi import UploadFile

from app.core.config import settings
from app.core.providers.embeddings import get_embedding_provider
from app.core.storage.db import get_session
from app.core.storage.models import AssetRow, AssetVectorRow
from app.core.utils.space import normalize_space_id, canon_id
from app.core.index.faiss.image_index import get_image_index
from app.core.storage.assets_fs import sanitize_image_bytes, save_sanitized_image_bytes
from app.core.storage.oss_client import put_object_bytes, make_oss_uri
from app.core.providers.mm_embeddings import embed_mm_image_bytes
from app.core.index.locks import IMAGE_INDEX_LOCK
from app.core.index.rebuild import rebuild_image_index
from app.core.vectorstores.qdrant_store import ensure_collection as qdrant_ensure_collection
from app.core.vectorstores.qdrant_store import upsert as qdrant_upsert
from app.core.vectorstores.qdrant_store import delete_points as qdrant_delete_points
from app.core.vectorstores.store_ids import stable_store_id
from app.core.index.delete_ops import cleanup_asset_storage_if_unreferenced
from app.core.upload_limits import assert_upload_size


def ingest_image(
    *,
    asset_id: str,
    upload: UploadFile,
    document_id: Optional[str] | None = None,
    caption: str = "",
    captured_at: str = "",
    auto_exif: bool = False,
    space_id: str | None = None,
):
    """
    English:
    Ingest an image asset, build image embedding, optionally build caption embedding (Qdrant-only),
    and store EXIF-derived info:
      - EXIF time -> AssetRow.captured_at (user-provided captured_at overrides)
      - EXIF GPS/camera -> appended into caption (configurable) + stored into metadata_json["exif"]
    """
    import json
    from datetime import datetime
    from app.core.utils.exif import extract_exif_info

    def _parse_captured_at_str(s: str):
        s = (s or "").strip()
        if not s:
            return None
        for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(s, fmt)
            except Exception:
                pass
        try:
            return datetime.fromisoformat(s)
        except Exception:
            return None

    with IMAGE_INDEX_LOCK:
        sid = normalize_space_id(space_id)
        aid = canon_id(sid, asset_id)
        did = canon_id(sid, document_id) if document_id else None

        raw = upload.file.read()
        assert_upload_size(raw, label="Image")

        exif = extract_exif_info(raw)
        user_dt = _parse_captured_at_str(captured_at)

        default_fill_time = bool(getattr(settings, "exif_auto_fill_captured_at", False))
        default_append_gps = bool(getattr(settings, "exif_append_gps_to_caption", False))
        default_append_camera = bool(getattr(settings, "exif_append_camera_to_caption", False))

        use_exif_time = bool(auto_exif) or default_fill_time
        use_exif_gps = bool(auto_exif) or default_append_gps
        use_exif_camera = bool(auto_exif) or default_append_camera

        final_captured_at = user_dt
        if final_captured_at is None and use_exif_time and exif.captured_at is not None:
            final_captured_at = exif.captured_at

        final_caption = (caption or "").strip()
        if use_exif_gps and exif.gps_latlon is not None:
            lat, lon = exif.gps_latlon
            gps_line = f"[EXIF GPS] {lat:.6f},{lon:.6f}"
            if gps_line not in final_caption:
                final_caption = (final_caption + "\n" + gps_line).strip() if final_caption else gps_line

        if use_exif_camera and exif.camera_model:
            cam_line = f"[EXIF CAMERA] {exif.camera_model}"
            if cam_line not in final_caption:
                final_caption = (final_caption + "\n" + cam_line).strip() if final_caption else cam_line

        meta = {}
        meta_exif = {}
        if exif.captured_at is not None:
            meta_exif["captured_at"] = exif.captured_at.isoformat()
        if exif.gps_latlon is not None:
            meta_exif["gps_latlon"] = [exif.gps_latlon[0], exif.gps_latlon[1]]
        if exif.camera_model:
            meta_exif["camera_model"] = exif.camera_model
        if meta_exif:
            meta["exif"] = meta_exif
        metadata_json_str = json.dumps(meta, ensure_ascii=False)

        old_path: Optional[str] = None
        old_sha: Optional[str] = None
        is_update = False

        with get_session() as s:
            existing = s.get(AssetRow, aid)
            if existing is not None:
                is_update = True
                old_path = existing.path
                old_sha = existing.sha256

        clean_bytes, mime, sha = sanitize_image_bytes(raw_bytes=raw)

        use_oss = bool(settings.oss_enable_upload and settings.oss_bucket)
        keep_local_cache = (not use_oss) or bool(getattr(settings, "oss_keep_local_cache", True))

        local_rel_path: Optional[str] = None
        if keep_local_cache:
            assets_abs_dir = os.path.abspath(settings.assets_dir)
            local_rel_path = save_sanitized_image_bytes(
                clean_bytes=clean_bytes,
                assets_dir=assets_abs_dir,
                sha256=sha,
            )

        storage_backend = "local"
        oss_bucket = None
        oss_key = None
        oss_etag = None
        oss_version_id = None
        stored_path = local_rel_path

        if use_oss:
            key = f"{settings.oss_key_prefix}{sha}.jpg"
            put_res = put_object_bytes(key=key, data=clean_bytes, content_type=mime)
            storage_backend = "oss"
            oss_bucket = settings.oss_bucket
            oss_key = key
            oss_etag = put_res.etag
            oss_version_id = put_res.version_id
            stored_path = make_oss_uri(oss_bucket, key)

        if not stored_path:
            raise RuntimeError("Image storage path was not created")

        vec = embed_mm_image_bytes(clean_bytes, mime=mime)

        store = str(getattr(settings, "vector_store", "faiss") or "faiss").lower()
        coll = str(getattr(settings, "qdrant_image_collection", "rag_images") or "rag_images")

        if store == "qdrant":
            qdrant_ensure_collection(coll, dim=len(vec))
            store_id = stable_store_id("asset", sid, aid)
            payload = {"space_id": sid, "asset_id": aid, "document_id": (did or "")}
            qdrant_upsert(coll, [store_id], [vec], [payload])
        else:
            image_index = get_image_index()
            faiss_id = image_index.add([vec])[0]
            store_id = str(int(faiss_id))

        caption_vec_enabled = bool(getattr(settings, "image_caption_vec_enable", False))
        caption_coll = str(getattr(settings, "qdrant_caption_collection", "rag_captions") or "rag_captions")

        if store == "qdrant" and caption_vec_enabled:
            try:
                from app.core.utils.caption_search import build_caption_search_text

                embedder = get_embedding_provider()
                qdrant_ensure_collection(caption_coll, dim=embedder.dim)

                cap = build_caption_search_text(final_caption, final_captured_at)
                cap_pid = stable_store_id("caption", sid, aid)

                if cap.strip():
                    cap_vec = embedder.embed_query(cap)
                    qdrant_upsert(
                        caption_coll,
                        [cap_pid],
                        [cap_vec],
                        [{"space_id": sid, "asset_id": aid}],
                    )
                else:
                    qdrant_delete_points(caption_coll, [cap_pid])
            except Exception:
                pass

        with get_session() as s:
            existing = s.get(AssetRow, aid)
            if existing is None:
                a = AssetRow(
                    id=aid,
                    space_id=sid,
                    document_id=did,
                    path=stored_path,
                    mime=mime,
                    sha256=sha,
                    caption=final_caption,
                    captured_at=final_captured_at,
                    people_enc="",
                    metadata_json=metadata_json_str,
                    storage_backend=storage_backend,
                    oss_bucket=oss_bucket,
                    oss_key=oss_key,
                    oss_etag=oss_etag,
                    oss_version_id=oss_version_id,
                )
                s.add(a)
            else:
                existing.document_id = did
                existing.path = stored_path
                existing.mime = mime
                existing.sha256 = sha
                existing.caption = final_caption
                existing.captured_at = final_captured_at
                existing.metadata_json = metadata_json_str
                existing.storage_backend = storage_backend
                existing.oss_bucket = oss_bucket
                existing.oss_key = oss_key
                existing.oss_etag = oss_etag
                existing.oss_version_id = oss_version_id
            s.flush()

            s.query(AssetVectorRow).filter(
                AssetVectorRow.asset_id == aid,
                AssetVectorRow.space_id == sid,
            ).delete(synchronize_session=False)
            av = AssetVectorRow(space_id=sid, asset_id=aid, store_id=store_id)
            s.add(av)
            s.commit()

        if is_update:
            cleanup_asset_storage_if_unreferenced(path=old_path, sha256=old_sha)

        if is_update and store != "qdrant":
            rebuild_image_index()

        return {
            "asset_id": asset_id,
            "asset_id_canon": aid,
            "space_id": sid,
            "document_id": document_id,
            "document_id_canon": did,
            "path": stored_path,
            "mime": mime,
            "sha256": sha,
            "status": "updated" if is_update else "created",
            "rebuild": bool(is_update and store != "qdrant"),
        }
