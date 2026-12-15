# app/core/providers/ocr.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, Optional, Dict, Any
import base64

from app.core.config import settings


class OCRProvider(Protocol):
    def ocr_image_bytes(
        self,
        image_bytes: bytes,
        *,
        mime: str,
        prompt: Optional[str] = None,
    ) -> "OCRResult": ...


@dataclass
class OCRResult:
    text: str
    provider: str
    model: str
    meta: Dict[str, Any]


def _to_data_url(image_bytes: bytes, mime: str) -> str:
    """
    English: Convert raw bytes into a Base64 Data URL so OpenAI-compatible APIs can consume it.
    """
    b64 = base64.b64encode(image_bytes).decode("utf-8")
    return f"data:{mime};base64,{b64}"


def _pick_api_key() -> str:
    """
    English:
    Prefer OCR_API_KEY. If not set, fallback to LLM_API_KEY so the user can reuse existing key.
    """
    key = (settings.ocr_api_key or "").strip()
    if key:
        return key
    key = (settings.llm_api_key or "").strip()
    if key:
        return key
    raise ValueError("OCR API key missing: set OCR_API_KEY or LLM_API_KEY")


class QwenOCROpenAICompatProvider:
    """
    English:
    Qwen-OCR via Alibaba Model Studio OpenAI-compatible endpoint:
      POST {base_url}/chat/completions
    """

    def __init__(self) -> None:
        self.api_key = _pick_api_key()
        self.base_url = (settings.ocr_base_url or "").rstrip("/")
        self.model = (settings.ocr_model or "").strip()
        if not self.base_url or not self.model:
            raise ValueError("OCR config missing: OCR_BASE_URL / OCR_MODEL")

        self.timeout_s = int(settings.ocr_timeout_s)
        self.max_tokens = int(settings.ocr_max_tokens)

    def ocr_image_bytes(
        self,
        image_bytes: bytes,
        *,
        mime: str,
        prompt: Optional[str] = None,
    ) -> OCRResult:
        from openai import OpenAI

        data_url = _to_data_url(image_bytes, mime)

        # English:
        # Default prompt is already "output only the text content",
        # but we keep it explicit to avoid any gateway differences.
        final_prompt = (prompt or "").strip() or (
            "Please output only the text content from the image without any additional descriptions or formatting."
        )

        client = OpenAI(api_key=self.api_key, base_url=self.base_url)

        resp = client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": data_url}},
                        {"type": "text", "text": final_prompt},
                    ],
                }
            ],
            # English: keep deterministic for OCR
            temperature=0.0,
            max_tokens=self.max_tokens,
            timeout=self.timeout_s,
        )

        text = (resp.choices[0].message.content or "").strip()

        return OCRResult(
            text=text,
            provider="qwen_ocr_openai_compat",
            model=self.model,
            meta={"base_url": self.base_url},
        )


def get_ocr_provider() -> OCRProvider:
    p = (settings.ocr_provider or "").strip().lower()
    if p == "off":
        raise ValueError("OCR is disabled. Use Photo upload to store an image locally.")
    if p in ("qwen_ocr", "qwen", "qwen_ocr_openai_compat", "openai_compat"):
        return QwenOCROpenAICompatProvider()
    raise ValueError(f"Unknown OCR_PROVIDER: {settings.ocr_provider}")
