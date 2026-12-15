from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

# ---------------------------------------------------------------------
# ID normalization helpers (raw + canonical)
# ---------------------------------------------------------------------

try:
    from app.core.utils.space import canon_id, split_canon_id
except Exception:  # pragma: no cover
    canon_id = None  # type: ignore
    split_canon_id = None  # type: ignore


def _id_raw_and_canon(space_id: str, any_id: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """
    English:
    Normalize an identifier to (raw_id, canonical_id) under the given space_id.

    - If input is already canonical, canonical_id is preserved.
    - If input is raw, canonical_id is canon_id(space_id, raw).
    - raw_id is derived from split_canon_id(canonical_id).
    """
    if any_id is None:
        return None, None
    v = str(any_id).strip()
    if not v:
        return None, None

    if canon_id is None or split_canon_id is None:
        # English: best-effort fallback
        return v, v

    try:
        cid = canon_id(space_id, v)
    except Exception:
        cid = v

    try:
        _sid, rid = split_canon_id(cid)
    except Exception:
        rid = v

    return rid, cid


def _augment_doc_fields(space_id: str, obj: Dict[str, Any], key: str = "document_id") -> None:
    if key not in obj:
        return
    raw, cid = _id_raw_and_canon(space_id, obj.get(key))
    if raw is not None:
        obj[key] = raw
    obj[f"{key}_canon"] = cid


def _augment_asset_fields(space_id: str, obj: Dict[str, Any], key: str = "asset_id") -> None:
    if key not in obj:
        return
    raw, cid = _id_raw_and_canon(space_id, obj.get(key))
    if raw is not None:
        obj[key] = raw
    obj[f"{key}_canon"] = cid


def _augment_chunk_fields(space_id: str, obj: Dict[str, Any]) -> None:
    # English: keep existing chunk_id unchanged for backward compatibility
    if "chunk_id" in obj and obj.get("chunk_id") is not None:
        obj.setdefault("chunk_id_canon", obj.get("chunk_id"))
        try:
            if split_canon_id is not None:
                _sid, rid = split_canon_id(str(obj.get("chunk_id_canon")))
                obj.setdefault("chunk_id_raw", rid)
            else:
                obj.setdefault("chunk_id_raw", obj.get("chunk_id_canon"))
        except Exception:
            obj.setdefault("chunk_id_raw", obj.get("chunk_id_canon"))

    _augment_doc_fields(space_id, obj, key="document_id")


def _augment_image_item_fields(space_id: str, obj: Dict[str, Any]) -> None:
    _augment_asset_fields(space_id, obj, key="asset_id")
    if "document_id" in obj and obj.get("document_id") is not None:
        _augment_doc_fields(space_id, obj, key="document_id")
