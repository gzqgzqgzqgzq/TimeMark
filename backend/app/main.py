from __future__ import annotations

from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.openapi_models import HealthResponse, PingResponse, DebugSettingsResponse
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router as v1_router
from app.api.v1.utility import v1_health
from app.core.storage.db import init_db
from app.core.config import settings
from app.core.auth import AuthContext, require_global_admin

# Optional face automation (safe import: no impact if the module is absent)
try:
    from app.core.face.automation import start_face_automation, stop_face_automation
except Exception:
    async def start_face_automation() -> None:
        return

    async def stop_face_automation() -> None:
        return


app = FastAPI(title="TimeMark RAG Prototype", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def on_startup() -> None:

    #Security Check
    _assert_secure_settings()

    # Keep original behavior: init DB first
    init_db(settings.database_url, settings.storage_dir)

    # Optional: create the legacy-style default admin + default space for local/fresh DBs.
    from app.core.auth_admin import ensure_legacy_default_admin, bootstrap_global_admin
    ensure_legacy_default_admin()

    # Optional: bootstrap the first global admin (private deployment).
    bootstrap_global_admin(settings.bootstrap_admin_email)

    # Optional: start background face automation (no-op if disabled or module absent)
    await start_face_automation()


@app.on_event("shutdown")
async def on_shutdown() -> None:
    # Optional: stop background face automation (no-op if disabled or module absent)
    await stop_face_automation()


@app.get("/health", responses={200: {"model": HealthResponse}})
def health():
    return v1_health()


@app.get("/ping", responses={200: {"model": PingResponse}})
def ping():
    return {"ok": True}


@app.get("/debug/settings", responses={200: {"model": DebugSettingsResponse}})
def debug_settings_root(_ctx: AuthContext = Depends(require_global_admin)):
    # English: Return a SAFE snapshot of key settings (no secrets).
    return {
        "storage_dir": settings.storage_dir,
        "embed_provider": settings.embed_provider,
        "llm_provider": settings.llm_provider,
        "face_provider": getattr(settings, "face_provider", None),
        "speech_asr_provider": getattr(settings, "speech_asr_provider", None),
        "speech_tts_provider": getattr(settings, "speech_tts_provider", None),
        "oss_bucket": getattr(settings, "oss_bucket", None),
        "oss_region": getattr(settings, "oss_region", None),
        "oss_endpoint": getattr(settings, "oss_endpoint", None),
        "oss_key_prefix": getattr(settings, "oss_key_prefix", None),
        "oss_enable_upload": getattr(settings, "oss_enable_upload", None),
        "has_oss_access_key": bool(getattr(settings, "oss_access_key_id", "") and getattr(settings, "oss_access_key_secret", "")),
        "qdrant_url": getattr(settings, "qdrant_url", None),
        "qdrant_content_collection": getattr(settings, "qdrant_content_collection", None),
        "qdrant_image_collection": getattr(settings, "qdrant_image_collection", None),
        "qdrant_caption_collection": getattr(settings, "qdrant_caption_collection", None),
        "qdrant_people_collection": getattr(settings, "qdrant_people_collection", None),
        "has_qdrant_api_key": bool(getattr(settings, "qdrant_api_key", "")),
        "imm_endpoint": getattr(settings, "imm_endpoint", None),
        "imm_region": getattr(settings, "imm_region", None),
        "imm_project_name": getattr(settings, "imm_project_name", None),
        "imm_dataset_name": getattr(settings, "imm_dataset_name", None),
        "has_imm_access_key": bool(getattr(settings, "imm_access_key_id", "") and getattr(settings, "imm_access_key_secret", "")),
    }



# 1) Register API router first
app.include_router(v1_router, prefix="/v1")


# Serve the local Vite build without committing compiled files.
WEB_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist"
INDEX_FILE = WEB_DIR / "index.html"
ASSETS_DIR = WEB_DIR / "assets"
WEB_DIR_RESOLVED = WEB_DIR.resolve()

if settings.serve_frontend and INDEX_FILE.is_file():
    # English: Mount Vite assets folder if present
    if ASSETS_DIR.exists():
        app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")

    @app.get("/", include_in_schema=False)
    async def ui_root():
        # English: Serve SPA entry
        return FileResponse(str(INDEX_FILE))

    @app.get("/{full_path:path}", include_in_schema=False)
    async def ui_fallback(full_path: str):
        """
        English:
        - Avoid returning index.html for API routes.
        - Serve real static files if they exist.
        - Otherwise fallback to index.html for SPA routing.
        """

        # English: Do not fallback for API paths
        if full_path.startswith("v1/"):
            raise HTTPException(status_code=404, detail="API route not found")

        # English: Resolve candidate path and prevent directory traversal
        candidate = (WEB_DIR / full_path).resolve()
        try:
            candidate.relative_to(WEB_DIR_RESOLVED)
        except ValueError:
            raise HTTPException(status_code=404, detail="Not found")

        if candidate.is_file():
            return FileResponse(str(candidate))

        return FileResponse(str(INDEX_FILE))

def _assert_secure_settings() -> None:
    # English: Do not allow empty JWT secret in non-dev runs.
    secret = (settings.jwt_secret or "").strip()
    if not secret:
        raise RuntimeError("JWT_SECRET is empty. Refusing to start for security reasons.")