# app/core/providers/mm_embeddings.py
from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from typing import List, Protocol, Optional, Dict, Any, Tuple
import base64
import requests

from PIL import Image
import numpy as np

from app.core.config import settings

# DashScope limits (documented):
# - Base64 Data URI item size limit: 10 MiB (after Base64 encoding)
# - Image URL item size limit: 10 MiB (file size)
DASHSCOPE_DATA_URI_MAX_BYTES = 10 * 1024 * 1024
DASHSCOPE_IMAGE_URL_MAX_BYTES = 10 * 1024 * 1024


def l2_normalize(vec: List[float]) -> List[float]:
    """L2-normalize a vector for cosine-style retrieval with inner product indices."""
    a = np.asarray(vec, dtype=np.float32)
    n = float(np.linalg.norm(a))
    if n <= 1e-12:
        return a.tolist()
    return (a / n).tolist()


def _estimate_base64_len(n_bytes: int) -> int:
    """Return the length of Base64-encoded string (bytes/chars) for `n_bytes` raw bytes."""
    # Base64 expands by ~4/3, padded to multiples of 4.
    return 4 * ((n_bytes + 2) // 3)


def _estimate_data_uri_len(n_bytes: int, mime: str) -> int:
    prefix_len = len(f"data:{mime};base64,")
    return prefix_len + _estimate_base64_len(n_bytes)


def _make_data_uri(data: bytes, mime: str) -> str:
    b64 = base64.b64encode(data).decode("utf-8")
    return f"data:{mime};base64,{b64}"


def _shrink_image_for_data_uri(
    *,
    raw: bytes,
    target_mime: str = "image/jpeg",
    max_data_uri_bytes: int = DASHSCOPE_DATA_URI_MAX_BYTES,
    max_attempts: int = 40,
) -> Tuple[bytes, str, Dict[str, Any]]:
    """Shrink/re-encode image bytes so its Base64 data-uri fits `max_data_uri_bytes`.

    Strategy:
    - Decode with Pillow.
    - Convert to RGB.
    - Try a grid of (max_side, quality) pairs until the encoded bytes fit.

    Returns (bytes, mime, meta).
    """
    meta: Dict[str, Any] = {
        "action": "shrink_jpeg",
        "orig_bytes": len(raw),
        "final_bytes": None,
        "attempts": 0,
        "final_max_side": None,
        "final_quality": None,
    }

    try:
        img = Image.open(BytesIO(raw))
        img.load()
    except Exception as e:
        raise ValueError(f"Invalid image bytes: {e}")

    # Normalize mode (also drops alpha); this is fine for embeddings.
    img = img.convert("RGB")

    w, h = img.size
    orig_max_side = max(w, h)

    # Reasonable downscale ladder.
    side_candidates = []
    for s in [orig_max_side, 4096, 3072, 2560, 2048, 1600, 1280, 1024, 800, 640]:
        s = int(s)
        if s <= 0:
            continue
        if s > orig_max_side:
            continue
        if s < 320:
            continue
        if s not in side_candidates:
            side_candidates.append(s)

    if not side_candidates:
        side_candidates = [orig_max_side]

    quality_candidates = [90, 85, 80, 75, 70, 65, 60, 55, 50, 45, 40, 35]

    def fits(candidate_bytes: bytes) -> bool:
        # We always use image/jpeg here.
        return _estimate_data_uri_len(len(candidate_bytes), target_mime) <= max_data_uri_bytes

    attempts = 0
    for max_side in side_candidates:
        # Resize if needed.
        if max_side < orig_max_side:
            scale = max_side / float(orig_max_side)
            nw = max(1, int(round(w * scale)))
            nh = max(1, int(round(h * scale)))
            resized = img.resize((nw, nh), resample=Image.LANCZOS)
        else:
            resized = img

        for q in quality_candidates:
            out = BytesIO()
            resized.save(
                out,
                format="JPEG",
                quality=int(q),
                optimize=True,
                progressive=True,
            )
            b = out.getvalue()
            attempts += 1
            if fits(b):
                meta["attempts"] = attempts
                meta["final_bytes"] = len(b)
                meta["final_max_side"] = int(max_side)
                meta["final_quality"] = int(q)
                return b, target_mime, meta

            if attempts >= max_attempts:
                break
        if attempts >= max_attempts:
            break

    # If we reached here, we failed to fit under the limit.
    meta["attempts"] = attempts
    raise ValueError(
        "Image too large to fit DashScope data-uri limit after shrinking. "
        f"orig_bytes={len(raw)} max_data_uri_bytes={max_data_uri_bytes} attempts={attempts}"
    )


def prepare_dashscope_image_input(
    *,
    data: bytes,
    mime: str,
    url: Optional[str] = None,
    prefer_url_if_possible: bool = True,
) -> Tuple[str, Dict[str, Any]]:
    """Prepare an image input value for DashScope multimodal embedding.

    DashScope supports:
      - Public URL (recommended when Base64 would exceed limit)
      - Base64 Data URI (subject to 10MiB limit per item)

    Returns (image_value, meta).
    """
    meta: Dict[str, Any] = {
        "mode": None,
        "action": None,
        "orig_mime": mime,
        "final_mime": None,
        "orig_bytes": len(data),
        "final_bytes": None,
        "url_used": False,
        "shrunk": False,
    }

    # 1) Prefer URL when it avoids Base64 explosion AND the raw file is within the URL limit.
    if prefer_url_if_possible and url and len(data) <= DASHSCOPE_IMAGE_URL_MAX_BYTES:
        if _estimate_data_uri_len(len(data), mime) > DASHSCOPE_DATA_URI_MAX_BYTES:
            meta.update({
                "mode": "url",
                "action": "use_url_to_avoid_base64_limit",
                "final_mime": mime,
                "final_bytes": len(data),
                "url_used": True,
            })
            return url, meta

    # 2) Use Base64 Data URI directly if it fits.
    if _estimate_data_uri_len(len(data), mime) <= DASHSCOPE_DATA_URI_MAX_BYTES:
        meta.update({
            "mode": "data_uri",
            "action": "raw_data_uri",
            "final_mime": mime,
            "final_bytes": len(data),
        })
        return _make_data_uri(data, mime), meta

    # 3) Otherwise, shrink/re-encode to JPEG until it fits as a data-uri.
    shrunk_bytes, shrunk_mime, shrink_meta = _shrink_image_for_data_uri(raw=data)
    meta.update({
        "mode": "data_uri",
        "action": shrink_meta.get("action", "shrink_jpeg"),
        "final_mime": shrunk_mime,
        "final_bytes": len(shrunk_bytes),
        "shrunk": True,
        "shrink_details": shrink_meta,
    })
    return _make_data_uri(shrunk_bytes, shrunk_mime), meta


class MultiModalEmbeddingProvider(Protocol):
    @property
    def dim(self) -> int: ...

    def embed_text(self, text: str) -> List[float]: ...

    # `image` can be a public URL or Base64 Data URI.
    def embed_image(self, image: str) -> List[float]: ...

    # Batch embedding for multiple images (recommended for rebuild/indexing).
    def embed_images(self, images: List[str]) -> List[List[float]]: ...

    # Backward compatible helper (bytes -> image value -> embed).
    def embed_image_bytes(self, data: bytes, mime: str) -> List[float]: ...


@dataclass
class DashScopeMultiModalEmbeddingProvider:
    api_key: str
    endpoint: str
    model: str
    _dim: int = 1024
    timeout_s: int = 60

    @property
    def dim(self) -> int:
        return self._dim

    def _post_embeddings(self, contents: List[Dict[str, Any]]) -> List[List[float]]:
        """Return embeddings for each element in `contents` (same order)."""
        payload: Dict[str, Any] = {
            "model": self.model,
            "input": {"contents": contents},
            "parameters": {"dimension": self._dim},
        }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        r = requests.post(self.endpoint, headers=headers, json=payload, timeout=self.timeout_s)
        if r.status_code >= 400:
            raise ValueError(f"DashScope MM embed HTTP {r.status_code}: {r.text}")

        data = r.json()
        items = data.get("output", {}).get("embeddings", [])
        if not items:
            raise ValueError(f"DashScope MM embed response missing embeddings: {data}")

        # Ensure stable ordering by `index`.
        items_sorted = sorted(items, key=lambda x: int(x.get("index", 0)))
        embs: List[List[float]] = []
        for it in items_sorted:
            emb = it.get("embedding")
            if not emb:
                raise ValueError(f"DashScope MM embed response missing embedding item: {data}")
            if len(emb) != self._dim:
                raise ValueError(f"Embedding dim mismatch: got {len(emb)}, expected {self._dim}")
            embs.append(emb)

        # Some models might return extra items; for our usage, enforce length match.
        if len(embs) != len(contents):
            raise ValueError(f"Embedding count mismatch: got {len(embs)}, expected {len(contents)}")
        return embs

    def _post_one(self, contents: List[Dict[str, Any]]) -> List[float]:
        return self._post_embeddings(contents)[0]

    def embed_text(self, text: str) -> List[float]:
        return self._post_one([{"text": text}])

    def embed_image(self, image: str) -> List[float]:
        return self._post_one([{"image": image}])

    def embed_images(self, images: List[str]) -> List[List[float]]:
        return self._post_embeddings([{"image": img} for img in images])

    def embed_image_bytes(self, data: bytes, mime: str) -> List[float]:
        image_value, _meta = prepare_dashscope_image_input(data=data, mime=mime)
        return self.embed_image(image_value)


def get_mm_embedding_provider() -> Optional[MultiModalEmbeddingProvider]:
    if settings.mm_embed_provider in ("off", "", None):
        return None

    if settings.mm_embed_provider == "local":
        from app.core.providers.local import LocalColors

        return LocalColors(settings.mm_embed_dimensions)

    if settings.mm_embed_provider == "dashscope_mm":
        if not settings.mm_embed_api_key:
            raise ValueError("MM embedding config missing: mm_embed_api_key")
        return DashScopeMultiModalEmbeddingProvider(
            api_key=settings.mm_embed_api_key,
            endpoint=settings.mm_embed_endpoint,
            model=settings.mm_embed_model,
            _dim=settings.mm_embed_dimensions,
            timeout_s=settings.timeout_s,
        )

    raise ValueError(f"Unsupported mm_embed_provider: {settings.mm_embed_provider}")


# -------------------------------
# Compatibility wrappers (IMPORTANT)
# These are what your scripts can import directly.
# -------------------------------

def embed_mm_text(text: str) -> List[float]:
    p = get_mm_embedding_provider()
    if p is None:
        raise ValueError("MM embedding provider is OFF; set MM_EMBED_PROVIDER=dashscope_mm")
    return l2_normalize(p.embed_text(text))


def embed_mm_image_bytes(data: bytes, mime: str) -> List[float]:
    """Backward compatible: embed from local bytes."""
    p = get_mm_embedding_provider()
    if p is None:
        raise ValueError("MM embedding provider is OFF; set MM_EMBED_PROVIDER=dashscope_mm")
    return l2_normalize(p.embed_image_bytes(data, mime))


def embed_mm_image_values(images: List[str]) -> List[List[float]]:
    """Batch embed prepared image values (URL or data-uri)."""
    p = get_mm_embedding_provider()
    if p is None:
        raise ValueError("MM embedding provider is OFF; set MM_EMBED_PROVIDER=dashscope_mm")
    vecs = p.embed_images(images)
    return [l2_normalize(v) for v in vecs]
