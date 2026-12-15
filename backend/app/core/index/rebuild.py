# app/core/index/rebuild.py
from __future__ import annotations

import os
from typing import Dict, List, Tuple, Optional

import numpy as np
import faiss
from sqlalchemy import select, delete

from app.core.config import settings
from app.core.index.locks import CONTENT_INDEX_LOCK, IMAGE_INDEX_LOCK
from app.core.providers.embeddings import get_embedding_provider
from app.core.storage.db import get_session
from app.core.storage.models import ChunkRow, VectorRow, AssetRow, AssetVectorRow
from app.core.storage.oss_client import get_object_bytes, parse_oss_uri, sign_get_url

from app.core.vectorstores.store_ids import stable_store_id

# Qdrant wrapper (must exist)
from app.core.vectorstores.qdrant_store import (
    recreate_collection,
    upsert,
)

def _vector_store() -> str:
    v = getattr(settings, "vector_store", "faiss")
    try:
        return str(v or "faiss").lower()
    except Exception:
        return "faiss"


def _qdrant_content_collection() -> str:
    return getattr(settings, "qdrant_content_collection", "content_vectors")


def _qdrant_image_collection() -> str:
    return getattr(settings, "qdrant_image_collection", "image_vectors")


def _qdrant_caption_collection() -> str:
    return getattr(settings, "qdrant_caption_collection", "caption_vectors")


def _content_index_path() -> str:
    return os.path.join(settings.storage_dir, "content.index.faiss")


def rebuild_content_index(*, batch_size: int = 64) -> Dict[str, object]:
    """
    English:
    Rebuild vector store for content embeddings from authoritative DB (chunks table).

    - FAISS mode: rebuild FAISS index file + regenerate VectorRow mappings.
    - Qdrant mode: rebuild Qdrant collection + regenerate VectorRow mappings.

    Multi-space fix:
    - Keep space_id when regenerating VectorRow mappings.
    """
    store = _vector_store()

    index_path = _content_index_path()
    tmp_path = index_path + ".tmp"

    embedder = get_embedding_provider()
    dim = embedder.dim

    with CONTENT_INDEX_LOCK:
        # 1) Load all current chunks from DB (authoritative source)
        with get_session() as db:
            rows: List[ChunkRow] = (
                db.query(ChunkRow)
                .order_by(
                    ChunkRow.space_id.asc(),
                    ChunkRow.document_id.asc(),
                    ChunkRow.chunk_index.asc(),
                )
                .all()
            )

        chunk_keys: List[Tuple[str, str]] = [(r.space_id, r.id) for r in rows]
        texts = [r.text for r in rows]

        if store == "qdrant":
            collection = _qdrant_content_collection()

            # Safety: if there are 0 chunks, still recreate to empty
            recreate_collection(collection, dim=dim)

            id_map: List[Tuple[str, str, str]] = []  # (space_id, chunk_id, store_id)

            for start in range(0, len(texts), batch_size):
                batch_texts = texts[start : start + batch_size]
                vectors = embedder.embed_documents(batch_texts)  # provider normalized

                ids: List[str] = []
                payloads = []
                for i in range(len(batch_texts)):
                    sid, cid = chunk_keys[start + i]
                    pid = stable_store_id("chunk", sid, cid)
                    ids.append(pid)
                    payloads.append({"space_id": sid, "chunk_id": cid})
                    id_map.append((sid, cid, pid))

                upsert(collection, ids=ids, vectors=vectors, payloads=payloads)

            with get_session() as db:
                db.query(VectorRow).delete(synchronize_session=False)
                objs = [VectorRow(space_id=sid, chunk_id=cid, store_id=pid) for (sid, cid, pid) in id_map]
                db.bulk_save_objects(objs)
                db.commit()

            return {
                "ok": True,
                "store": "qdrant",
                "collection": collection,
                "dim": dim,
                "vectors": len(texts),
                "note": "Rebuilt Qdrant collection from DB chunks; stale vectors purged; space_id preserved.",
            }

        # ---------- FAISS mode ----------
        new_index = faiss.IndexFlatIP(dim)

        id_map: List[Tuple[str, str, str]] = []  # (space_id, chunk_id, store_id)
        cur = 0

        for start in range(0, len(texts), batch_size):
            batch_texts = texts[start : start + batch_size]
            vectors = embedder.embed_documents(batch_texts)  # provider normalized

            x = np.asarray(vectors, dtype=np.float32)
            new_index.add(x)

            for i in range(len(batch_texts)):
                sid, cid = chunk_keys[start + i]
                id_map.append((sid, cid, str(cur + i)))
            cur += len(batch_texts)

        os.makedirs(os.path.dirname(index_path), exist_ok=True)
        from app.core.vectorstores.faiss_store import write_faiss_index

        write_faiss_index(new_index, tmp_path)

        with get_session() as db:
            db.query(VectorRow).delete(synchronize_session=False)
            objs = [VectorRow(space_id=sid, chunk_id=cid, store_id=sid_store) for (sid, cid, sid_store) in id_map]
            db.bulk_save_objects(objs)
            db.commit()

        os.replace(tmp_path, index_path)

        from app.core.index.faiss.content_index import reset_content_index_cache
        reset_content_index_cache()

    return {
        "ok": True,
        "store": "faiss",
        "index_path": index_path,
        "dim": dim,
        "vectors": len(texts),
        "note": "Rebuilt FAISS from DB chunks; stale vectors purged; space_id preserved.",
    }


