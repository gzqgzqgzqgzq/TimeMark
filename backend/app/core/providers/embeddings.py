from __future__ import annotations
from dataclasses import dataclass
from typing import List, Protocol
import numpy as np
import hashlib

from app.core.config import settings


class EmbeddingProvider(Protocol):
    def embed_documents(self, texts: List[str]) -> List[List[float]]: ...
    def embed_query(self, text: str) -> List[float]: ...
    @property
    def dim(self) -> int: ...


def l2_normalize(vec: List[float]) -> List[float]:
    """L2-normalize a vector for cosine-style retrieval with inner product indices."""
    a = np.asarray(vec, dtype=np.float32)
    n = float(np.linalg.norm(a))
    if n <= 1e-12:
        return a.tolist()
    return (a / n).tolist()


@dataclass
class FakeEmbeddingProvider:
    _dim: int = 384

    @property
    def dim(self) -> int:
        return self._dim

    def _hash_to_vec(self, text: str) -> List[float]:
        h = hashlib.sha256(text.encode("utf-8", errors="ignore")).digest()
        seed = int.from_bytes(h[:8], "little", signed=False)
        rng = np.random.default_rng(seed)
        v = rng.standard_normal(self._dim).astype(np.float32)
        # keep consistent with real provider: always L2 normalize
        v = v / (np.linalg.norm(v) + 1e-8)
        return v.tolist()

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return [self._hash_to_vec(t) for t in texts]

    def embed_query(self, text: str) -> List[float]:
        return self._hash_to_vec(text)


@dataclass
class OpenAICompatEmbeddingProvider:
    api_key: str
    base_url: str
    model: str
    _dim: int = 1024
    timeout_s: int = 60

    @property
    def dim(self) -> int:
        return self._dim

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        from openai import OpenAI

        client = OpenAI(api_key=self.api_key, base_url=self.base_url)

        # English: some OpenAI-compatible providers cap embedding batch size (e.g., <= 10).
        max_batch = 10

        vectors: List[List[float]] = []
        for start in range(0, len(texts), max_batch):
            batch = texts[start:start + max_batch]
            resp = client.embeddings.create(
                model=self.model,
                input=batch,
                timeout=self.timeout_s,
            )

            batch_vecs = [d.embedding for d in resp.data]

            # Fail fast on mixed dims to avoid corrupting FAISS index
            if batch_vecs:
                got_dim = len(batch_vecs[0])
                if got_dim != self._dim:
                    raise ValueError(f"Embedding dim mismatch: got {got_dim}, expected {self._dim}")

            # IMPORTANT: normalize for cosine similarity if using IndexFlatIP
            batch_vecs = [l2_normalize(v) for v in batch_vecs]
            vectors.extend(batch_vecs)

        return vectors

    def embed_query(self, text: str) -> List[float]:
        # embed_documents already normalizes
        return self.embed_documents([text])[0]


def get_embedding_provider() -> EmbeddingProvider:
    if settings.embed_provider == "local":
        from app.core.providers.local import LocalText

        return LocalText(settings.embed_dimensions)

    if settings.embed_provider == "fake":
        return FakeEmbeddingProvider(_dim=settings.embed_dimensions or 384)

    if settings.embed_provider == "openai_compat":
        if not settings.embed_api_key or not settings.embed_base_url or not settings.embed_model:
            raise ValueError("Embedding config missing: embed_api_key/embed_base_url/embed_model")
        return OpenAICompatEmbeddingProvider(
            api_key=settings.embed_api_key,
            base_url=settings.embed_base_url,
            model=settings.embed_model,
            _dim=settings.embed_dimensions,
            timeout_s=settings.timeout_s,
        )

    raise ValueError(f"Unsupported embed_provider: {settings.embed_provider}")
