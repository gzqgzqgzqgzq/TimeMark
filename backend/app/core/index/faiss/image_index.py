# app/core/index/image_index.py
import os
import threading

from app.core.config import settings
from app.core.vectorstores.faiss_store import FaissIndex

_image_index: FaissIndex | None = None
_lock = threading.Lock()

def get_image_index() -> FaissIndex:
    """
    English: Process-level singleton FAISS index for images.
    Rebuild will replace the on-disk index, so we also provide reset_image_index_cache().
    """
    global _image_index

    if _image_index is None:
        with _lock:
            if _image_index is None:
                index_path = settings.image_faiss_index_path
                os.makedirs(os.path.dirname(index_path) or ".", exist_ok=True)

                _image_index = FaissIndex(dim=settings.mm_embed_dimensions, index_path=index_path)
                _image_index.load_or_create()

    # Safety: dim mismatch should fail fast
    if _image_index.dim != settings.mm_embed_dimensions:
        raise ValueError(
            f"Image index dim mismatch: index.dim={_image_index.dim}, expected={settings.mm_embed_dimensions}"
        )

    return _image_index


def reset_image_index_cache() -> None:
    """
    English: Drop the in-memory singleton so next get_image_index() reloads from disk.
    """
    global _image_index
    with _lock:
        _image_index = None
