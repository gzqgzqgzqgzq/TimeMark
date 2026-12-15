"""High-level speech service.

English:
This module offers easy-to-use functions for API routes and other modules.
"""

from __future__ import annotations

import re

from typing import Any, Dict, Optional, List, Iterable, Tuple

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.providers.speech import ASRResult, TTSResult, get_speech_provider
from app.core.speech.audio_assets import persist_audio_asset
from app.core.storage.asset_urls import asset_best_url
from app.core.utils.space import canon_id, normalize_space_id


def asr_bytes(audio_bytes: bytes, *, mime: str, language: Optional[str] = None) -> ASRResult:
    """Transcribe audio bytes to text."""
    provider = get_speech_provider("asr")
    return provider.asr(audio_bytes, mime=mime, language=language)


def tts_text(
    db: Session,
    request: Any,  # kept for backward compatibility (routes pass Request)
    *,
    space_id: str,
    text: str,
    voice: Optional[str] = None,
    language_type: Optional[str] = None,
    fmt: Optional[str] = None,
    store_mode: Optional[str] = None,
) -> Dict[str, Any]:
    """Synthesize text to speech.

    Returns a dict that is friendly for JSON responses.

    store_mode:
      - "external": return provider URL when possible (lowest server load)
      - "asset": persist to AssetRow and return an internal/OSS URL
    """

    sid = normalize_space_id(space_id)
    store_mode = (store_mode or settings.speech_tts_store_mode or "external").lower().strip()

    provider = get_speech_provider("tts")
    r: TTSResult = provider.tts(text, voice=voice, language_type=language_type, fmt=fmt)

    # Lowest-load path: return provider URL directly.
    if store_mode == "external" and r.audio_url:
        return {
            "provider": r.provider,
            "model": r.model,
            "format": r.ext,
            "mime": r.mime,
            "audio_url": r.audio_url,
        }

    # Persist path: use bytes if available; otherwise fetch from provider URL.
    audio_bytes = r.audio_bytes
    if audio_bytes is None and r.audio_url:
        import requests

        resp = requests.get(r.audio_url, timeout=60)
        resp.raise_for_status()
        audio_bytes = resp.content

    if not audio_bytes:
        raise RuntimeError("TTS returned empty audio.")

    asset_id_raw, asset_row = persist_audio_asset(
        db,
        space_id=sid,
        audio_bytes=audio_bytes,
        mime=r.mime,
        ext=r.ext,
        kind="tts",
    )
    # English: For OSS-backed assets, return a signed URL; for local-backed assets,
    # return a backend route using the RAW asset id to avoid double-canon issues in /assets/{id}.
    path_str = str(getattr(asset_row, "path", "") or "")
    is_oss = (getattr(asset_row, "storage_backend", "") == "oss") or path_str.startswith("oss://")
    if is_oss:
        url = asset_best_url(asset_row, backend_prefix="/v1")
    else:
        url = f"/v1/assets/{asset_id_raw}"
    return {
        "provider": r.provider,
        "model": r.model,
        "format": r.ext,
        "mime": r.mime,
        "asset_id": asset_id_raw,
        "asset_id_canon": canon_id(sid, asset_id_raw),
        "audio_url": url,
    }




def tts_text_bytes(
    *,
    text: str,
    voice: Optional[str] = None,
    language_type: Optional[str] = None,
    fmt: Optional[str] = None,
) -> Dict[str, Any]:
    """English:
    Synthesize text to speech and return raw audio bytes (no DB write).

    This is useful when the frontend wants a one-off audio file without
    polluting the assets table.
    """

    provider = get_speech_provider("tts")
    r: TTSResult = provider.tts(text, voice=voice, language_type=language_type, fmt=fmt)

    audio_bytes = r.audio_bytes
    if audio_bytes is None and r.audio_url:
        import requests

        resp = requests.get(r.audio_url, timeout=60)
        resp.raise_for_status()
        audio_bytes = resp.content

    if not audio_bytes:
        raise RuntimeError("TTS returned empty audio.")

    return {
        "provider": r.provider,
        "model": r.model,
        "format": r.ext,
        "mime": r.mime,
        "audio_bytes": audio_bytes,
    }

# -----------------------------
# Progressive / segmented TTS
# -----------------------------

