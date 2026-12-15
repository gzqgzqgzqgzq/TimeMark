
"""Backward-compatible shim.

English:
FAISS-only content index helpers were moved to app.core.index.faiss.content_index.
"""

from app.core.index.faiss.content_index import *  # noqa: F401,F403
