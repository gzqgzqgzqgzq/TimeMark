# app/core/providers/vlm.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, List, Dict, Any, Iterable
import os
import base64
from contextlib import suppress

from app.core.config import settings
from app.core.storage.oss_client import parse_oss_uri, sign_get_url


def _extract_delta_text(delta: Any) -> str:
    return str(getattr(delta, "content", None) or "")


def _extract_reasoning_text(delta: Any) -> str:
    candidates = (
        getattr(delta, "reasoning_content", None),
        getattr(delta, "reasoning", None),
        getattr(delta, "thinking", None),
    )
    for item in candidates:
        if isinstance(item, str) and item:
            return item
        if isinstance(item, list):
            parts: List[str] = []
            for x in item:
                txt = getattr(x, "text", None) if x is not None else None
                if not txt and isinstance(x, dict):
                    txt = x.get("text") or x.get("content")
                if txt:
                    parts.append(str(txt))
            if parts:
                return "".join(parts)
    return ""


def _extract_message_content(msg: Any) -> str:
    return str(getattr(msg, "content", None) or "")


def _extract_message_reasoning(msg: Any) -> str:
    candidates = (
        getattr(msg, "reasoning_content", None),
        getattr(msg, "reasoning", None),
        getattr(msg, "thinking", None),
    )
    for item in candidates:
        if isinstance(item, str) and item:
            return item
        if isinstance(item, list):
            parts: List[str] = []
            for x in item:
                txt = getattr(x, "text", None) if x is not None else None
                if not txt and isinstance(x, dict):
                    txt = x.get("text") or x.get("content")
                if txt:
                    parts.append(str(txt))
            if parts:
                return "".join(parts)
    return ""


class VLMProvider(Protocol):
    def chat_mm(
        self,
        *,
        system: str,
        user: str,
        context_chunks: List[Dict[str, Any]],
        images: List[Dict[str, Any]],
    ) -> str: ...

    def chat_mm_detailed(
        self,
        *,
        system: str,
        user: str,
        context_chunks: List[Dict[str, Any]],
        images: List[Dict[str, Any]],
        include_reasoning: bool = False,
    ) -> Dict[str, Any]: ...

    def chat_mm_stream(
            self,
            *,
            system: str,
            user: str,
            context_chunks: List[Dict[str, Any]],
            images: List[Dict[str, Any]],
    ) -> Iterable[Dict[str, Any]]: ...

    def chat_mm_stream_detailed(
            self,
            *,
            system: str,
            user: str,
            context_chunks: List[Dict[str, Any]],
            images: List[Dict[str, Any]],
            include_reasoning: bool = False,
    ) -> Iterable[Dict[str, Any]]: ...



def _resolve_asset_path(path: str) -> str:
    """
    English: Resolve a local asset path under storage_dir.
    Note: Do NOT call this for oss:// paths.
    """
    p = (path or "").strip()
    if not p:
        return ""
    if os.path.isabs(p):
        return p
    return os.path.abspath(os.path.join(settings.storage_dir, p))


def _resolve_image_url(img: Dict[str, Any]) -> str:
    """
    English: Resolve an image to a URL that OpenAI-compatible VLM can consume.
    Priority:
      1) img["url"] if already present (http/https/data)
      2) If img["path"] is oss://..., generate a signed URL
      3) Otherwise read local file and convert to data URL
    """
    # 1) Existing url (preferred)
    url = (img.get("url") or "").strip()
    if url and (url.startswith("http://") or url.startswith("https://") or url.startswith("data:")):
        return url

    # 2) OSS path -> signed URL
    p = (img.get("path") or "").strip()
    if p.startswith("oss://"):
        from app.core.storage.oss_client import parse_oss_uri, sign_get_url
        bucket, key = parse_oss_uri(p)
        # Keep TTL modest; adjust if your model fetch is slow
        return sign_get_url(key=key, bucket=bucket, expires=600)

    # 3) Local file -> data URL
    abs_path = _resolve_asset_path(p)
    if not abs_path or not os.path.exists(abs_path):
        raise FileNotFoundError(f"Local image not found: {abs_path}")

    mime = img.get("mime") or "image/jpeg"
    return _to_data_url(abs_path, mime)


def _to_data_url(path: str, mime: str) -> str:
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("utf-8")
    return f"data:{mime};base64,{b64}"


def _truncate_text(s: str, limit: int) -> str:
    """English: Truncate long text for prompt hygiene."""
    s = (s or "").strip()
    if not s:
        return ""
    if len(s) <= limit:
        return s
    return s[: max(0, limit - 3)] + "..."