def _split_text_for_tts(text: str) -> List[str]:
    """
    English:
    Smarter TTS chunking:
    1) Split into sentence-like units using punctuation and newlines.
    2) Pack units into chunks with a target length (not too short / not too long).
    3) Hard-split only when a single unit exceeds max_len.
    """
    t = (text or "").strip()
    if not t:
        return [""]

    # Normalize newlines
    t = t.replace("\r\n", "\n").replace("\r", "\n")

    max_len = int(settings.speech_tts_max_input_len or 512)
    max_chunks = int(settings.speech_tts_max_chunks or 20)
    max_total_len = int(settings.speech_tts_max_total_len or 4096)

    # Cap total length to avoid extremely long TTS jobs
    if max_total_len and len(t) > max_total_len:
        t = t[:max_total_len].rstrip()

    # Tune these ratios if you want faster first-audio or fewer API calls:
    # - smaller target_len => earlier playback but more segments/API calls
    # - larger target_len  => fewer calls but longer wait per segment
    target_len = min(max_len - 8, max(120, int(max_len * 0.60)))
    min_len = max(60, int(target_len * 0.45))

    # Sentence splitter: keep punctuation at the end of each unit when possible
    # English:
    # Split by common Chinese/English sentence-ending punctuation.
    # Includes: 。！？!? ;； :： . ... … (ellipsis)
    punct_re = re.compile(
        r"(.+?(?:[。！？!?；;:：]|\.{1,3}|…{1,2}))|(.+?$)"
    )

    def _split_line_to_units(line: str) -> List[str]:
        line = line.strip()
        if not line:
            return []
        units: List[str] = []
        for m in punct_re.finditer(line):
            seg = (m.group(1) or m.group(2) or "").strip()
            if seg:
                units.append(seg)
        return units or [line]

    # English:
    # Prefer splitting at these punctuation marks when hard-cutting long units.
    soft_punct = set("。！？!?；;:：,，、.…")

    def _hard_split_unit(s: str) -> List[str]:
        """English: Hard-split a long unit, preferring punctuation near the boundary."""
        s = s.strip()
        if len(s) <= max_len:
            return [s]
        out: List[str] = []
        i = 0
        while i < len(s):
            j = min(i + max_len, len(s))
            cut = j

            # Search backward for punctuation within the last ~80 chars,
            # but do not cut too early (respect min_len).
            k = j - 1
            lower = max(i + min_len, j - 80)
            while k >= lower:
                if s[k] in soft_punct:
                    cut = k + 1
                    break
                k -= 1

            if cut <= i:
                cut = j  # fallback

            piece = s[i:cut].strip()
            if piece:
                out.append(piece)
            i = cut
        return out

    # 1) Build minimal units from paragraphs -> lines -> punctuation
    units: List[str] = []
    for block in re.split(r"\n{2,}", t):
        b = block.strip()
        if not b:
            continue
        lines = b.split("\n")
        for li, line in enumerate(lines):
            if li > 0:
                units.append("\n")  # preserve line boundary
            units.extend(_split_line_to_units(line))
        units.append("\n")  # paragraph boundary

    # Remove trailing separators
    while units and units[-1] == "\n":
        units.pop()

    # 2) Expand any unit longer than max_len
    expanded: List[str] = []
    for u in units:
        if u == "\n":
            expanded.append(u)
            continue
        if len(u) > max_len:
            expanded.extend(_hard_split_unit(u))
        else:
            expanded.append(u)

    # 3) Pack units into chunks (greedy), keeping chunks around target_len
    chunks: List[str] = []
    buf = ""

    def _flush_buf() -> None:
        nonlocal buf
        s = buf.strip()
        if s:
            chunks.append(s)
        buf = ""

    for u in expanded:
        if len(chunks) >= max_chunks:
            break

        if u == "\n":
            # Light separator: keep newline only if buffer already has content
            if buf and not buf.endswith("\n"):
                buf += "\n"
            continue

        if not buf:
            buf = u
            continue

        sep = "\n" if buf.endswith("\n") else " "
        candidate = buf + sep + u

        if len(candidate) <= target_len:
            buf = candidate
        elif len(buf) < min_len and len(candidate) <= max_len:
            # If current chunk is too short, allow it to grow up to max_len
            buf = candidate
        else:
            _flush_buf()
            buf = u

    if len(chunks) < max_chunks:
        _flush_buf()

    # 4) Post-merge: avoid tiny chunks by merging into previous if possible
    merged: List[str] = []
    for c in chunks:
        if merged and len(c) < min_len and (len(merged[-1]) + 1 + len(c) <= max_len):
            merged[-1] = (merged[-1].rstrip() + " " + c.lstrip()).strip()
        else:
            merged.append(c)

    return merged[:max_chunks] or [t[:max_len]]


