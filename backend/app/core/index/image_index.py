
"""Backward-compatible shim.

English:
FAISS-only image index helpers were moved to app.core.index.faiss.image_index.
"""

from app.core.index.faiss.image_index import *  # noqa: F401,F403
