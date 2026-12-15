
"""Backward-compatible shim.

English:
This module used to live under app.core.index. It was moved to
app.core.vectorstores.faiss_index to improve project structure.
"""

from app.core.vectorstores.faiss_index import *  # noqa: F401,F403
