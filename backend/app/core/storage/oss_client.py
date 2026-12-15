"""app/core/storage/oss_client.py

English:
Small OSS helper focused on two operations:
  1) Upload bytes to OSS
  2) Generate a signed GET URL for a private object

Design goals:
  - Keep backend CPU/memory usage minimal.
  - Keep local DB as the authoritative metadata/index store.
  - Treat OSS as the blob store.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional, Tuple

if TYPE_CHECKING:
    import oss2

from app.core.config import settings

def get_object_bytes(
    *,
    key: str,
    bucket_name: Optional[str] = None,
    version_id: Optional[str] = None,
    max_bytes: int = 50 * 1024 * 1024,
) -> bytes:
    """
    English: Download object bytes from OSS.
    """
    b = _bucket_for(bucket_name)
    params = {"versionId": version_id} if version_id else None
    obj = b.get_object(key, params=params)
    data = obj.read()
    if max_bytes and len(data) > max_bytes:
        raise ValueError(f"OSS object too large: {len(data)} bytes, max {max_bytes}")
    return data

def parse_oss_uri(uri: str) -> Tuple[str, str]:
    """Parse `oss://bucket/key` into (bucket, key)."""
    if not uri.startswith("oss://"):
        raise ValueError(f"Not an OSS URI: {uri}")
    rest = uri[len("oss://"):]
    parts = rest.split("/", 1)
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError(f"Invalid OSS URI: {uri}")
    return parts[0], parts[1]


def make_oss_uri(bucket: str, key: str) -> str:
    return f"oss://{bucket}/{key}"


@dataclass
class OssPutResult:
    etag: str
    version_id: Optional[str]


def _bucket_for(bucket_name: Optional[str] = None) -> oss2.Bucket:
    bucket = bucket_name or settings.oss_bucket
    if not bucket:
        raise RuntimeError("OSS_BUCKET is not configured")
    if not settings.oss_access_key_id or not settings.oss_access_key_secret:
        raise RuntimeError("OSS credentials are not configured")
    try:
        import oss2
    except ImportError as exc:
        raise RuntimeError("OSS requires requirements-cloud.txt") from exc
    auth = oss2.Auth(settings.oss_access_key_id, settings.oss_access_key_secret)
    return oss2.Bucket(auth, settings.oss_endpoint, bucket)


def put_object_bytes(*, key: str, data: bytes, content_type: str, bucket_name: Optional[str] = None) -> OssPutResult:
    """Upload bytes to OSS and return ETag + (optional) version id."""
    b = _bucket_for(bucket_name)
    headers = {"Content-Type": content_type}
    result = b.put_object(key, data, headers=headers)
    version_id = None
    # English: When bucket versioning is enabled, OSS returns x-oss-version-id header.
    if hasattr(result, "resp") and result.resp is not None:
        version_id = result.resp.headers.get("x-oss-version-id")
    return OssPutResult(etag=getattr(result, "etag", ""), version_id=version_id)


def sign_get_url(
    *,
    key: str,
    expires: Optional[int] = None,
    # compatibility alias used across the codebase
    version_id: Optional[str] = None,
    bucket: Optional[str] = None,
) -> str:
    """Generate a signed GET URL for a private OSS object."""
    b = _bucket_for(bucket)
    ttl = expires if expires is not None else settings.oss_signed_url_ttl_s
    params = None
    if version_id:
        params = {"versionId": version_id}
    return b.sign_url("GET", key, ttl, params=params)


def delete_object(*, key: str, version_id: Optional[str] = None, bucket_name: Optional[str] = None) -> None:
    """Delete an OSS object.

    English:
    - If versioning is enabled, deleting without `version_id` will create a Delete Marker.
    - For privacy-critical "hard delete", you may need to delete all versions (not covered here).
    """
    b = _bucket_for(bucket_name)
    params = None
    if version_id:
        params = {"versionId": version_id}
    b.delete_object(key, params=params)
