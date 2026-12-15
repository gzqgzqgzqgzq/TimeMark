"""
Speech providers (ASR / TTS).

English:
- Keep this module provider-agnostic for future expansion.
- Alibaba DashScope is used for Mainland China by default.

DashScope TTS HTTP API (Mainland docs shape):
- Endpoint: https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation
- Body: { "model": "...", "input": { "text": "...", "voice": "...", "language_type": "Chinese|English|Auto" } }
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import time
import wave
from dataclasses import dataclass
from io import BytesIO
from typing import Any, Dict, List, Literal, Optional, Protocol, Tuple

import requests

from app.core.config import settings

# ---------------------------------------------------------------------
# Result schemas
# ---------------------------------------------------------------------


@dataclass
class ASRResult:
    text: str
    provider: str
    model: str


@dataclass
class TTSResult:
    provider: str
    model: str
    mime: str
    ext: str
    # English: If a single-chunk synthesis succeeds, we can return provider URL directly.
    # If we need to merge multiple chunks, we return audio_bytes and leave audio_url empty.
    audio_url: Optional[str] = None
    audio_bytes: Optional[bytes] = None


class SpeechProvider(Protocol):
    def asr(self, audio_bytes: bytes, *, mime: str, language: Optional[str] = None) -> ASRResult: ...
    def tts(self, text: str, *, voice: Optional[str] = None, language_type: Optional[str] = None, fmt: Optional[str] = None) -> TTSResult: ...


# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------


_EXT_TO_MIME = {
    "wav": "audio/wav",
    "mp3": "audio/mpeg",
    "ogg": "audio/ogg",
    "opus": "audio/ogg",
    "pcm": "application/octet-stream",
    "bin": "application/octet-stream",
}


def _ext_to_mime(ext: str) -> str:
    return _EXT_TO_MIME.get((ext or "").lower().lstrip("."), "application/octet-stream")


def _get_api_key() -> str:
    # English: Allow a dedicated SPEECH_API_KEY, otherwise reuse LLM/MM keys.
    k = (settings.speech_api_key or "").strip()
    if k:
        return k
    # Fallbacks (keep compatibility with older setups)
    k = (getattr(settings, "llm_api_key", "") or "").strip()
    if k:
        return k
    k = (getattr(settings, "mm_embed_api_key", "") or "").strip()
    return k


def _raise_for_api(resp: requests.Response, *, prefix: str) -> None:
    if 200 <= resp.status_code < 300:
        return
    try:
        j = resp.json()
    except Exception:
        j = {"status_code": resp.status_code, "text": resp.text}
    raise ValueError(f"{prefix}: HTTP {resp.status_code} {j}")


_LANG_ALIASES = {
    "auto": "Auto",
    "": "Auto",
    "zh": "Chinese",
    "cn": "Chinese",
    "中文": "Chinese",
    "chinese": "Chinese",
    "en": "English",
    "英文": "English",
    "english": "English",
}


def _normalize_language_type(v: Optional[str]) -> str:
    """
    English:
    DashScope TTS supports language_type: Auto | Chinese | English.
    Accept a few common aliases ("zh", "en", "中文", ...).
    """
    s = (v or "").strip()
    if not s:
        return "Auto"
    key = s.lower()
    return _LANG_ALIASES.get(key, s)  # keep custom value if user knows what they are doing


def _clip_text(text: str, *, max_chars: int) -> str:
    t = (text or "").strip()
    if not t:
        return ""
    if max_chars <= 0:
        return t
    return t[:max_chars]


_PUNC_SPLIT_RE = re.compile(r"[。！？!?；;，,：:\n\.]")


def _split_by_punctuation(text: str) -> List[str]:
    """
    English:
    Split text into sentence-like pieces while keeping punctuation.
    This is used to find nicer split points when we have to backoff.
    """
    t = (text or "").strip()
    if not t:
        return []
    parts: List[str] = []
    buf: List[str] = []
    for ch in t:
        buf.append(ch)
        if _PUNC_SPLIT_RE.match(ch):
            s = "".join(buf).strip()
            if s:
                parts.append(s)
            buf = []
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def _best_mid_split(text: str) -> Tuple[str, str]:
    """
    English:
    Split into 2 parts near the middle, preferring punctuation boundaries.
    """
    t = (text or "").strip()
    if len(t) <= 1:
        return t, ""
    pieces = _split_by_punctuation(t)
    if len(pieces) >= 2:
        # Greedy pack from left until >= half
        half = max(1, len(t) // 2)
        left: List[str] = []
        cur = 0
        for p in pieces:
            if cur < half or not left:
                left.append(p)
                cur += len(p)
            else:
                break
        a = "".join(left).strip()
        b = t[len(a) :].strip()
        if a and b:
            return a, b
    # Fallback: hard cut
    mid = len(t) // 2
    return t[:mid].strip(), t[mid:].strip()


def _merge_wav_bytes(wavs: List[bytes]) -> bytes:
    """
    English:
    Merge multiple WAV byte blobs into a single WAV blob.

    Notes:
    - `wave.getparams()` includes `nframes`, which differs across segments by design.
      We must ignore `nframes` when checking format compatibility.
    - We require the following to match: nchannels, sampwidth, framerate, comptype, compname.
    """
    if not wavs:
        return b""
    if len(wavs) == 1:
        return wavs[0]

    def _fmt_key(p: wave._wave_params) -> tuple:
        return (p.nchannels, p.sampwidth, p.framerate, p.comptype, p.compname)

    out = BytesIO()
    out_writer: Optional[wave.Wave_write] = None
    ref_key: Optional[tuple] = None
    ref_params: Optional[wave._wave_params] = None

    try:
        for w in wavs:
            with wave.open(BytesIO(w), "rb") as r:
                params = r.getparams()
                key = _fmt_key(params)

                if ref_key is None:
                    ref_key = key
                    ref_params = params
                    out_writer = wave.open(out, "wb")
                    # Use the first segment's params to configure the output writer.
                    # `nframes` is ignored/overwritten by the writer when frames are written.
                    out_writer.setparams(params)
                else:
                    if key != ref_key:
                        raise ValueError(f"WAV params mismatch: got={params} ref={ref_params}")

                frames = r.readframes(r.getnframes())
                assert out_writer is not None
                out_writer.writeframes(frames)
    finally:
        if out_writer is not None:
            out_writer.close()

    return out.getvalue()


def _is_too_long_error(e: Exception) -> bool:
    """
    English:
    Detect provider "input length range" errors to trigger backoff splitting.
    """
    s = str(e)
    return ("Range of input length" in s) or ("input length" in s and "should be" in s)


# ---------------------------------------------------------------------
# Alibaba (DashScope)
# ---------------------------------------------------------------------


class AlibabaSpeechProvider:
    name = "alibaba"

    def __init__(self) -> None:
        self.api_key = _get_api_key()
        if not self.api_key:
            raise RuntimeError("Speech API key is missing. Set SPEECH_API_KEY or reuse LLM/MM keys.")

    def asr(self, audio_bytes: bytes, *, mime: str, language: Optional[str] = None) -> ASRResult:
        """
        English:
        DashScope Qwen-ASR (OpenAI compatible) uses /chat/completions with `input_audio`,
        not /audio/transcriptions.
        """
        from openai import OpenAI  # type: ignore

        base_url = (settings.speech_asr_base_url or "").strip()
        model = (settings.speech_asr_model or "qwen3-asr-flash").strip()
        if not base_url:
            # English: Avoid silently falling back to OpenAI default base_url.
            raise RuntimeError("SPEECH_ASR_BASE_URL is empty. Set it to DashScope compatible-mode base_url.")

        client = OpenAI(api_key=self.api_key, base_url=base_url)

        mime2 = (mime or "application/octet-stream").strip()
        b64 = base64.b64encode(audio_bytes).decode("ascii")
        data_url = f"data:{mime2};base64,{b64}"  # Data URL: data:<mediatype>;base64,<data>

        extra_body: Dict[str, Any] = {"asr_options": {"enable_itn": False}}
        if language:
            extra_body["asr_options"]["language"] = language

        completion = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "input_audio", "input_audio": {"data": data_url}},
                    ],
                }
            ],
            stream=False,
            extra_body=extra_body,
        )

        content = completion.choices[0].message.content
        if isinstance(content, str):
            text = content
        elif isinstance(content, list):
            parts: List[str] = []
            for p in content:
                if isinstance(p, dict):
                    # Best-effort extraction for structured content
                    if p.get("type") == "text" and p.get("text"):
                        parts.append(str(p["text"]))
                    elif "text" in p:
                        parts.append(str(p["text"]))
                else:
                    parts.append(str(p))
            text = "".join(parts)
        else:
            text = str(content or "")

        return ASRResult(text=text, provider=self.name, model=model)

    def _tts_http_once(self, text: str, *, voice: str, language_type: str) -> str:
        """
        English:
        Call DashScope TTS once and return provider audio URL (WAV by default).
        Request shape follows DashScope Mainland docs.
        """
        endpoint = (settings.speech_tts_endpoint or "").strip()
        model = (settings.speech_tts_model or "qwen-tts").strip()

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        input_obj: Dict[str, Any] = {"text": text, "voice": voice}
        # Docs show language_type is optional; include only when user wants to force it.
        if language_type and language_type != "Auto":
            input_obj["language_type"] = language_type

        payload = {"model": model, "input": input_obj}

        resp = requests.post(endpoint, headers=headers, json=payload, timeout=120)
        _raise_for_api(resp, prefix="DashScope TTS failed")
        data = resp.json() or {}

        out = data.get("output") or {}
        aud = out.get("audio") or {}
        url = (aud.get("url") or "").strip()
        if not url:
            raise ValueError(f"DashScope TTS failed: missing output.audio.url, resp={data}")
        return url

    def tts(
        self,
        text: str,
        *,
        voice: Optional[str] = None,
        language_type: Optional[str] = None,
        fmt: Optional[str] = None,
    ) -> TTSResult:
        """
        English:
        - If the provider returns a single audio URL, we return it directly.
        - If we must split due to provider input limits, we download WAVs and merge them.

        Important:
        - qwen-tts has strict input limits (docs mention 512 tokens).
        - We implement an adaptive backoff: on input-length errors, split and retry.
        """
        model = (settings.speech_tts_model or "qwen-tts").strip()

        v = (voice or settings.speech_tts_voice or "Cherry").strip()
        lang = _normalize_language_type(language_type or settings.speech_tts_language_type)

        # Format: keep for compatibility, but DashScope TTS (generation) returns WAV by default.
        _ = fmt  # intentionally unused
        ext = "wav"
        mime = _ext_to_mime(ext)

        total_cap = int(getattr(settings, "speech_tts_max_total_len", 4096) or 4096)
        t0 = _clip_text(text, max_chars=max(total_cap, 1)).strip()
        if not t0:
            raise ValueError("TTS text is empty.")

        max_chunks = int(getattr(settings, "speech_tts_max_chunks", 20) or 20)
        if max_chunks <= 0:
            max_chunks = 20

        urls: List[str] = []

        def _synth_recursive(piece: str, depth: int = 0) -> None:
            nonlocal urls
            p = (piece or "").strip()
            if not p:
                return
            if len(urls) >= max_chunks:
                raise ValueError(
                    f"TTS exceeded max chunks ({max_chunks}). "
                    "Reduce answer length or increase SPEECH_TTS_MAX_CHUNKS."
                )
            if depth > 50:
                raise ValueError("TTS split recursion too deep.")
            # Proactive split: avoid DashScope 400 (input length should be [1, 512]) for long pieces.
            # English:
            # - DashScope limits input length per request. We use a conservative char-length guard.
            # - If it still fails due to token-level limits, we fallback to _is_too_long_error handling below.
            max_input_len = int(getattr(settings, "speech_tts_max_input_len", 512) or 512)
            if max_input_len > 0 and len(p) > max_input_len and len(p) > 1:
                a, b = _best_mid_split(p)
                if a == p or not b:
                    mid = max(1, len(p) // 2)
                    a, b = p[:mid], p[mid:]
                _synth_recursive(a, depth + 1)
                _synth_recursive(b, depth + 1)
                return

            try:
                url = self._tts_http_once(p, voice=v, language_type=lang)
                urls.append(url)
                return
            except Exception as e:
                if _is_too_long_error(e) and len(p) > 1:
                    a, b = _best_mid_split(p)
                    if a == p or not b:
                        mid = max(1, len(p) // 2)
                        a, b = p[:mid], p[mid:]
                    _synth_recursive(a, depth + 1)
                    _synth_recursive(b, depth + 1)
                    return
                raise

        _synth_recursive(t0, 0)

        if not urls:
            raise ValueError("TTS returned no audio.")

        # Single chunk: return provider URL directly (service layer can decide whether to persist)
        if len(urls) == 1:
            return TTSResult(provider=self.name, model=model, mime=mime, ext=ext, audio_url=urls[0], audio_bytes=None)

        # Multi-chunk: download + merge to a single WAV (must be self-hosted)
        wav_blobs: List[bytes] = []
        for u in urls:
            r = requests.get(u, timeout=120)
            _raise_for_api(r, prefix="DashScope TTS fetch failed")
            wav_blobs.append(r.content)

        merged = _merge_wav_bytes(wav_blobs)
        if not merged:
            raise ValueError("Merged TTS audio is empty.")
        return TTSResult(provider=self.name, model=model, mime=mime, ext=ext, audio_url=None, audio_bytes=merged)


# ---------------------------------------------------------------------
# BytePlus (Volcengine / Doubao oversea) - HTTP TTS
# ---------------------------------------------------------------------


class BytePlusSpeechProvider:
    """
    English:
    - Implements HTTP TTS only (returns base64 audio in JSON).
    - Kept for compatibility with previous prototypes.
    """

    name = "byteplus"

    def __init__(self) -> None:
        self.url = settings.byteplus_tts_url
        self.appid = settings.byteplus_appid
        self.token = settings.byteplus_token
        self.uid = settings.byteplus_uid
        self.voice = settings.byteplus_voice
        self.voice_type = settings.byteplus_voice_type

    def asr(self, audio_bytes: bytes, *, mime: str, language: Optional[str] = None) -> ASRResult:
        raise NotImplementedError("BytePlus ASR is not implemented in this prototype.")

    def tts(
        self,
        text: str,
        *,
        voice: Optional[str] = None,
        language_type: Optional[str] = None,
        fmt: Optional[str] = None,
    ) -> TTSResult:
        if not self.appid or not self.token:
            raise RuntimeError("Missing BytePlus credentials (set BYTEPLUS_APPID/BYTEPLUS_TOKEN).")

        encoding = (fmt or "wav").lower().lstrip(".")  # wav/pcm/ogg_opus/mp3
        ext = "wav" if encoding == "wav" else ("mp3" if encoding == "mp3" else ("ogg" if "ogg" in encoding else encoding))
        mime = _ext_to_mime(ext)

        reqid = hashlib.md5(f"{time.time()}-{os.getpid()}".encode("utf-8")).hexdigest()
        body: Dict[str, Any] = {
            "app": {"appid": self.appid, "token": self.token, "cluster": "volcano_tts"},
            "user": {"uid": self.uid},
            "audio": {
                "voice": voice or self.voice,
                "voice_type": voice or self.voice_type,
                "encoding": encoding,
            },
            "request": {
                "reqid": reqid,
                "text": (text or "").strip(),
                "text_type": "plain",
                "operation": "query",
            },
        }

        resp = requests.post(self.url, json=body, timeout=120)
        _raise_for_api(resp, prefix="BytePlus TTS failed")
        data = resp.json() or {}

        # Success code 3000 (per BytePlus docs)
        if int(data.get("code", -1)) != 3000:
            raise RuntimeError(f"BytePlus TTS failed: {data}")

        b64_audio = data.get("data")
        if not b64_audio:
            raise RuntimeError(f"BytePlus TTS missing audio data: {data}")

        audio_bytes = base64.b64decode(b64_audio)
        return TTSResult(provider=self.name, model="byteplus-tts", mime=mime, ext=ext, audio_url=None, audio_bytes=audio_bytes)


# ---------------------------------------------------------------------
# Mock
# ---------------------------------------------------------------------


class MockSpeechProvider:
    name = "mock"

    def asr(self, audio_bytes: bytes, *, mime: str, language: Optional[str] = None) -> ASRResult:
        return ASRResult(text="", provider=self.name, model="mock")

    def tts(self, text: str, *, voice: Optional[str] = None, language_type: Optional[str] = None, fmt: Optional[str] = None) -> TTSResult:
        return TTSResult(provider=self.name, model="mock", mime="audio/wav", ext="wav", audio_url=None, audio_bytes=b"")


# ---------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------


def get_speech_provider(kind: Literal["asr", "tts"]) -> SpeechProvider:
    """
    English:
    Resolve provider based on settings. Allows separate ASR/TTS providers.

    - SPEECH_PROVIDER: default provider for both
    - SPEECH_ASR_PROVIDER / SPEECH_TTS_PROVIDER: override per kind
    """
    base = (settings.speech_provider or "alibaba").strip().lower()
    if kind == "asr":
        p = (settings.speech_asr_provider or "").strip().lower() or base
    else:
        p = (settings.speech_tts_provider or "").strip().lower() or base

    if p in ("alibaba", "aliyun", "dashscope", "qwen"):
        return AlibabaSpeechProvider()
    if p in ("byteplus", "volcengine", "doubao"):
        return BytePlusSpeechProvider()
    if p in ("mock", "noop", "none"):
        return MockSpeechProvider()

    raise RuntimeError(f"Unknown speech provider: {p}")
