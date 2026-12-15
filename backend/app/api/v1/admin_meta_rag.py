from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.auth import require_global_admin, AuthContext
from app.core.retrieval.meta_debug import (
    get_recent_meta_rag_debug,
    get_meta_rag_debug,
    clear_meta_rag_debug,
)
from app.api.v1.openapi_models import (
    MetaRagDebugRecord,
    MetaRagDebugRecentResponse,
    MetaRagDebugClearResponse,
)

router = APIRouter(tags=["admin"])

@router.get("/admin/meta-rag/recent", responses={200: {"model": MetaRagDebugRecentResponse}})
def admin_meta_rag_recent(
    limit: int = Query(50, ge=1, le=200),
    space_id: str | None = Query(default=None),
    kind: str | None = Query(default=None, description="Optional: filter by record kind, e.g. 'prepare' or 'answer'."),
    ctx: AuthContext = Depends(require_global_admin),
):
    items = get_recent_meta_rag_debug(limit=limit, space_id=space_id, kind=kind)
    return {"items": items}

@router.get("/admin/meta-rag/{debug_id}", responses={200: {"model": MetaRagDebugRecord}})
def admin_meta_rag_get(
    debug_id: str,
    ctx: AuthContext = Depends(require_global_admin),
):
    item = get_meta_rag_debug(debug_id)
    if not item:
        raise HTTPException(status_code=404, detail="Meta-RAG debug record not found.")
    return item

@router.post("/admin/meta-rag/clear", responses={200: {"model": MetaRagDebugClearResponse}})
def admin_meta_rag_clear(
    ctx: AuthContext = Depends(require_global_admin),
):
    n = clear_meta_rag_debug()
    return {"ok": True, "cleared": n}