def _asset_download_url(*, asset_row: Any, asset_id_raw: str, backend_prefix: str = "/v1") -> str:
    """English: Return the best URL for an asset (OSS signed url or local /assets/{id})."""
    path_str = str(getattr(asset_row, "path", "") or "")
    is_oss = (getattr(asset_row, "storage_backend", "") == "oss") or path_str.startswith("oss://")
    if is_oss:
        return asset_best_url(asset_row, backend_prefix=backend_prefix)
    return f"{backend_prefix}/assets/{asset_id_raw}"


def tts_iter_segments(
    db: Session,
    request: Any,  # kept for backward compatibility
    *,
    space_id: str,
    text: str,
    voice: Optional[str] = None,
    language_type: Optional[str] = None,
    fmt: Optional[str] = None,
    store_mode: Optional[str] = None,
) -> Iterable[Dict[str, Any]]:
    """English: Yield TTS segments one by one as soon as they are ready."""
    sid = normalize_space_id(space_id)
    store_mode = (store_mode or settings.speech_tts_store_mode or "external").lower().strip()
    provider = get_speech_provider("tts")

    segments_text = _split_text_for_tts(text)
    for idx, seg_text in enumerate(segments_text):
        r: TTSResult = provider.tts(seg_text, voice=voice, language_type=language_type, fmt=fmt)

        seg: Dict[str, Any] = {
            "index": idx,
            "provider": r.provider,
            "model": r.model,
            "format": r.ext,
            "mime": r.mime,
        }

        # External mode prefers returning provider URL (no server bandwidth for playback).
        if store_mode == "external" and r.audio_url:
            seg["audio_url"] = r.audio_url
            yield seg
            continue

        # Otherwise, persist as an AssetRow (either because store_mode=asset, or provider returned bytes only).
        audio_bytes = r.audio_bytes
        if audio_bytes is None and r.audio_url:
            import requests
            resp = requests.get(r.audio_url, timeout=60)
            resp.raise_for_status()
            audio_bytes = resp.content
        if not audio_bytes:
            raise RuntimeError("TTS returned empty audio.")

        asset_id_raw, asset_row = persist_audio_asset(
            db,
            space_id=sid,
            audio_bytes=audio_bytes,
            mime=r.mime,
            ext=r.ext,
            kind="tts_segment",
        )
        seg.update(
            {
                "asset_id": asset_id_raw,
                "asset_id_canon": canon_id(sid, asset_id_raw),
                "audio_url": _asset_download_url(asset_row=asset_row, asset_id_raw=asset_id_raw, backend_prefix="/v1"),
            }
        )
        yield seg


def tts_text_segments(
    db: Session,
    request: Any,
    *,
    space_id: str,
    text: str,
    voice: Optional[str] = None,
    language_type: Optional[str] = None,
    fmt: Optional[str] = None,
    store_mode: Optional[str] = None,
) -> Dict[str, Any]:
    """English: Generate TTS as multiple segments (no merge/download unless needed)."""
    provider = get_speech_provider("tts")
    store_mode = (store_mode or settings.speech_tts_store_mode or "external").lower().strip()

    segs = list(
        tts_iter_segments(
            db,
            request,
            space_id=space_id,
            text=text,
            voice=voice,
            language_type=language_type,
            fmt=fmt,
            store_mode=store_mode,
        )
    )

    # Compatibility: if only one segment, expose audio_url at top-level too.
    audio_url = segs[0].get("audio_url") if len(segs) == 1 else ""
    asset_id = segs[0].get("asset_id") if len(segs) == 1 else ""

    return {
        "provider": segs[0].get("provider") if segs else getattr(provider, "name", "tts"),
        "model": segs[0].get("model") if segs else "",
        "format": segs[0].get("format") if segs else (fmt or "wav"),
        "mime": segs[0].get("mime") if segs else "audio/wav",
        "mode": store_mode,
        "segments": segs,
        "done": True,
        **({"audio_url": audio_url} if audio_url else {}),
        **({"asset_id": asset_id} if asset_id else {}),
    }


