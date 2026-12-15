from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from threading import Lock
from typing import Any, Deque, Dict, List, Optional
from uuid import uuid4

# English:
# In-memory debug buffer for Meta-RAG decision traces.
# No DB schema changes. Admin-only APIs can read this buffer for demos/diagnostics.

_BUFFER_MAXLEN = 200
_LOCK = Lock()
_BUFFER: Deque[Dict[str, Any]] = deque(maxlen=_BUFFER_MAXLEN)

def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

def record_meta_rag_debug(record: Dict[str, Any]) -> str:
    """Record one debug item and return its debug_id."""
    debug_id = str(uuid4())
    item = {
        "debug_id": debug_id,
        "created_at": _utc_now_iso(),
        **(record or {}),
    }
    with _LOCK:
        _BUFFER.appendleft(item)
    return debug_id

def get_recent_meta_rag_debug(*, limit: int = 50, space_id: Optional[str] = None, kind: Optional[str] = None) -> List[Dict[str, Any]]:
    limit = max(1, min(int(limit), _BUFFER_MAXLEN))
    with _LOCK:
        items = list(_BUFFER)

    if space_id:
        items = [x for x in items if str(x.get("space_id") or "") == str(space_id)]
    if kind:
        items = [x for x in items if str(x.get("kind") or "") == str(kind)]

    return items[:limit]

def get_meta_rag_debug(debug_id: str) -> Optional[Dict[str, Any]]:
    if not debug_id:
        return None
    with _LOCK:
        for x in _BUFFER:
            if str(x.get("debug_id") or "") == str(debug_id):
                return x
    return None

def clear_meta_rag_debug() -> int:
    with _LOCK:
        n = len(_BUFFER)
        _BUFFER.clear()
    return n
