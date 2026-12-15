from typing import Any, Dict

from fastapi import APIRouter, Depends

from app.core.config import settings
from app.core.auth import AuthContext, require_global_admin
from app.api.v1.openapi_models import HealthResponse, PingResponse, DebugSettingsResponse

router = APIRouter()


@router.get("/health", responses={200: {"model": HealthResponse}})
def v1_health() -> Dict[str, Any]:
    # Public health data should not disclose local paths or service credentials.
    disabled = {"", "mock", "none", "noop", "off"}
    return {
        "status": "ok",
        "faces_enabled": bool(settings.face_provider == "aliyun_imm" and settings.imm_project_name
                              and settings.imm_dataset_name and settings.imm_access_key_id
                              and settings.imm_access_key_secret),
        "asr_enabled": (settings.speech_asr_provider or settings.speech_provider).lower() not in disabled,
        "tts_enabled": (settings.speech_tts_provider or settings.speech_provider).lower() not in disabled,
        "vlm_enabled": settings.vlm_provider.lower() not in disabled,
        "embed_provider": settings.embed_provider,
        "llm_provider": settings.llm_provider,
    }


@router.get("/ping", responses={200: {"model": PingResponse}})
def v1_ping() -> Dict[str, Any]:
    return {"ok": True}


@router.get("/debug/settings", responses={200: {"model": DebugSettingsResponse}})
def debug_settings(_ctx: AuthContext = Depends(require_global_admin)) -> Dict[str, Any]:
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
