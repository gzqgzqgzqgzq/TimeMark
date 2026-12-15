
"""Backward-compatible shim.

English:
This module used to live under app.core.index. It was moved to
app.core.vectorstores.store_ids to improve project structure.
"""

from app.core.vectorstores.store_ids import *  # noqa: F401,F403
