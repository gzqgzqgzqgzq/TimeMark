# app/core/export/image_resolver.py
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from pathlib import Path

from app.core.config import settings
from app.core.storage.db import get_session
from app.core.storage.models import AssetRow
from app.core.storage.oss_client import get_object_bytes, parse_oss_uri


@dataclass
class ResolvedImage:
    data: bytes
    mime: str
    caption: str = ""
    asset_id_canon: str = ""


def _read_local_bytes(rel_path: str, *, max_bytes: int) -> bytes:
    root = Path(settings.assets_dir).resolve()
    abs_path = (Path(settings.storage_dir) / rel_path).resolve()
    if not abs_path.is_relative_to(root):
        raise ValueError("Invalid asset path")
    if not os.path.exists(abs_path):
        raise FileNotFoundError(f"asset file missing: {abs_path}")
    size = os.path.getsize(abs_path)
    if max_bytes and size > max_bytes:
        raise ValueError(f"asset too large: {size} bytes, max {max_bytes}")
    with open(abs_path, "rb") as f:
        return f.read()


def _is_oss_asset(asset: AssetRow) -> bool:
    p = (asset.path or "").strip()
    return (asset.storage_backend == "oss") or p.startswith("oss://")


def _raw_from_canon(value: str) -> str:
    value = str(value or "").strip()
    if "::" in value:
        return value.split("::", 1)[1]
    return value


def _asset_id_candidates(*, space_id: str, desc: Dict[str, Any]) -> List[str]:
    """
    English:
    Build robust DB id candidates from raw/canonical ids.

    Why this matters:
    Older rows and different API paths may use either:
      - raw id: asset-xxxx
      - canonical id: space_id::asset-xxxx

    The PDF exporter may receive inline tokens like [img:asset-xxxx], so the
    resolver must try both forms before declaring the image unresolved.
    """
    ordered: List[str] = []

    def add(v: Any) -> None:
        v = str(v or "").strip()
        if v and v not in ordered:
            ordered.append(v)

    # Prefer explicit canonical fields, but do not trust that all DBs store only canonical ids.
    for key in ("asset_id_canon", "canonical_id", "canonicalAssetId", "id", "asset_id", "assetId"):
        v = str(desc.get(key) or "").strip()
        if not v:
            continue
        add(v)
        raw = _raw_from_canon(v)
        add(raw)
        if space_id and raw:
            add(f"{space_id}::{raw}")

    return ordered


def resolve_image_from_descriptor(
    *,
    space_id: str,
    desc: Dict[str, Any],
    max_bytes: int = 8 * 1024 * 1024,
) -> Optional[ResolvedImage]:
    """Resolve an asset ID in the active space. Only database storage paths are trusted."""
    caption = (desc.get("caption") or "").strip()
    mime_hint = (desc.get("mime") or "").strip() or "image/jpeg"
    # Try DB lookup first when we have any id.
    # Important: try both raw and canonical ids because existing deployments may
    # contain either form in assets.id, while LLM citations often use raw ids.
    id_candidates = _asset_id_candidates(space_id=space_id, desc=desc)
    for aid in id_candidates:
        with get_session() as db:
            asset = (
                db.query(AssetRow)
                .filter(AssetRow.space_id == space_id, AssetRow.id == aid)
                .one_or_none()
            )

        if asset is None:
            continue

        mime = (asset.mime or mime_hint or "image/jpeg").strip()
        caption = caption or (asset.caption or "")
        p = (asset.path or "").strip()
        if _is_oss_asset(asset):
            # Resolve bucket/key
            if p.startswith("oss://"):
                bkt, key = parse_oss_uri(p)
                data = get_object_bytes(key=key, bucket_name=bkt, version_id=asset.oss_version_id, max_bytes=max_bytes)
            elif asset.oss_bucket and asset.oss_key:
                data = get_object_bytes(key=asset.oss_key, bucket_name=asset.oss_bucket, version_id=asset.oss_version_id, max_bytes=max_bytes)
            else:
                raise RuntimeError("OSS mapping missing for asset")
            return ResolvedImage(data=data, mime=mime, caption=caption, asset_id_canon=aid)

        # local-backed
        data = _read_local_bytes(p, max_bytes=max_bytes)
        return ResolvedImage(data=data, mime=mime, caption=caption, asset_id_canon=aid)

    return None