def _build_image_evidence_card(img: Dict[str, Any]) -> str:
    """English: Build a compact, structured card for an image, to help VLM ground references."""
    aid = (img.get("asset_id") or "").strip() or "unknown"
    caption = _truncate_text(str(img.get("caption") or ""), 400)

    lines = [f"Image: [img:{aid}]"]

    relation_types = [str(x) for x in (img.get("relation_types") or []) if str(x or "").strip()]
    relation_names = [str(x) for x in (img.get("relation_person_names") or []) if str(x or "").strip()]
    relation_person_ids = [str(x) for x in (img.get("relation_person_ids") or []) if str(x or "").strip()]
    asset_person_ids = [str(x) for x in (img.get("asset_person_ids") or []) if str(x or "").strip()]

    if relation_types and (relation_names or relation_person_ids or asset_person_ids):
        # English: Do not expose raw person ids to the VLM. They are retrieval-only IDs;
        # if placed in the prompt, the model may copy them into the user-facing answer.
        person_text = ", ".join(relation_names) if relation_names else "the resolved relationship target person(s)"
        lines.append(
            "RelationHint: This image was retrieved with relationship-aware matching. "
            f"The relation term(s) in the user's query are {', '.join(relation_types)}, "
            f"resolved to {person_text}. "
            "Interpret the user's relation word as that concrete person, not as a generic visual category. "
            "Do not mention internal person ids in the final answer."
        )

    if caption:
        lines.append(f"Caption: {caption}")
    else:
        lines.append("Caption: (none)")

    captured_at = _truncate_text(str(img.get("captured_at") or ""), 64)
    if captured_at:
        lines.append(f"CapturedAt: {captured_at}")

    # Final reminder for the model
    lines.append(
        "Note: The caption/card may be incomplete or user-provided. If it conflicts with the image, trust the image."
    )
    return "\n".join(lines) + "\n"