def _load_asset_image_bytes(a: AssetRow) -> Optional[bytes]:
    """
    English:
    Load image bytes for an AssetRow.
    Priority:
      1) If a.path is a local rel path -> read it
      2) Local cache by sha256: assets/<sha>.jpg
      3) OSS fetch by oss://. OR (oss_bucket, oss_key)
    """
    if a.path and not a.path.startswith("oss://"):
        abs_path = os.path.join(settings.storage_dir, a.path)
        if os.path.exists(abs_path):
            with open(abs_path, "rb") as f:
                return f.read()

    if a.sha256:
        cache_rel = f"assets/{a.sha256}.jpg"
        cache_abs = os.path.join(settings.storage_dir, cache_rel)
        if os.path.exists(cache_abs):
            with open(cache_abs, "rb") as f:
                return f.read()

    try:
        if a.path and a.path.startswith("oss://"):
            bkt, key = parse_oss_uri(a.path)
            return get_object_bytes(key=key, bucket_name=bkt, version_id=a.oss_version_id)

        if a.oss_key:
            return get_object_bytes(
                key=a.oss_key,
                bucket_name=a.oss_bucket,
                version_id=a.oss_version_id,
            )
    except Exception:
        return None

    return None


def rebuild_image_index(*, batch_size: int = 8) -> Dict[str, object]:
    """
    English:
    Rebuild the image vector index from image assets only.

    Changes vs previous:
    - DB-level filtering: only consider assets that look like images (mime starts with "image/" OR file extension).
    - Byte-level validation: verify bytes are a real image using PIL before calling the MM embedding API.
    - Keep existing semantics: wipe + rebuild (but avoid wiping if prepared>0 and embedded==0).
    - Keep batching + per-item fallback.
    """
    from app.core.index.faiss.image_index import get_image_index, reset_image_index_cache
    from app.core.index.locks import IMAGE_INDEX_LOCK
    from app.core.providers.mm_embeddings import (
        get_mm_embedding_provider,
        prepare_dashscope_image_input,
        l2_normalize,
    )
    from app.core.vectorstores.qdrant_store import recreate_collection as qdrant_recreate_collection
    from app.core.vectorstores.qdrant_store import upsert as qdrant_upsert
    from app.core.vectorstores.store_ids import stable_store_id

    from sqlalchemy import or_

    p = get_mm_embedding_provider()
    if p is None:
        return {"ok": False, "reason": "MM embedding provider is OFF (MM_EMBED_PROVIDER=off)"}

    store = str(getattr(settings, "vector_store", "faiss") or "faiss").lower()
    coll = _qdrant_image_collection()

    # 1) Fetch only image-like assets from DB (avoid audio/TTS, PDFs, etc.)
    image_exts = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff")
    ext_conds = [AssetRow.path.ilike(f"%{ext}") for ext in image_exts]
    stmt = select(AssetRow).where(or_(AssetRow.mime.like("image/%"), *ext_conds))

    with get_session() as sess:
        try:
            total_db_assets = int(sess.query(AssetRow).count())
        except Exception:
            total_db_assets = -1
        rows = list(sess.execute(stmt).scalars())

    if not rows:
        return {
            "ok": True,
            "store": store,
            "qdrant_collection": coll if store == "qdrant" else None,
            "db_assets_total": total_db_assets,
            "total_assets": 0,
            "prepared_assets": 0,
            "embedded_assets": 0,
            "missing_files": 0,
            "failed": 0,
            "failed_prepare": [],
            "failed_embed": [],
            "skipped_non_images": 0,
            "skipped_non_image_ids": [],
        }

    def _signed_url_for_asset(a: AssetRow) -> Optional[str]:
        """Best-effort: return a signed URL if the asset is OSS-backed.

        English:
        - DashScope requires URLs to be publicly accessible; OSS signed URLs work well for this.
        - If signing fails (missing OSS config), return None and fall back to Data URI.
        """
        try:
            if a.path and a.path.startswith("oss://"):
                bucket, key = parse_oss_uri(a.path)
                return sign_get_url(key=key, bucket=bucket, version_id=a.oss_version_id)
            if a.oss_key:
                return sign_get_url(key=a.oss_key, bucket=a.oss_bucket, version_id=a.oss_version_id)
        except Exception:
            return None
        return None

    def _is_valid_image_bytes(data: bytes) -> bool:
        """Return True if bytes can be opened as an image."""
        try:
            from PIL import Image
            from io import BytesIO

            Image.open(BytesIO(data)).verify()
            return True
        except Exception:
            return False

    missing_files: List[str] = []
    skipped_non_images: List[str] = []
    failed_prepare: List[Dict[str, str]] = []
    prepared: List[Dict[str, object]] = []

    url_used = 0
    shrunk = 0

    for a in rows:
        data = _load_asset_image_bytes(a)
        if not data:
            missing_files.append(a.id)
            continue

        # Defensive: if mime/ext is wrong, do not send non-image bytes to MM embedding.
        if not _is_valid_image_bytes(data):
            skipped_non_images.append(a.id)
            continue

        url = _signed_url_for_asset(a)

        try:
            image_value, meta = prepare_dashscope_image_input(data=data, mime=a.mime, url=url)
        except Exception as e:
            failed_prepare.append({"asset_id": a.id, "error": str(e)[:300]})
            continue

        if bool(meta.get("url_used")):
            url_used += 1
        if bool(meta.get("shrunk")):
            shrunk += 1

        prepared.append(
            {
                "space_id": a.space_id,
                "asset_id": a.id,
                "document_id": (a.document_id or ""),
                "image_value": image_value,
                "meta": meta,
            }
        )

    failed_embed: List[Dict[str, str]] = []
    embedded: List[Dict[str, object]] = []

    # Batch embedding for efficiency. If a batch fails, fall back to per-item embedding so
    # one bad image doesn't kill the entire rebuild.
    bs = max(1, int(batch_size))
    for i in range(0, len(prepared), bs):
        chunk = prepared[i : i + bs]
        image_values = [c["image_value"] for c in chunk]  # type: ignore[index]

        try:
            vecs = p.embed_images(image_values)  # type: ignore[arg-type]
            vecs = [l2_normalize(v) for v in vecs]
            for c, v in zip(chunk, vecs):
                c2 = dict(c)
                c2["vec"] = v
                embedded.append(c2)
        except Exception:
            # Per-item fallback
            for c in chunk:
                try:
                    v = l2_normalize(p.embed_image(c["image_value"]))  # type: ignore[index]
                    c2 = dict(c)
                    c2["vec"] = v
                    embedded.append(c2)
                except Exception as e:
                    failed_embed.append({"asset_id": str(c.get("asset_id")), "error": str(e)[:300]})

    # Safety valve: if we have prepared assets but produced zero vectors, DO NOT wipe the existing index.
    if prepared and not embedded:
        return {
            "ok": False,
            "reason": "All image embeddings failed; index NOT modified",
            "store": store,
            "qdrant_collection": coll if store == "qdrant" else None,
            "db_assets_total": total_db_assets,
            "total_assets": len(rows),
            "prepared_assets": len(prepared),
            "embedded_assets": 0,
            "missing_files": len(missing_files),
            "failed_prepare": failed_prepare[:50],
            "failed_embed": failed_embed[:50],
            "skipped_non_images": len(skipped_non_images),
            "skipped_non_image_ids": skipped_non_images[:50],
            "url_used": url_used,
            "shrunk": shrunk,
            "batch_size": int(batch_size),
        }

    # ------------------------------------------------------------
    # 1) Wipe DB mapping table
    # ------------------------------------------------------------
    with get_session() as sess:
        sess.execute(delete(AssetVectorRow))
        sess.commit()

    # ------------------------------------------------------------
    # 2) Wipe + rebuild the active vector store
    # ------------------------------------------------------------
    if store == "qdrant":
        # Recreate the collection, then upsert all vectors.
        dim = len(embedded[0]["vec"]) if embedded else int(getattr(settings, "mm_embed_dimensions", 1024))
        qdrant_recreate_collection(coll, dim=dim)

        ids: List[str] = []
        vecs: List[List[float]] = []
        payloads: List[Dict[str, object]] = []

        for c in embedded:
            sid = str(c["space_id"])
            aid = str(c["asset_id"])
            did = str(c.get("document_id") or "")
            store_id = stable_store_id("asset", sid, aid)

            ids.append(store_id)
            vecs.append(c["vec"])  # type: ignore[arg-type]
            payloads.append({"space_id": sid, "asset_id": aid, "document_id": did})

        # Upsert in chunks to avoid oversized requests.
        chunk_n = 256
        for j in range(0, len(ids), chunk_n):
            qdrant_upsert(coll, ids[j : j + chunk_n], vecs[j : j + chunk_n], payloads[j : j + chunk_n])

        # DB mapping rows
        with get_session() as sess:
            sess.bulk_save_objects(
                [
                    AssetVectorRow(
                        space_id=str(c["space_id"]),
                        asset_id=str(c["asset_id"]),
                        store_id=stable_store_id("asset", str(c["space_id"]), str(c["asset_id"])),
                    )
                    for c in embedded
                ]
            )
            sess.commit()

    else:
        # FAISS mode: overwrite on-disk index, then rebuild mapping rows with new numeric store_ids.
        with IMAGE_INDEX_LOCK:
            reset_image_index_cache()
            try:
                if os.path.exists(settings.image_faiss_index_path):
                    os.remove(settings.image_faiss_index_path)
            except Exception:
                pass

            image_index = get_image_index()
            vectors = [c["vec"] for c in embedded]  # type: ignore[list-item]
            faiss_ids = image_index.add(vectors)

        with get_session() as sess:
            sess.bulk_save_objects(
                [
                    AssetVectorRow(space_id=str(c["space_id"]), asset_id=str(c["asset_id"]), store_id=str(int(fid)))
                    for c, fid in zip(embedded, faiss_ids)
                ]
            )
            sess.commit()

    return {
        "ok": True,
        "store": store,
        "qdrant_collection": coll if store == "qdrant" else None,
        "db_assets_total": total_db_assets,
        "total_assets": len(rows),
        "prepared_assets": len(prepared),
        "embedded_assets": len(embedded),
        "missing_files": len(missing_files),
        "missing_file_ids": missing_files[:50],
        "failed": (len(failed_prepare) + len(failed_embed)),
        "failed_prepare": failed_prepare[:50],
        "failed_embed": failed_embed[:50],
        "skipped_non_images": len(skipped_non_images),
        "skipped_non_image_ids": skipped_non_images[:50],
        "url_used": url_used,
        "shrunk": shrunk,
        "batch_size": int(batch_size),
    }

