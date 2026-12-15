# app/api/routes.py
from __future__ import annotations

from fastapi import APIRouter

# Split routers (keep URL paths unchanged)
from app.api.v1.auth import router as auth_router
from app.api.v1.spaces import router as spaces_router
from app.api.v1.ingest import router as ingest_router
from app.api.v1.assets import router as assets_router
from app.api.v1.documents import router as documents_router
from app.api.v1.admin import router as admin_router
from app.api.v1.admin_meta_rag import router as admin_meta_rag_router

# Existing modular routers
from app.api.v1.query import router as query_router
from app.api.v1.export import router as export_router
from app.api.v1.faces import router as faces_router
from app.api.v1.speech import router as speech_router
from app.api.v1.utility import router as utility_router

from app.api.v1.admin_users import router as admin_users_router
from app.api.v1.stories import router as stories_router
from app.api.v1.relations import router as relations_router

router = APIRouter()

router.include_router(auth_router)
router.include_router(utility_router)
router.include_router(spaces_router)
router.include_router(ingest_router)
router.include_router(assets_router)
router.include_router(documents_router)
router.include_router(admin_router)
router.include_router(admin_meta_rag_router)
router.include_router(admin_users_router)
router.include_router(stories_router)
router.include_router(relations_router)

# Keep these included as before
router.include_router(query_router)
router.include_router(speech_router)
router.include_router(export_router)
router.include_router(faces_router)