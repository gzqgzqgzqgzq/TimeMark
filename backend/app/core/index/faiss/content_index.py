# app/core/index/content_index.py
import os
import threading
from app.core.vectorstores.faiss_store import FaissIndex
from app.core.config import settings

_content_index: FaissIndex | None = None
_lock = threading.Lock()

def get_content_index(dim: int) -> FaissIndex:
    """
    English: Return a process-level singleton FAISS index for text content.
    This avoids re-loading the same index file on every request.
    """
    global _content_index

    # Double-checked locking to avoid races on first init
    if _content_index is None:
        with _lock:
            if _content_index is None:
                index_path = os.path.join(settings.storage_dir, "content.index.faiss")

                os.makedirs(os.path.dirname(index_path), exist_ok=True)

                _content_index = FaissIndex(index_path=index_path, dim=dim)
                _content_index.load_or_create()

    # Safety: dim mismatch should fail fast
    if _content_index.dim != dim:
        raise ValueError(f"Content index dim mismatch: index.dim={_content_index.dim}, expected={dim}")

    return _content_index

def reset_content_index_cache() -> None:
    """
    English: Drop the in-memory singleton so next get_content_index() reloads from disk.
    """
    global _content_index
    with _lock:
        _content_index = None