def rebuild_caption_index(*, batch_size: int = 64) -> Dict[str, object]:
    """English:
    Rebuild caption-vector store from authoritative DB (assets.caption + assets.captured_at).

    Design:
    - Qdrant-only (FAISS mode returns early)
    - Uses the SAME text embedding provider as content embeddings
    - Points are keyed by stable_store_id("caption", space_id, asset_id)
    - Payload includes {space_id, asset_id} so retrieval can map back without SQL joins

    Safety:
    - If captions exist but produced 0 vectors, we still recreate the collection to empty.
    """
    store = _vector_store()
    enabled = bool(getattr(settings, "image_caption_vec_enable", False))

    if not enabled:
        return {"ok": True, "store": store, "enabled": False, "note": "Caption vectors disabled (IMAGE_CAPTION_VEC_ENABLE=0)."}
    if store != "qdrant":
        return {"ok": False, "store": store, "enabled": True, "note": "Caption vectors require VECTOR_STORE=qdrant."}

    from app.core.utils.caption_search import build_caption_search_text

    embedder = get_embedding_provider()
    dim = embedder.dim
    collection = _qdrant_caption_collection()

    with IMAGE_INDEX_LOCK:
        with get_session() as db:
            # English: Keep consistent with rebuild_image_index() filtering.
            # Some legacy rows may miss mime; fall back to file extension.
            from sqlalchemy import or_

            image_exts = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff")
            ext_conds = [AssetRow.path.ilike(f"%{ext}") for ext in image_exts]

            rows: List[AssetRow] = (
                db.query(AssetRow)
                .filter(or_(AssetRow.mime.like("image/%"), *ext_conds))
                .order_by(AssetRow.space_id.asc(), AssetRow.id.asc())
                .all()
            )

        # English: Build search-only text (caption + captured_at). Only embed non-empty text.
        cap_records: List[Tuple[str, str, str]] = []  # (space_id, asset_id, text_for_embedding)
        for a in rows:
            text = build_caption_search_text((a.caption or ""), getattr(a, "captured_at", None))
            if text.strip():
                cap_records.append((a.space_id, a.id, text))

        recreate_collection(collection, dim=dim)

        ids: List[str] = []
        vectors: List[List[float]] = []
        payloads: List[Dict[str, object]] = []

        for start in range(0, len(cap_records), batch_size):
            batch = cap_records[start : start + batch_size]
            texts = [t for (_, _, t) in batch]
            vecs = embedder.embed_documents(texts)

            for (sid, aid, _), v in zip(batch, vecs):
                pid = stable_store_id("caption", sid, aid)
                ids.append(pid)
                vectors.append(list(v))
                payloads.append({"space_id": sid, "asset_id": aid})

        up_batch = 256
        for start in range(0, len(ids), up_batch):
            upsert(
                collection,
                ids=ids[start : start + up_batch],
                vectors=vectors[start : start + up_batch],
                payloads=payloads[start : start + up_batch],
            )

    return {
        "ok": True,
        "store": "qdrant",
        "enabled": True,
        "collection": collection,
        "dim": dim,
        "caption_vectors": len(ids),
        "assets_total": len(rows),
        "note": "Rebuilt caption vectors from assets.caption + assets.captured_at; stale vectors purged.",
    }
