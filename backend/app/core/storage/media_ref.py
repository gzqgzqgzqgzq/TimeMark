# app/core/storage/media_ref.py
from __future__ import annotations
from typing import Optional

from app.core.storage.oss_client import parse_oss_uri, sign_get_url


def resolve_media_ref_to_url(ref: str, *, expires_s: int = 3600) -> Optional[str]:
    """
    English:
    Convert a media reference into a fetchable URL.
    - oss://bucket/key -> signed URL
    - http(s)://...    -> returned as-is
    - otherwise        -> None
    """
    if not ref or not isinstance(ref, str):
        return None

    r = ref.strip()
    if r.startswith("oss://"):
        bucket, key = parse_oss_uri(r)
        return sign_get_url(bucket=bucket, key=key, expires=expires_s)

    if r.startswith("http://") or r.startswith("https://"):
        return r

    return None
