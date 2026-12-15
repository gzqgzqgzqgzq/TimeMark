# app/core/storage/asset_urls.py
from __future__ import annotations

from typing import Optional, Tuple

from app.core.config import settings
from app.core.storage.models import AssetRow
from app.core.storage.oss_client import parse_oss_uri, sign_get_url


def _oss_mapping(asset: AssetRow) -> Optional[Tuple[str, str, Optional[str]]]:
    """
    English:
    Resolve OSS (bucket, key, version_id) from an AssetRow.
    Priority:
      1) asset.path == oss://bucket/key
      2) asset.oss_bucket + asset.oss_key
    """
    p = (asset.path or "").strip()
    if p.startswith("oss://"):
        bkt, key = parse_oss_uri(p)
        return bkt, key, asset.oss_version_id

    if (asset.storage_backend or "") == "oss" and asset.oss_bucket and asset.oss_key:
        return asset.oss_bucket, asset.oss_key, asset.oss_version_id

    return None


def asset_best_url(asset: AssetRow, *, expires_s: Optional[int] = None, backend_prefix: str = "/v1") -> str:
    """
    English:
    Return the best URL for frontend to load the asset:
      - OSS-backed: signed URL (frontend direct fetch from OSS)
      - Local-backed: backend route
    """
    m = _oss_mapping(asset)
    if m is not None:
        bucket, key, vid = m
        ttl = expires_s if expires_s is not None else settings.oss_signed_url_ttl_s
        # return sign_get_url(bucket=bucket, key=key, version_id=vid, expires=ttl)
        # IMPORTANT: ignore stored version_id for read/display URL generation
        return sign_get_url(bucket=bucket, key=key, version_id=None, expires=ttl)

    return f"{backend_prefix}/assets/{asset.id}"
