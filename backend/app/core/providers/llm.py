from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol, List, Dict, Any, Iterable, Optional
from contextlib import suppress

from app.core.config import settings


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

class ChatProvider(Protocol):
    def chat(self, *, system: str, user: str, context_chunks: List[Dict[str, Any]]) -> str: ...
    def chat_stream(self, *, system: str, user: str, context_chunks: List[Dict[str, Any]]) -> Iterable[Dict[str, Any]]: ...
    def chat_detailed(
        self,
        *,
        system: str,
        user: str,
        context_chunks: List[Dict[str, Any]],
        include_reasoning: bool = False,
    ) -> Dict[str, Any]: ...
    def chat_stream_detailed(
        self,
        *,
        system: str,
        user: str,
        context_chunks: List[Dict[str, Any]],
        include_reasoning: bool = False,
    ) -> Iterable[Dict[str, Any]]: ...

@dataclass
class MockChatProvider:
    def chat(self, *, system: str, user: str, context_chunks: List[Dict[str, Any]]) -> str:
        # Present the retrieved text verbatim. Never claim a model generated an answer.
        excerpts = [
            f"[{c['chunk_id']}] {c['text']}"
            for c in context_chunks[:3] if c.get("text") and c.get("chunk_id")
        ]
        return "\n\n".join(["Offline preview · Retrieved excerpts", *excerpts])

    def chat_stream(self, *, system: str, user: str, context_chunks: List[Dict[str, Any]]) -> Iterable[Dict[str, Any]]:
        yield {"type": "delta", "content": self.chat(system=system, user=user, context_chunks=context_chunks)}

    def chat_detailed(
        self,
        *,
        system: str,
        user: str,
        context_chunks: List[Dict[str, Any]],
        include_reasoning: bool = False,
    ) -> Dict[str, Any]:
        return {"answer": self.chat(system=system, user=user, context_chunks=context_chunks), "reasoning": None}

    def chat_stream_detailed(
        self,
        *,
        system: str,
        user: str,
        context_chunks: List[Dict[str, Any]],
        include_reasoning: bool = False,
    ) -> Iterable[Dict[str, Any]]:
        yield from self.chat_stream(system=system, user=user, context_chunks=context_chunks)

@dataclass
class OpenAICompatChatProvider:
    api_key: str
    base_url: str
    model: str
    timeout_s: int = 60
    temperature: float = 0.2
    max_tokens: int = 800

    def chat(self, *, system: str, user: str, context_chunks: List[Dict[str, Any]]) -> str:
        # Build grounded prompt with citations
        context_text = "\n\n".join(
            [f"[{c.get('chunk_id','?')}] (doc={c.get('document_id','')}) {c.get('text','')}" for c in context_chunks]
        )
        final_user = (
            f"Question:\n{user}\n\n"
            "Evidence (STRICT):\n"
            "- Use ONLY this evidence.\n"
            "- Cite chunk ids in square brackets EXACTLY as shown, e.g. [doc-id::c0001].\n"
            "- Every bullet/paragraph with factual claims MUST end with at least one citation token.\n"
            f"\n{context_text}"
        )

        # Lazy import to keep minimal deps if not used
        from openai import OpenAI
        client = OpenAI(api_key=self.api_key, base_url=self.base_url)

        resp = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": final_user},
            ],
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            timeout=self.timeout_s,
        )
        return resp.choices[0].message.content or ""

    def chat_detailed(
        self,
        *,
        system: str,
        user: str,
        context_chunks: List[Dict[str, Any]],
        include_reasoning: bool = False,
    ) -> Dict[str, Any]:
        # Build grounded prompt with citations
        context_text = "\n\n".join(
            [f"[{c.get('chunk_id','?')}] (doc={c.get('document_id','')}) {c.get('text','')}" for c in context_chunks]
        )
        final_user = (
            f"Question:\n{user}\n\n"
            "Evidence (STRICT):\n"
            "- Use ONLY this evidence.\n"
            "- Cite chunk ids in square brackets EXACTLY as shown, e.g. [doc-id::c0001].\n"
            "- Every bullet/paragraph with factual claims MUST end with at least one citation token.\n"
            f"\n{context_text}"
        )

        from openai import OpenAI
        client = OpenAI(api_key=self.api_key, base_url=self.base_url)

        resp = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": final_user},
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

    def chat_stream(
        self,
        *,
        system: str,
        user: str,
        context_chunks: List[Dict[str, Any]],
    ) -> Iterable[Dict[str, Any]]:
        # Build grounded prompt with citations
        context_text = "\n\n".join(
            [f"[{c.get('chunk_id','?')}] (doc={c.get('document_id','')}) {c.get('text','')}" for c in context_chunks]
        )
        final_user = (
            f"Question:\n{user}\n\n"
            "Evidence (STRICT):\n"
            "- Use ONLY this evidence.\n"
            "- Cite chunk ids in square brackets EXACTLY as shown, e.g. [doc-id::c0001].\n"
            "- Every bullet/paragraph with factual claims MUST end with at least one citation token.\n"
            f"\n{context_text}"
        )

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
                        {"role": "user", "content": final_user},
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
                        {"role": "user", "content": final_user},
                    ],
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                    timeout=self.timeout_s,
                    stream=True,
                )

            # Iterate stream chunks
            for chunk in stream:
                # Token delta
                if getattr(chunk, "choices", None):
                    delta = chunk.choices[0].delta
                    content = _extract_delta_text(delta)
                    if content:
                        yield {"type": "delta", "content": content}

                # Usage (if provider supports it)
                usage = getattr(chunk, "usage", None)
                if usage:
                    # Some providers return a pydantic-ish object, some a dict-like
                    # Keep your original explicit fields for compatibility with frontend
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
            # Client cancelled / downstream closed generator. Close upstream stream if possible.
            if stream is not None:
                close_fn = getattr(stream, "close", None)
                if callable(close_fn):
                    with suppress(Exception):
                        close_fn()
            raise

        except (BrokenPipeError, ConnectionResetError):
            # Client disconnected abruptly; stop silently.
            if stream is not None:
                close_fn = getattr(stream, "close", None)
                if callable(close_fn):
                    with suppress(Exception):
                        close_fn()
            return

        except Exception:
            # Let caller decide how to surface errors (routes.py will send SSE error event)
            raise


    def chat_stream_detailed(
        self,
        *,
        system: str,
        user: str,
        context_chunks: List[Dict[str, Any]],
        include_reasoning: bool = False,
    ) -> Iterable[Dict[str, Any]]:
        # Build grounded prompt with citations
        context_text = "\n\n".join(
            [f"[{c.get('chunk_id','?')}] (doc={c.get('document_id','')}) {c.get('text','')}" for c in context_chunks]
        )
        final_user = (
            f"Question:\n{user}\n\n"
            "Evidence (STRICT):\n"
            "- Use ONLY this evidence.\n"
            "- Cite chunk ids in square brackets EXACTLY as shown, e.g. [doc-id::c0001].\n"
            "- Every bullet/paragraph with factual claims MUST end with at least one citation token.\n"
            f"\n{context_text}"
        )

        from openai import OpenAI
        client = OpenAI(api_key=self.api_key, base_url=self.base_url)

        stream = None
        try:
            try:
                stream = client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": final_user},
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
                        {"role": "user", "content": final_user},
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
                        reasoning = _extract_reasoning_text(delta)
                        if reasoning:
                            yield {"type": "reasoning", "content": reasoning}

                    content = _extract_delta_text(delta)
                    if content:
                        yield {"type": "delta", "content": content}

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

