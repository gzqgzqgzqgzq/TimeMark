"""Compatibility import for the original index module."""

from app.core.vectorstores.faiss_store import FaissIndex

__all__ = ["FaissIndex"]