def _load_audio_bytes_from_segment(db: Session, *, space_id: str, seg: Dict[str, Any]) -> Tuple[bytes, str, str]:
    """Return (audio_bytes, mime, ext) for a segment dict."""
    sid = normalize_space_id(space_id)

    mime = (seg.get("mime") or "").strip() or "audio/wav"
    ext = (seg.get("format") or seg.get("ext") or "").strip() or "wav"

    # Prefer asset_id when present.
    asset_id = (seg.get("asset_id") or "").strip()
    if asset_id:
        from app.core.storage.models import AssetRow
        from app.core.storage.oss_client import get_object_bytes, parse_oss_uri

        aid = canon_id(sid, asset_id) if "::" not in asset_id else asset_id
        row = db.query(AssetRow).filter(AssetRow.id == aid).first()
        if not row:
            raise RuntimeError(f"Asset not found for segment: {asset_id}")

        path_str = str(getattr(row, "path", "") or "")
        is_oss = (getattr(row, "storage_backend", "") == "oss") or path_str.startswith("oss://")
        if is_oss:
            bucket, key = parse_oss_uri(path_str) if path_str.startswith("oss://") else (None, None)
            if key is None:
                raise RuntimeError(f"Invalid OSS path for asset: {path_str}")
            data = get_object_bytes(key=key, bucket_name=bucket)
            return data, mime, ext

        # Local path
        import os
        p = os.path.join(settings.storage_dir, path_str)
        if not os.path.exists(p):
            raise RuntimeError(f"Local asset file missing: {p}")
        with open(p, "rb") as f:
            return f.read(), mime, ext

    # Fallback: download audio_url
    url = (seg.get("audio_url") or "").strip()
    if not url:
        raise RuntimeError("Segment missing both asset_id and audio_url")
    import requests
    resp = requests.get(url, timeout=60)
    resp.raise_for_status()
    return resp.content, mime, ext


def merge_tts_segments(
    db: Session,
    request: Any,
    *,
    space_id: str,
    segments: List[Dict[str, Any]],
    kind: str = "tts_merged",
) -> Dict[str, Any]:
    """English: Merge multiple TTS segments into ONE WAV asset and return its URL.

    Notes:
    - Currently only supports WAV merge (to guarantee a valid output).
    - For 'external' segments, server will download them during merge (this happens only on export).
    """
    if not segments:
        raise ValueError("No segments to merge")

    # Validate formats: must all be wav.
    for s in segments:
        fmt = (s.get("format") or s.get("ext") or "").lower().strip()
        if fmt and fmt != "wav":
            raise ValueError("Only WAV segments can be merged currently. Please set tts_format=wav.")

    wavs: List[bytes] = []
    mime = "audio/wav"
    ext = "wav"
    for s in segments:
        b, m, e = _load_audio_bytes_from_segment(db, space_id=space_id, seg=s)
        wavs.append(b)
        mime = m or mime
        ext = e or ext

    from app.core.providers.speech import _merge_wav_bytes

    merged = _merge_wav_bytes(wavs)

    sid = normalize_space_id(space_id)
    asset_id_raw, asset_row = persist_audio_asset(
        db,
        space_id=sid,
        audio_bytes=merged,
        mime=mime,
        ext=ext,
        kind=kind,
    )
    url = _asset_download_url(asset_row=asset_row, asset_id_raw=asset_id_raw, backend_prefix="/v1")

    return {
        "provider": segments[0].get("provider") or "tts",
        "model": segments[0].get("model") or "",
        "format": "wav",
        "mime": mime,
        "asset_id": asset_id_raw,
        "asset_id_canon": canon_id(sid, asset_id_raw),
        "audio_url": url,
        "merged_from": len(segments),
    }



def merge_tts_segments_bytes(
    db: Session,
    request: Any,
    *,
    space_id: str,
    segments: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """English:
    Merge multiple TTS segments into ONE WAV byte stream (no DB write).

    It supports segments referencing either:
    - audio_url (external)
    - asset_id (internal)

    Notes:
    - Currently only supports WAV merge.
    """
    if not segments:
        raise ValueError("No segments to merge")

    for s in segments:
        fmt = (s.get("format") or s.get("ext") or "").lower().strip()
        if fmt and fmt != "wav":
            raise ValueError("Only WAV segments can be merged currently. Please set tts_format=wav.")

    wavs: List[bytes] = []
    mime = "audio/wav"
    ext = "wav"
    for s in segments:
        b, m, e = _load_audio_bytes_from_segment(db, space_id=space_id, seg=s)
        wavs.append(b)
        mime = m or mime
        ext = e or ext

    from app.core.providers.speech import _merge_wav_bytes

    merged = _merge_wav_bytes(wavs)

    return {
        "provider": segments[0].get("provider") or "tts",
        "model": segments[0].get("model") or "",
        "format": "wav",
        "mime": mime,
        "ext": ext,
        "audio_bytes": merged,
        "merged_from": len(segments),
    }