def get_chat_provider() -> ChatProvider:
    if settings.llm_provider == "mock":
        return MockChatProvider()

    if settings.llm_provider == "openai_compat":
        if not settings.llm_api_key or not settings.llm_base_url or not settings.chat_model:
            raise ValueError("LLM config missing: llm_api_key/llm_base_url/chat_model")
        return OpenAICompatChatProvider(
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
            model=settings.chat_model,
            timeout_s=settings.timeout_s,
            temperature=settings.temperature,
            max_tokens=settings.max_tokens,
        )

    raise ValueError(f"Unsupported llm_provider: {settings.llm_provider}")

def get_chat_provider_for_model(*, model: str, timeout_s: int | None = None) -> ChatProvider:
    """
    English:
    Build a chat provider using the same provider backend, but with an explicit model name.
    This is used for meta-rag small model calls (classifier/rewrite/verifier).
    """
    if settings.llm_provider == "mock":
        return MockChatProvider()

    if settings.llm_provider == "openai_compat":
        if not settings.llm_api_key or not settings.llm_base_url:
            raise ValueError("LLM config missing: llm_api_key/llm_base_url")

        return OpenAICompatChatProvider(
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
            model=model,
            timeout_s=int(timeout_s or settings.timeout_s),
            temperature=settings.temperature,
            max_tokens=settings.max_tokens,
        )

    raise ValueError(f"Unsupported llm_provider: {settings.llm_provider}")

def get_small_chat_provider(*, purpose: str) -> ChatProvider:
    """
    English:
    purpose in {"classifier","rewrite","verifier"}.
    Fallback order:
      purpose_model -> meta_rag_small_model -> chat_model
    """
    model: str | None = None

    if purpose == "classifier":
        model = settings.meta_rag_classifier_model
    elif purpose == "rewrite":
        model = settings.meta_rag_rewrite_model
    elif purpose == "verifier":
        model = settings.meta_rag_verifier_model

    model = model or settings.meta_rag_small_model or settings.chat_model
    if not model:
        raise ValueError("No model configured for small provider")

    timeout_s = int(getattr(settings, "meta_rag_small_timeout_sec", 10))
    return get_chat_provider_for_model(model=model, timeout_s=timeout_s)