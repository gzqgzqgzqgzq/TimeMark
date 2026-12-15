"""Utilities for persisting speech audio as AssetRow.

English:
- Persist TTS (or other speech) audio bytes into the same AssetRow table used by images.
- Optional OSS upload uses the existing OSS client helpers (put_object_bytes + oss:// URI mapping).

Notes:
- AssetRow schema in this codebase does NOT include width/height/kind fields.
  We store extra info (like 'kind') inside metadata_json.
"""

from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Dict, Optional, Tuple

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.storage.models import AssetRow
from app.core.storage.oss_client import put_object_bytes, make_oss_uri, parse_oss_uri, delete_object
from app.core.utils.space import canon_id, normalize_space_id


def _ensure_parent(path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)


def _rel_audio_path(*, kind: str, sha256: str, ext: str) -> str:
    """Return a relative path under STORAGE_DIR for audio assets."""
    e = (ext or "bin").lstrip(".").lower()
    k = (kind or "audio").strip().lower()
    return os.path.join("assets", "audio", k, f"{sha256}.{e}").replace("\\", "/")




def _cleanup_replaced_audio_storage_if_unreferenced(db: Session, *, old_path: str | None, old_sha: str | None) -> Dict[str, Any]:
    """Best-effort cleanup after updating an existing audio AssetRow.

    English:
    The audio AssetRow is stable for an ingest id. When it is overwritten with
    different bytes, the row points at a new sha/path. This removes the old physical
    object only when no AssetRow still references it.
    """
    result: Dict[str, Any] = {
        "old_audio_file_deleted": False,
        "old_audio_cache_deleted_count": 0,
    }

    path = str(old_path or "").strip()
    sha = str(old_sha or "").strip().lower()

    if path:
        try:
            ref_count = db.query(AssetRow).filter(AssetRow.path == path).count()
            if ref_count == 0:
                if path.startswith("oss://"):
                    bucket, key = parse_oss_uri(path)
                    delete_object(key=key, bucket_name=bucket)
                    result["old_audio_file_deleted"] = True
                else:
                    abs_path = os.path.join(os.path.abspath(settings.storage_dir), path).replace("\\", "/")
                    if os.path.isfile(abs_path):
                        os.remove(abs_path)
                        result["old_audio_file_deleted"] = True
        except Exception as e:
            result["old_audio_file_cleanup_error"] = str(e)

    if sha:
        try:
            ref_count = db.query(AssetRow).filter(AssetRow.sha256 == sha).count()
            if ref_count == 0:
                import glob

                base_dir = os.path.join(os.path.abspath(settings.storage_dir), "assets", "audio")
                pattern = os.path.join(base_dir, "**", f"{sha}.*")
                deleted = 0
                for candidate in glob.glob(pattern, recursive=True):
                    try:
                        if os.path.isfile(candidate):
                            os.remove(candidate)
                            deleted += 1
                    except OSError:
                        continue
                result["old_audio_cache_deleted_count"] = deleted
        except Exception as e:
            result["old_audio_cache_cleanup_error"] = str(e)

    return result

def persist_audio_asset(
    db: Session,
    *,
    space_id: str,
    audio_bytes: bytes,
    mime: str,
    ext: str,
    kind: str = "tts",
    document_id: Optional[str] = None,
    caption: str = "",
    metadata_extra: Optional[Dict[str, Any]] = None,
    asset_id_raw_override: Optional[str] = None,
) -> Tuple[str, AssetRow]:
    """Persist audio bytes as an AssetRow.

    Returns:
      (asset_id_raw, asset_row)

    English:
    - asset_id_raw is a deterministic ID derived from the sha256 of bytes.
    - The DB primary key (asset_row.id) is canonicalized using canon_id(space_id, asset_id_raw).
    - `document_id` can be passed to auto-link the audio asset to a document (e.g. ASR ingest text).
    """

    sid = normalize_space_id(space_id)
    did = canon_id(sid, document_id) if (document_id or "").strip() else None

    if not audio_bytes:
        raise ValueError("audio_bytes is empty")

    sha = hashlib.sha256(audio_bytes).hexdigest()
    asset_id_raw = str(asset_id_raw_override or "").strip() or f"{kind}_{sha[:24]}"
    asset_id_canon = canon_id(sid, asset_id_raw)

    # 1) Save to local disk (always)
    rel_path = _rel_audio_path(kind=kind, sha256=sha, ext=ext)
    abs_path = os.path.join(os.path.abspath(settings.storage_dir), rel_path).replace("\\", "/")
    _ensure_parent(abs_path)
    with open(abs_path, "wb") as f:
        f.write(audio_bytes)

    # 2) Optional: upload to OSS (recommended for weak servers)
    storage_backend = "local"
    oss_bucket = None
    oss_key = None
    oss_etag = None
    oss_version_id = None
    stored_path = rel_path

    if settings.oss_enable_upload and settings.oss_bucket:
        # English: follow existing image logic: OSS_KEY_PREFIX + sha-based object name.
        base = (settings.oss_key_prefix or "")
        if base and (not base.endswith("/")):
            base = base + "/"
        e = (ext or "bin").lstrip(".").lower()
        k = (kind or "audio").strip().lower()
        key = f"{base}audio/{k}/{sha}.{e}"

        put_res = put_object_bytes(key=key, data=audio_bytes, content_type=mime)
        storage_backend = "oss"
        oss_bucket = settings.oss_bucket
        oss_key = key
        oss_etag = put_res.etag
        oss_version_id = put_res.version_id
        stored_path = make_oss_uri(oss_bucket, key)

    # 3) Upsert AssetRow (dedup by canonical id)
    meta = {
        "type": "audio",
        "kind": (kind or ""),
        "ext": (ext or "").lstrip("."),
        "bytes": len(audio_bytes),
    }
    if metadata_extra:
        try:
            # English: Keep caller-supplied fields but protect core fields from accidental overwrite.
            safe_extra = dict(metadata_extra)
            for k in ("type", "kind", "ext", "bytes"):
                safe_extra.pop(k, None)
            meta.update(safe_extra)
        except Exception:
            pass

    existing = db.get(AssetRow, asset_id_canon)
    if existing is None:
        a = AssetRow(
            id=asset_id_canon,
            space_id=sid,
            document_id=did,
            path=stored_path,
            mime=mime,
            sha256=sha,
            caption=(caption or ""),
            people_enc="",
            metadata_json=json.dumps(meta, ensure_ascii=False),
            storage_backend=storage_backend,
            oss_bucket=oss_bucket,
            oss_key=oss_key,
            oss_etag=oss_etag,
            oss_version_id=oss_version_id,
        )
        db.add(a)
        db.commit()
        return asset_id_raw, a

    old_path = existing.path
    old_sha = existing.sha256

    existing.document_id = did
    existing.path = stored_path
    existing.mime = mime
    existing.sha256 = sha
    existing.caption = (caption or "")
    existing.metadata_json = json.dumps(meta, ensure_ascii=False)
    existing.storage_backend = storage_backend
    existing.oss_bucket = oss_bucket
    existing.oss_key = oss_key
    existing.oss_etag = oss_etag
    existing.oss_version_id = oss_version_id
    db.commit()

    if old_path != stored_path or old_sha != sha:
        _cleanup_replaced_audio_storage_if_unreferenced(db, old_path=old_path, old_sha=old_sha)

    return asset_id_raw, existing