@dataclass
class OpenAICompatVLMProvider:
    api_key: str
    base_url: str
    model: str
    timeout_s: int = 60
    temperature: float = 0.2
    max_tokens: int = 800

    def chat_mm(
            self,
            *,
            system: str,
            user: str,
            context_chunks: List[Dict[str, Any]],
            images: List[Dict[str, Any]],
    ) -> str:
        # Build evidence text
        context_text = "\n\n".join(
            [f"[{c.get('chunk_id', '?')}] {c.get('text', '')}" for c in context_chunks]
        )

        instr = (
            "Answer using ONLY the provided evidence.\n"
            "CITATIONS ARE REQUIRED (STRICT):\n"
            "- Cite text evidence using the exact chunk id token in square brackets, e.g. [doc-file-xxx::c0001].\n"
            "- When you use an image as evidence, include an inline token [img:ASSET_ID] where you refer to it.\n"
            "- Every bullet/paragraph with factual claims MUST end with at least one citation token.\n"
            "- Never invent IDs; only use IDs you see in the evidence list/cards.\n"
            "You will see an image card (caption/time/place/etc.) before each image. "
            "Treat it as supplemental; if it conflicts with the image, trust the image.\n"
            "If evidence is insufficient, say so.\n"
        )

        user_text = (
            f"{instr}\n"
            f"Question:\n{user}\n\n"
            f"Text evidence:\n{context_text}\n"
        )

        # Build multimodal content: text + image blocks
        content: List[Dict[str, Any]] = [{"type": "text", "text": user_text}]

        max_images = int(getattr(settings, "vlm_image_max", 3))
        for img in images[:max_images]:  # keep it small for latency/cost
            # English: Provide a structured image card (caption/time/place/etc.) right before the image.
            content.append({"type": "text", "text": _build_image_evidence_card(img)})
            img_url = _resolve_image_url(img)
            content.append({"type": "image_url", "image_url": {"url": img_url}})

        from openai import OpenAI
        client = OpenAI(api_key=self.api_key, base_url=self.base_url)

        resp = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": content},
            ],
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            timeout=self.timeout_s,
        )
        return resp.choices[0].message.content or ""

    def chat_mm_detailed(
            self,
            *,
            system: str,
            user: str,
            context_chunks: List[Dict[str, Any]],
            images: List[Dict[str, Any]],
            include_reasoning: bool = False,
    ) -> Dict[str, Any]:
        context_text = "\n\n".join(
            [f"[{c.get('chunk_id', '?')}] {c.get('text', '')}" for c in context_chunks]
        )

        instr = (
            "Answer using ONLY the provided evidence.\n"
            "CITATIONS ARE REQUIRED (STRICT):\n"
            "- Cite text evidence using the exact chunk id token in square brackets, e.g. [doc-file-xxx::c0001].\n"
            "- When you use an image as evidence, include an inline token [img:ASSET_ID] where you refer to it.\n"
            "- Every bullet/paragraph with factual claims MUST end with at least one citation token.\n"
            "- Never invent IDs; only use IDs you see in the evidence list/cards.\n"
            "You will see an image card (caption/time/place/etc.) before each image. "
            "Treat it as supplemental; if it conflicts with the image, trust the image.\n"
            "If evidence is insufficient, say so.\n"
        )

        user_text = (
            f"{instr}\n"
            f"Question:\n{user}\n\n"
            f"Text evidence:\n{context_text}\n"
        )

        content: List[Dict[str, Any]] = [{"type": "text", "text": user_text}]

        max_images = int(getattr(settings, "vlm_image_max", 3))
        for img in images[:max_images]:
            content.append({"type": "text", "text": _build_image_evidence_card(img)})
            img_url = _resolve_image_url(img)
            content.append({"type": "image_url", "image_url": {"url": img_url}})

        from openai import OpenAI
        client = OpenAI(api_key=self.api_key, base_url=self.base_url)

        resp = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": content},
            ],
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            timeout=self.timeout_s,
        )
        msg = resp.choices[0].message
        return {
            "answer": _extract_message_content(msg),
            "reasoning": _extract_message_reasoning(msg) if include_reasoning else None,
        }

    def chat_mm_stream(
            self,
            *,
            system: str,
            user: str,
            context_chunks: List[Dict[str, Any]],
            images: List[Dict[str, Any]],
    ):
        context_text = "\n\n".join(
            [f"[{c.get('chunk_id', '?')}] {c.get('text', '')}" for c in context_chunks]
        )

        instr = (
            "Answer using ONLY the provided evidence.\n"
            "CITATIONS ARE REQUIRED (STRICT):\n"
            "- Cite text evidence using the exact chunk id token in square brackets, e.g. [doc-file-xxx::c0001].\n"
            "- When you use an image as evidence, include an inline token [img:ASSET_ID] where you refer to it.\n"
            "- Every bullet/paragraph with factual claims MUST end with at least one citation token.\n"
            "- Never invent IDs; only use IDs you see in the evidence list/cards.\n"
            "You will see an image card (caption/time/place/etc.) before each image. "
            "Treat it as supplemental; if it conflicts with the image, trust the image.\n"
            "If evidence is insufficient, say so.\n"
        )

        user_text = (
            f"{instr}\n"
            f"Question:\n{user}\n\n"
            f"Text evidence:\n{context_text}\n"
        )

        content: List[Dict[str, Any]] = [{"type": "text", "text": user_text}]
        max_images = int(getattr(settings, "vlm_image_max", 3))
        for img in images[:max_images]:
            # English: Provide a structured image card (caption/time/place/etc.) right before the image.
            content.append({"type": "text", "text": _build_image_evidence_card(img)})
            img_url = _resolve_image_url(img)
            content.append({"type": "image_url", "image_url": {"url": img_url}})

        from openai import OpenAI
        client = OpenAI(api_key=self.api_key, base_url=self.base_url)

        stream = None
        try:
            # Some gateways support stream_options; keep a safe fallback.
            try:
                stream = client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": content},
                    ],
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                    timeout=self.timeout_s,
                    stream=True,
                    stream_options={"include_usage": True},
                )
            except Exception:
                stream = client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": content},
                    ],
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                    timeout=self.timeout_s,
                    stream=True,
                )

            for chunk in stream:
                if getattr(chunk, "choices", None):
                    delta = chunk.choices[0].delta
                    content_piece = _extract_delta_text(delta)
                    if content_piece:
                        yield {"type": "delta", "content": content_piece}

                usage = getattr(chunk, "usage", None)
                if usage:
                    from contextlib import suppress
                    with suppress(Exception):
                        yield {
                            "type": "usage",
                            "usage": {
                                "prompt_tokens": getattr(usage, "prompt_tokens", None),
                                "completion_tokens": getattr(usage, "completion_tokens", None),
                                "total_tokens": getattr(usage, "total_tokens", None),
                            },
                        }

        except GeneratorExit:
            if stream is not None:
                close_fn = getattr(stream, "close", None)
                if callable(close_fn):
                    from contextlib import suppress
                    with suppress(Exception):
                        close_fn()
            raise

        except (BrokenPipeError, ConnectionResetError):
            if stream is not None:
                close_fn = getattr(stream, "close", None)
                if callable(close_fn):
                    from contextlib import suppress
                    with suppress(Exception):
                        close_fn()
            return

        except Exception:
            raise



    def chat_mm_stream_detailed(
            self,
            *,
            system: str,
            user: str,
            context_chunks: List[Dict[str, Any]],
            images: List[Dict[str, Any]],
            include_reasoning: bool = False,
    ) -> Iterable[Dict[str, Any]]:
        context_text = "\n\n".join(
            [f"[{c.get('chunk_id', '?')}] {c.get('text', '')}" for c in context_chunks]
        )

        instr = (
            "Answer using ONLY the provided evidence.\n"
            "CITATIONS ARE REQUIRED (STRICT):\n"
            "- Cite text evidence using the exact chunk id token in square brackets, e.g. [doc-file-xxx::c0001].\n"
            "- When you use an image as evidence, include an inline token [img:ASSET_ID] where you refer to it.\n"
            "- Every bullet/paragraph with factual claims MUST end with at least one citation token.\n"
            "- Never invent IDs; only use IDs you see in the evidence list/cards.\n"
            "You will see an image card (caption/time/place/etc.) before each image. "
            "Treat it as supplemental; if it conflicts with the image, trust the image.\n"
            "If evidence is insufficient, say so.\n"
        )

        user_text = (
            f"{instr}\n"
            f"Question:\n{user}\n\n"
            f"Text evidence:\n{context_text}\n"
        )

        content: List[Dict[str, Any]] = [{"type": "text", "text": user_text}]
        max_images = int(getattr(settings, "vlm_image_max", 3))
        for img in images[:max_images]:
            content.append({"type": "text", "text": _build_image_evidence_card(img)})
            img_url = _resolve_image_url(img)
            content.append({"type": "image_url", "image_url": {"url": img_url}})

        from openai import OpenAI
        client = OpenAI(api_key=self.api_key, base_url=self.base_url)

        stream = None
        try:
            try:
                stream = client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": content},
                    ],
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                    timeout=self.timeout_s,
                    stream=True,
                    stream_options={"include_usage": True},
                )
            except Exception:
                stream = client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": content},
                    ],
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                    timeout=self.timeout_s,
                    stream=True,
                )

            for chunk in stream:
                if getattr(chunk, "choices", None):
                    delta = chunk.choices[0].delta
                    if include_reasoning:
                        reasoning_piece = _extract_reasoning_text(delta)
                        if reasoning_piece:
                            yield {"type": "reasoning", "content": reasoning_piece}

                    content_piece = _extract_delta_text(delta)
                    if content_piece:
                        yield {"type": "delta", "content": content_piece}

                usage = getattr(chunk, "usage", None)
                if usage:
                    with suppress(Exception):
                        yield {
                            "type": "usage",
                            "usage": {
                                "prompt_tokens": getattr(usage, "prompt_tokens", None),
                                "completion_tokens": getattr(usage, "completion_tokens", None),
                                "total_tokens": getattr(usage, "total_tokens", None),
                            },
                        }

        except GeneratorExit:
            if stream is not None:
                close_fn = getattr(stream, "close", None)
                if callable(close_fn):
                    with suppress(Exception):
                        close_fn()
            raise

        except (BrokenPipeError, ConnectionResetError):
            if stream is not None:
                close_fn = getattr(stream, "close", None)
                if callable(close_fn):
                    with suppress(Exception):
                        close_fn()
            return

        except Exception:
            raise

def get_vlm_provider() -> VLMProvider | None:
    if settings.vlm_provider in ("off", "", None):
        return None
    if settings.vlm_provider == "openai_compat":
        if not settings.vlm_api_key or not settings.vlm_base_url or not settings.vlm_model:
            raise ValueError("VLM config missing: vlm_api_key/vlm_base_url/vlm_model")
        return OpenAICompatVLMProvider(
            api_key=settings.vlm_api_key,
            base_url=settings.vlm_base_url,
            model=settings.vlm_model,
            timeout_s=settings.timeout_s,
            temperature=settings.temperature,
            max_tokens=settings.max_tokens,
        )
    raise ValueError(f"Unsupported vlm_provider: {settings.vlm_provider}")
