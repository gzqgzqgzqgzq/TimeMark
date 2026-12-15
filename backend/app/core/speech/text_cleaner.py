"""Utilities for making answer text safe and pleasant for TTS.

English:
- UI/export still keep raw citation IDs for machine resolution.
- TTS should not read technical IDs such as asset-xxxx, doc::c0001, or person ids aloud.
- For RAG answers, citation labels should follow the query language: English by default,
  Chinese only when the user query is Chinese.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, Mapping, Optional

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_IMG_TOKEN_RE = re.compile(r"\[\s*img\s*:\s*(?P<id>[^\]]+)\s*\]", re.IGNORECASE)
_CHUNK_TOKEN_RE = re.compile(r"\[\s*(?P<id>[^\[\]]+::c\d{4})\s*\]", re.IGNORECASE)
_BRACKET_TOKEN_RE = re.compile(r"\[\s*(?P<id>[^\[\]]+)\s*\]")
_ASSET_ID_RE = re.compile(r"\b(?:[A-Za-z0-9_.-]+::)?asset-[A-Za-z0-9_-]+\b")
_CHUNK_ID_RE = re.compile(r"\b[A-Za-z0-9_.:-]+::c\d{4}\b", re.IGNORECASE)
_INTERNAL_ENTITY_ID_RE = re.compile(
    r"\b(?:[A-Za-z0-9_.-]+::)?(?:(?:person|cluster|face)-[A-Za-z0-9_-]{6,}|[a-f0-9]{16,})\b",
    re.IGNORECASE,
)
_MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")
_SPACE_BEFORE_PUNCT_RE = re.compile(r"\s+([,.;:!?，。！？；：])")
_SPACE_AFTER_ZH_LABEL_RE = re.compile(r"(参考(?:文档|图片))\s+(\d+)")


def _contains_cjk(text: str) -> bool:
    return bool(_CJK_RE.search(text or ""))


def _normalize_language_hint(value: Optional[str]) -> Optional[str]:
    raw = str(value or "").strip().lower()
    if not raw:
        return None
    if raw in {"zh", "zh-cn", "zh_cn", "chinese", "cn", "mandarin", "中文", "汉语", "普通话"}:
        return "zh"
    if raw in {"en", "en-us", "en_us", "english", "英文", "英语"}:
        return "en"
    return None


def _prefer_chinese_labels(*, query: Optional[str], text: str, language: Optional[str]) -> bool:
    """Decide citation label language for TTS.

    English:
    - Query language wins for RAG voice answers.
    - Explicit language hints are respected when there is no query.
    - If neither exists, infer from text as a fallback for standalone /speech/tts.
    - Default is English.
    """
    if query is not None:
        return _contains_cjk(query)

    lang = _normalize_language_hint(language)
    if lang == "zh":
        return True
    if lang == "en":
        return False

    return _contains_cjk(text)


def _id_variants(value: Any) -> set[str]:
    raw = str(value or "").strip()
    if not raw:
        return set()

    out = {raw}
    if raw.lower().startswith("img:"):
        out.add(raw[4:].strip())
    if "::" in raw:
        out.add(raw.split("::")[-1].strip())
    return {x for x in out if x}


def _add_variants(mapping: Dict[str, int], value: Any, index: int) -> None:
    for v in _id_variants(value):
        mapping.setdefault(v, index)


def _build_image_map(images: Optional[Iterable[Mapping[str, Any]]]) -> Dict[str, int]:
    mapping: Dict[str, int] = {}
    for idx, item in enumerate(images or [], start=1):
        if not isinstance(item, Mapping):
            continue
        for key in ("asset_id", "asset_id_raw", "asset_id_canon", "canonical_id", "canonicalAssetId", "id", "assetId"):
            _add_variants(mapping, item.get(key), idx)
    return mapping


def _build_chunk_map(chunks: Optional[Iterable[Mapping[str, Any]]]) -> Dict[str, int]:
    mapping: Dict[str, int] = {}
    for idx, item in enumerate(chunks or [], start=1):
        if not isinstance(item, Mapping):
            continue
        for key in ("chunk_id", "chunk_id_raw", "chunk_id_canon", "id"):
            _add_variants(mapping, item.get(key), idx)
    return mapping


def _looks_like_internal_person_id(value: Any) -> bool:
    raw = str(value or "").strip()
    if not raw:
        return False

    lower = raw.lower()
    if lower.startswith("img:"):
        return False
    if "asset-" in lower:
        return False
    if re.search(r"::c\d{4}$", raw, re.IGNORECASE):
        return False

    if re.match(r"^(person|cluster|face)-[A-Za-z0-9_-]{6,}$", raw, re.IGNORECASE):
        return True
    if re.match(r"^[A-Za-z0-9_.-]+::(person|cluster|face)-[A-Za-z0-9_-]{6,}$", raw, re.IGNORECASE):
        return True
    if re.match(r"^[A-Za-z0-9_.-]+::[a-f0-9]{16,}$", raw, re.IGNORECASE):
        return True

    return False


def _remove_internal_person_token(match: re.Match[str]) -> str:
    ref = (match.group("id") or "").strip()
    if _looks_like_internal_person_id(ref):
        return ""
    return match.group(0)


def _remove_internal_person_id(match: re.Match[str]) -> str:
    ref = match.group(0)
    if _looks_like_internal_person_id(ref):
        return ""
    return ref


def build_tts_friendly_text(
    text: str,
    *,
    chunks: Optional[Iterable[Mapping[str, Any]]] = None,
    images: Optional[Iterable[Mapping[str, Any]]] = None,
    query: Optional[str] = None,
    language: Optional[str] = None,
) -> str:
    """Return text with technical citation IDs replaced by natural spoken labels.

    English:
    - [img:asset-xxx] becomes "reference image 1" / "参考图片1" when the asset is known.
    - [doc::c0001] becomes "reference document 1" / "参考文档1" when the chunk is known.
    - Raw relationship/person ids are removed, because the spoken answer should use names.
    - Query language controls label language for RAG TTS: English by default, Chinese if the query is Chinese.
    - Unknown raw technical IDs are removed or replaced with generic reference labels so TTS never reads them verbatim.
    """
    raw = str(text or "").strip()
    if not raw:
        return ""

    is_zh = _prefer_chinese_labels(query=query, text=raw, language=language)
    image_label = "参考图片" if is_zh else "reference image"
    document_label = "参考文档" if is_zh else "reference document"

    image_map = _build_image_map(images)
    chunk_map = _build_chunk_map(chunks)

    def label_with_index(label: str, idx: Optional[int]) -> str:
        if not idx:
            return label
        return f"{label}{idx}" if is_zh else f"{label} {idx}"

    def repl_img(match: re.Match[str]) -> str:
        ref = (match.group("id") or "").strip()
        idx = None
        for v in _id_variants(ref):
            idx = image_map.get(v)
            if idx:
                break
        return label_with_index(image_label, idx)

    def repl_chunk(match: re.Match[str]) -> str:
        ref = (match.group("id") or "").strip()
        idx = None
        for v in _id_variants(ref):
            idx = chunk_map.get(v)
            if idx:
                break
        return label_with_index(document_label, idx)

    cleaned = _IMG_TOKEN_RE.sub(repl_img, raw)
    cleaned = _CHUNK_TOKEN_RE.sub(repl_chunk, cleaned)

    # Remove bracketed internal person ids copied from relationship context, e.g.
    # [space_default::1d41a3e9cde94ca1289b52ee8007517e].
    cleaned = _BRACKET_TOKEN_RE.sub(_remove_internal_person_token, cleaned)

    # Last-resort cleanup for IDs that leaked outside bracket citation tokens.
    cleaned = _ASSET_ID_RE.sub(image_label, cleaned)
    cleaned = _CHUNK_ID_RE.sub(document_label, cleaned)
    cleaned = _INTERNAL_ENTITY_ID_RE.sub(_remove_internal_person_id, cleaned)

    # Make the result more natural for TTS.
    cleaned = _SPACE_AFTER_ZH_LABEL_RE.sub(r"\1\2", cleaned)
    cleaned = _SPACE_BEFORE_PUNCT_RE.sub(r"\1", cleaned)
    cleaned = _MULTI_SPACE_RE.sub(" ", cleaned)
    cleaned = re.sub(r"\s+\.", ".", cleaned)
    cleaned = re.sub(r"\s+,", ",", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned or raw
