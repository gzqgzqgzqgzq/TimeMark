from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.core.auth import require_login, AuthContext, require_global_admin
from app.api.v1.openapi_models import (
    AdminRebuildResponse,
    PeopleIndexHealthResponse,
    CleanupAudioResponse,
)

router = APIRouter(tags=["admin"])


@router.post("/admin/rebuild/content", responses={200: {"model": AdminRebuildResponse}})
def admin_rebuild_content(_ctx: AuthContext = Depends(require_global_admin)):
    from app.core.index.rebuild import rebuild_content_index
    return rebuild_content_index(batch_size=64)


@router.post("/admin/rebuild/images", responses={200: {"model": AdminRebuildResponse}})
def admin_rebuild_images(_ctx: AuthContext = Depends(require_global_admin)):
    from app.core.index.rebuild import rebuild_image_index, rebuild_caption_index
    res = rebuild_image_index()
    # English: Keep caption vectors in sync if enabled.
    try:
        res["caption_rebuild"] = rebuild_caption_index(batch_size=64)
    except Exception:
        pass
    return res


@router.post("/admin/rebuild/captions", responses={200: {"model": AdminRebuildResponse}})
def admin_rebuild_captions(_ctx: AuthContext = Depends(require_global_admin)):
    from app.core.index.rebuild import rebuild_caption_index
    return rebuild_caption_index(batch_size=64)


@router.post("/admin/rebuild/people", responses={200: {"model": AdminRebuildResponse}})
def admin_rebuild_people(
    space_id: str | None = Query(default=None, description="Optional: rebuild only this space_id"),
    _ctx: AuthContext = Depends(require_global_admin),
):
    """English: Rebuild the dedicated people vector collection (Qdrant-only)."""
    from app.core.index.people_vectors import rebuild_people_index
    return rebuild_people_index(batch_size=64, space_id=space_id)


@router.get("/admin/people/index/health", responses={200: {"model": PeopleIndexHealthResponse}})
def admin_people_index_health(
    space_id: str | None = Query(default=None, description="Optional: limit checks to this space_id"),
    sample_size: int = Query(default=20, ge=0, le=200, description="How many root people to sample for existence checks"),
    _ctx: AuthContext = Depends(require_global_admin),
):
    """English: Health report for the people vector collection (DB vs Qdrant)."""
    from app.core.index.people_vectors import people_index_health
    return people_index_health(space_id=space_id, sample_size=sample_size)


@router.post("/admin/cleanup/audio", responses={200: {"model": CleanupAudioResponse}})
def admin_cleanup_audio_orphans(
    dry_run: bool = Query(default=True, description="If true, only report; do not delete"),
    limit: int = Query(default=5000, ge=0, le=200000, description="Max number of files to delete/report"),
    _ctx: AuthContext = Depends(require_global_admin),
):
    """English:
    Cleanup orphaned local audio files under STORAGE_DIR/assets/audio/**.

    This is useful when:
    - You deleted AssetRow records but local cached TTS wav files remain on disk.
    - OSS upload is enabled (AssetRow.path=oss://...), but local cache should be reclaimed.
    """
    from app.core.storage.cleanup_audio import cleanup_orphan_audio_files

    return cleanup_orphan_audio_files(dry_run=dry_run, limit=limit)


@router.post("/admin/rebuild/document-people")
def admin_rebuild_document_people(
    space_id: str | None = Query(default=None, description="Optional: rebuild only this space_id"),
    _ctx: AuthContext = Depends(require_global_admin),
):
    from app.core.index.document_people import rebuild_document_people
    return rebuild_document_people(space_id=space_id)
