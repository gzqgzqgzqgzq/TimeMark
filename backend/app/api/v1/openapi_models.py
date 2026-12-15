# app/api/v1/openapi_models.py
from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class OpenAPIAllowExtra(BaseModel):
    """English: Models used for OpenAPI docs only (no runtime validation)."""
    model_config = ConfigDict(extra="allow")


# -----------------------------
# /auth/*
# -----------------------------


class AuthSpaceItem(OpenAPIAllowExtra):
    space_id: str
    name: Optional[str] = None
    role: Optional[str] = None


class AuthLoginResponse(OpenAPIAllowExtra):
    ok: bool = True
    user_id: str
    email: str
    access_token: str
    token_type: str
    refresh_token: str
    refresh_expires_at: str
    spaces: List[AuthSpaceItem] = Field(default_factory=list)


class AuthRegisterResponse(OpenAPIAllowExtra):
    ok: bool = True
    user_id: str
    email: str
    access_token: str
    token_type: str
    refresh_token: str
    refresh_expires_at: str
    spaces: List[AuthSpaceItem] = Field(default_factory=list)
    active_space_id: Optional[str] = None


class AuthRefreshResponse(OpenAPIAllowExtra):
    ok: bool = True
    user_id: str
    email: str
    access_token: str
    token_type: str
    refresh_token: str
    refresh_expires_at: str
    spaces: List[AuthSpaceItem] = Field(default_factory=list)


class AuthLogoutResponse(OpenAPIAllowExtra):
    ok: bool = True
    revoked: Optional[int] = None


class AuthMeSpaceItem(OpenAPIAllowExtra):
    space_id: str
    name: Optional[str] = None
    role: Optional[str] = None


class AuthMeResponse(OpenAPIAllowExtra):
    ok: bool = True
    user_id: str
    email: Optional[str] = None
    is_global_admin: Optional[bool] = None
    is_disabled: Optional[bool] = None
    spaces: List[AuthMeSpaceItem] = Field(default_factory=list)


# -----------------------------
# /spaces
# -----------------------------

class SpaceListItem(OpenAPIAllowExtra):
    space_id: str
    name: Optional[str] = None
    role: Optional[str] = None
    # English: soft delete fields (optional)
    is_deleted: Optional[bool] = None
    deleted_at: Optional[str] = None
    deleted_by_user_id: Optional[str] = None
    purge_at: Optional[str] = None


class ListSpacesResponse(OpenAPIAllowExtra):
    results: List[SpaceListItem] = Field(default_factory=list)


# -----------------------------
# /assets (and /assets/audio)
# -----------------------------

class AssetListItem(OpenAPIAllowExtra):
    asset_id: str
    asset_id_canon: Optional[str] = None
    document_id: Optional[str] = None
    document_id_canon: Optional[str] = None

    mime: Optional[str] = None
    path: Optional[str] = None
    created_at: Optional[str] = None
    captured_at: Optional[str] = None
    storage_backend: Optional[str] = None
    url: Optional[str] = None


class AssetListResponse(OpenAPIAllowExtra):
    ok: bool = True
    space_id: str

    db_total: Optional[int] = None
    limit: int
    offset: int
    returned: int

    items: List[AssetListItem] = Field(default_factory=list)


class AssetSignedUrlResponse(OpenAPIAllowExtra):
    space_id: str
    asset_id: str
    asset_id_canon: Optional[str] = None
    url: str
    # English: Only meaningful for OSS signed URLs.
    expires_s: Optional[int] = None


# -----------------------------
# /query/*
# -----------------------------

class QueryChunkHit(OpenAPIAllowExtra):
    # English: Backend returns chunk_id, score, document_id; we allow more fields for evolution.
    chunk_id: Optional[str] = None
    chunk_id_canon: Optional[str] = None
    chunk_id_raw: Optional[str] = None

    document_id: Optional[str] = None
    document_id_canon: Optional[str] = None

    score: Optional[float] = None

    # English: Many pipelines may include text/metadata; keep optional.
    text: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class QueryImageHit(OpenAPIAllowExtra):
    asset_id: str
    asset_id_canon: Optional[str] = None

    document_id: Optional[str] = None
    document_id_canon: Optional[str] = None

    score: Optional[float] = None
    # English: optional score breakdown for future evolution.
    score_breakdown: Optional[Dict[str, float]] = None

    path: Optional[str] = None
    mime: Optional[str] = None
    url: Optional[str] = None


class QueryDocsResponse(OpenAPIAllowExtra):
    space_id: str
    query: str
    chunks: List[QueryChunkHit] = Field(default_factory=list)


class QueryImagesResponse(OpenAPIAllowExtra):
    space_id: str
    query: str
    images: List[QueryImageHit] = Field(default_factory=list)


class QuerySearchResponse(OpenAPIAllowExtra):
    space_id: str
    query: str
    text_chunks: List[QueryChunkHit] = Field(default_factory=list)
    images: List[QueryImageHit] = Field(default_factory=list)


class QueryAnswerResponse(OpenAPIAllowExtra):
    space_id: str
    query: str
    answer: str

    chunks: List[QueryChunkHit] = Field(default_factory=list)
    images: List[QueryImageHit] = Field(default_factory=list)

    # English: Optional reasoning payload for reasoning-capable models (disabled by default).
    reasoning: Optional[str] = None
    reasoning_enabled: Optional[bool] = None

    # English: Optional query rewrite/debug fields used by Meta-RAG / stream preparation.
    query_used: Optional[str] = None
    query_retrieval: Optional[Any] = None

    # English: Optional meta-orchestration fields (backward compatible).
    strategy: Optional[Dict[str, Any]] = None
    verifier: Optional[Dict[str, Any]] = None
    retry_count: Optional[int] = None
    evidence_stats: Optional[Dict[str, Any]] = None
    trace: Optional[Dict[str, Any]] = None


class QueryAnswerVoiceResponse(QueryAnswerResponse):
    """English: /query/answer/voice extends QueryAnswerResponse with an optional speech payload."""

    speech: Optional[Dict[str, Any]] = None


# -----------------------------
# /ingest/*
# -----------------------------


class IngestTextResponse(OpenAPIAllowExtra):
    space_id: str
    document_id: str
    document_id_canon: Optional[str] = None

    chunks_created: Optional[int] = None
    status: Optional[str] = None
    rebuild: Optional[bool] = None
    vector_index: Optional[str] = None


class IngestFileResponse(IngestTextResponse):
    """English: ingest/file returns ingest/text fields plus optional source-asset info for audio uploads."""

    audio_asset_saved: Optional[bool] = None
    audio_asset_id: Optional[str] = None
    audio_asset_id_canon: Optional[str] = None
    audio_asset_document_id: Optional[str] = None
    audio_asset_document_id_canon: Optional[str] = None
    audio_asset_kind: Optional[str] = None
    audio_asset_mime: Optional[str] = None
    audio_asset_path: Optional[str] = None
    audio_asset_storage_backend: Optional[str] = None
    audio_asset_error: Optional[str] = None
    audio_replaced_assets_deleted: Optional[int] = None
    audio_replaced_asset_ids: Optional[list[str]] = None


class IngestImageResponse(OpenAPIAllowExtra):
    space_id: str

    asset_id: str
    asset_id_canon: Optional[str] = None

    document_id: Optional[str] = None
    document_id_canon: Optional[str] = None

    path: Optional[str] = None
    mime: Optional[str] = None
    sha256: Optional[str] = None

    status: Optional[str] = None
    rebuild: Optional[bool] = None


# -----------------------------
# /faces/* (people/persons) and related endpoints
# -----------------------------

class ImmRunClusteringResponse(OpenAPIAllowExtra):
    ok: bool = True
    project: str
    dataset: str
    provider: Optional[str] = None
    result: Optional[Dict[str, Any]] = None


class ImmSyncResponse(OpenAPIAllowExtra):
    ok: bool = True
    space_id: str
    provider: Optional[str] = None
    project: Optional[str] = None
    dataset: Optional[str] = None

    # Best-effort counters; actual service may return different fields.
    clusters: Optional[int] = None
    faces: Optional[int] = None
    assets: Optional[int] = None
    note: Optional[str] = None


class PeopleAssetLink(OpenAPIAllowExtra):
    asset_id: str
    confidence: Optional[float] = None
    source: Optional[str] = None


class PeopleClusterItem(OpenAPIAllowExtra):
    space_id: str
    cluster_id: str

    label: Optional[str] = None

    # English: provider default person id from person_clusters table
    default_person_id: Optional[str] = None

    # English: middle-layer resolved root id (recommended for UI/RAG)
    person_id: Optional[str] = None

    # English: raw effective id before resolving merges
    person_id_raw: Optional[str] = None

    person_display_name: Optional[str] = None
    mapping_locked: Optional[bool] = None

    cover_uri: Optional[str] = None
    cover_url: Optional[str] = None

    face_count: Optional[int] = None
    image_count: Optional[int] = None

    assets: Optional[List[PeopleAssetLink]] = None


class PeopleListResponse(OpenAPIAllowExtra):
    ok: bool = True
    space_id: str
    results: List[PeopleClusterItem] = Field(default_factory=list)

class AssetFaceItem(OpenAPIAllowExtra):
    space_id: str
    asset_id: str
    asset_id_canon: Optional[str] = None

    cluster_id: str
    figure_id: str
    person_id: Optional[str] = None

    boundary_json: Optional[str] = None

    # English: Local per-face correction status.
    # 中文：用于新版前端判断这张脸是否已经被手动纠错/排除。
    has_override: bool = False
    override_person_id: Optional[str] = None
    override_excluded: bool = False
    override_note: Optional[str] = None


class AssetFacesListResponse(OpenAPIAllowExtra):
    asset_id: str
    asset_id_canon: Optional[str] = None
    faces: List[AssetFaceItem] = Field(default_factory=list)


class AssetFaceOverrideItem(OpenAPIAllowExtra):
    space_id: str

    asset_id: str
    asset_id_canon: Optional[str] = None
    asset_url: Optional[str] = None
    caption: Optional[str] = None

    cluster_id: str
    figure_id: str

    face_person_id: Optional[str] = None
    face_person_display_name: Optional[str] = None

    override_person_id: Optional[str] = None
    override_person_display_name: Optional[str] = None
    override_excluded: bool = False
    override_note: Optional[str] = None

    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class AssetFaceOverridesListResponse(OpenAPIAllowExtra):
    ok: bool = True
    space_id: str
    results: List[AssetFaceOverrideItem] = Field(default_factory=list)


class PeopleUpdateLabelResponse(OpenAPIAllowExtra):
    ok: bool = True
    space_id: str
    cluster_id: str
    label: str


class PersonAssetItem(OpenAPIAllowExtra):
    asset_id: str
    document_id: Optional[str] = None
    caption: Optional[str] = None
    path: Optional[str] = None
    url: Optional[str] = None


class PeopleAssetsResponse(OpenAPIAllowExtra):
    cluster_id: str
    assets: List[PersonAssetItem] = Field(default_factory=list)


class ImmPruneClustersResponse(OpenAPIAllowExtra):
    ok: bool = True
    space_id: str

    # dry_run path
    clusters_to_delete: Optional[int] = None
    people_candidates: Optional[int] = None
    deleted: Optional[bool] = None

    # apply path
    clusters_deleted: Optional[int] = None
    people_deleted: Optional[int] = None

class PersonItem(OpenAPIAllowExtra):
    id: str
    space_id: str

    display_name: Optional[str] = None
    aliases: List[str] = Field(default_factory=list)
    metadata_json: Optional[str] = None

    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    merged_into_person_id: Optional[str] = None


class PersonsListResponse(OpenAPIAllowExtra):
    ok: bool = True
    space_id: str
    results: List[PersonItem] = Field(default_factory=list)


class PersonIdResponse(OpenAPIAllowExtra):
    ok: bool = True
    space_id: str
    person_id: str


# ----------------------------
# Canonical person -> assets (asset_people)
# ----------------------------


class PersonAssetLinkItem(OpenAPIAllowExtra):
    """English: One link row from asset_people.

    Notes:
    - source: 'manual' | 'manual:override' | 'face' | 'nlp' | ...
    - meta_json is the raw string stored in DB; meta is best-effort parsed.
    """

    person_id: str
    source: str
    confidence: float
    meta_json: Optional[str] = None
    meta: Optional[Dict[str, Any]] = None
    tagged_at: Optional[str] = None


class CanonicalPersonAssetItem(OpenAPIAllowExtra):
    """English: One asset with aggregated links from asset_people."""

    asset_id: str
    document_id: Optional[str] = None
    caption: Optional[str] = None
    path: Optional[str] = None
    mime: Optional[str] = None
    sha256: Optional[str] = None
    created_at: Optional[str] = None
    captured_at: Optional[str] = None
    storage_backend: Optional[str] = None
    oss_bucket: Optional[str] = None
    oss_key: Optional[str] = None
    url: Optional[str] = None

    best_source: Optional[str] = None
    best_confidence: Optional[float] = None
    links: List[PersonAssetLinkItem] = Field(default_factory=list)


class CanonicalPersonAssetsResponse(OpenAPIAllowExtra):
    """English: Assets linked to a canonical person via asset_people."""

    ok: bool = True
    space_id: str

    # Root person id (after resolving merged redirects).
    person_id: str

    # The input person_id (canonicalized to include space prefix).
    requested_person_id: Optional[str] = None

    include_merged: bool = True
    person_ids: List[str] = Field(default_factory=list)
    limit: int = 200
    with_urls: bool = True
    expires_s: int = 3600

    results: List[CanonicalPersonAssetItem] = Field(default_factory=list)


class PersonDeleteResponse(OpenAPIAllowExtra):
    ok: bool = True
    space_id: str

    deleted: bool
    mode: Optional[str] = None

    person_id: Optional[str] = None
    root_person_id: Optional[str] = None

    is_merged_source: Optional[bool] = None
    merge_children_count: Optional[int] = None

    asset_people_refs: Optional[int] = None
    cluster_link_refs: Optional[int] = None
    asset_face_refs: Optional[int] = None
    override_refs: Optional[int] = None
    cluster_default_refs: Optional[int] = None

    children_unmerged: Optional[int] = None


class ClusterAssignResponse(OpenAPIAllowExtra):
    ok: bool = True
    space_id: str

    cluster_id: str
    person_id: str

    faces_updated: Optional[int] = None
    assets_rebuilt: Optional[int] = None
    asset_people_inserted: Optional[int] = None


class ClusterUnassignResponse(OpenAPIAllowExtra):
    ok: bool = True
    space_id: str

    cluster_id: str
    default_person_id: Optional[str] = None

    faces_updated: Optional[int] = None
    assets_rebuilt: Optional[int] = None
    asset_people_inserted: Optional[int] = None


class FaceOverrideResponse(OpenAPIAllowExtra):
    ok: bool = True
    space_id: str

    asset_id: str
    cluster_id: str
    figure_id: str

    face_person_id: Optional[str] = None
    asset_people_inserted: Optional[int] = None


class AssetPersonTagItem(OpenAPIAllowExtra):
    id: Optional[int] = None

    asset_id: str
    person_id: str
    person_id_raw: Optional[str] = None

    source: Optional[str] = None
    confidence: Optional[float] = None

    meta: Optional[Dict[str, Any]] = None
    person_display_name: Optional[str] = None


class AssetPeopleListResponse(OpenAPIAllowExtra):
    ok: bool = True
    space_id: str
    asset_id: str
    results: List[AssetPersonTagItem] = Field(default_factory=list)


class ManualTagResponse(OpenAPIAllowExtra):
    ok: bool = True
    space_id: str
    asset_id: str
    person_id: str


class PersonMergeResponse(OpenAPIAllowExtra):
    ok: bool = True
    space_id: str

    mode: Optional[str] = None

    target_person_id: Optional[str] = None
    source_person_id: Optional[str] = None

    merged: Optional[bool] = None
    already_merged: Optional[bool] = None
    deleted_source: Optional[bool] = None


class PersonMergeUndoResponse(OpenAPIAllowExtra):
    ok: bool = True
    space_id: str

    source_person_id: str
    was_merged: bool
    previous_target_person_id: Optional[str] = None


class FacesRebuildResponse(OpenAPIAllowExtra):
    ok: bool = True
    space_id: str

    dry_run: bool
    assets: int
    clusters: Optional[int] = None

    missing_cluster_links: Optional[int] = None
    overrides: Optional[int] = None

    links_created: Optional[int] = None
    faces_updated: Optional[int] = None
    overrides_applied: Optional[int] = None
    asset_people_inserted: Optional[int] = None

    note: Optional[str] = None

# -----------------------------
# Misc / health
# -----------------------------

class HealthResponse(OpenAPIAllowExtra):
    status: str
    faces_enabled: bool
    asr_enabled: bool
    tts_enabled: bool
    vlm_enabled: bool
    embed_provider: str
    llm_provider: str

class PingResponse(OpenAPIAllowExtra):
    ok: bool = True


class DebugSettingsResponse(OpenAPIAllowExtra):
    # English: This endpoint MUST NOT leak secrets. Only include safe fields or boolean flags.
    storage_dir: str
    embed_provider: str
    llm_provider: str

    # Optional providers / runtime hints (safe)
    face_provider: Optional[str] = None
    speech_asr_provider: Optional[str] = None
    speech_tts_provider: Optional[str] = None

    # OSS (no secrets)
    oss_bucket: Optional[str] = None
    oss_region: Optional[str] = None
    oss_endpoint: Optional[str] = None
    oss_key_prefix: Optional[str] = None
    oss_enable_upload: Optional[bool] = None
    has_oss_access_key: Optional[bool] = None

    # Qdrant (no secrets)
    qdrant_url: Optional[str] = None
    qdrant_content_collection: Optional[str] = None
    qdrant_image_collection: Optional[str] = None
    qdrant_caption_collection: Optional[str] = None
    qdrant_people_collection: Optional[str] = None
    has_qdrant_api_key: Optional[bool] = None

    # IMM (no secrets)
    imm_endpoint: Optional[str] = None
    imm_region: Optional[str] = None
    imm_project_name: Optional[str] = None
    imm_dataset_name: Optional[str] = None
    has_imm_access_key: Optional[bool] = None




# -----------------------------
# /documents and /assets delete
# -----------------------------

class DeleteDocumentResponse(OpenAPIAllowExtra):
    ok: bool
    space_id: str
    document_id: str

    deleted_chunks: Optional[int] = None
    deleted_vectors: Optional[int] = None
    deleted_assets: Optional[int] = None
    deleted_asset_vectors: Optional[int] = None
    deleted_faces: Optional[int] = None
    deleted_asset_people: Optional[int] = None


class DeleteAssetResponse(OpenAPIAllowExtra):
    ok: bool
    space_id: str
    asset_id: str

    deleted_db_row: Optional[bool] = None
    deleted_disk_file: Optional[bool] = None
    deleted_oss_object: Optional[bool] = None

    deleted_faces: Optional[int] = None
    deleted_vectors: Optional[int] = None
    deleted_asset_people: Optional[int] = None
    deleted_asset_face_overrides: Optional[int] = None


# -----------------------------
# /speech
# -----------------------------

class SpeechASRResponse(OpenAPIAllowExtra):
    space_id: str
    text: str
    provider: str
    model: str


class SpeechTTSResponse(OpenAPIAllowExtra):
    space_id: str

    provider: Optional[str] = None
    model: Optional[str] = None
    format: Optional[str] = None
    mime: Optional[str] = None

    audio_url: Optional[str] = None
    asset_id: Optional[str] = None
    asset_id_canon: Optional[str] = None


class SpeechTTSSegment(OpenAPIAllowExtra):
    # English: used by /speech/tts/merge inputs/outputs; keep flexible.
    audio_url: Optional[str] = None
    asset_id: Optional[str] = None
    mime: Optional[str] = None
    format: Optional[str] = None
    provider: Optional[str] = None
    model: Optional[str] = None
    index: Optional[int] = None


class SpeechTTSMergeResponse(OpenAPIAllowExtra):
    space_id: str

    provider: Optional[str] = None
    model: Optional[str] = None
    format: Optional[str] = None
    mime: Optional[str] = None

    audio_url: Optional[str] = None
    asset_id: Optional[str] = None
    asset_id_canon: Optional[str] = None

    merged_from: Optional[int] = None


# -----------------------------
# /spaces
# -----------------------------

class SpaceCreateResponse(OpenAPIAllowExtra):
    ok: bool
    space_id: str
    name: str
    role: str


class SpaceDeleteResponse(OpenAPIAllowExtra):
    ok: bool
    space_id: str
    deleted: bool
    already_deleted: Optional[bool] = None
    deleted_at: Optional[str] = None
    deleted_by_user_id: Optional[str] = None
    purge_at: Optional[str] = None


class SpaceRestoreResponse(OpenAPIAllowExtra):
    ok: bool
    space_id: str
    restored: bool
    already_restored: Optional[bool] = None


class SpaceInviteCreateResponse(OpenAPIAllowExtra):
    ok: bool
    space_id: str
    code: str
    role: str

    expires_at: Optional[str] = None
    max_uses: Optional[int] = None


class SpaceJoinResponse(OpenAPIAllowExtra):
    ok: bool
    space_id: str
    role: str


class SpaceMemberItem(OpenAPIAllowExtra):
    user_id: str
    email: str
    role: str
    joined_at: Optional[str] = None


class SpaceMembersListResponse(OpenAPIAllowExtra):
    space_id: str
    results: List[SpaceMemberItem] = Field(default_factory=list)


class SpaceMemberUpdateResponse(OpenAPIAllowExtra):
    ok: bool
    space_id: str
    user_id: str
    role: str


class OkResponse(OpenAPIAllowExtra):
    ok: bool

# -----------------------------
# /stories
# -----------------------------


class StoryCreateRequest(OpenAPIAllowExtra):
    title: str
    description: str = ""


class StoryUpdateRequest(OpenAPIAllowExtra):
    title: Optional[str] = None
    description: Optional[str] = None
    cover_asset_id: Optional[str] = None


class StoryListItem(OpenAPIAllowExtra):
    id: str
    space_id: str
    created_by_user_id: Optional[str] = None

    title: str
    description: str = ""
    cover_asset_id: Optional[str] = None
    metadata_json: Optional[str] = None

    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    deleted_at: Optional[str] = None


class StoryListResponse(OpenAPIAllowExtra):
    ok: bool = True
    space_id: str
    items: List[StoryListItem] = Field(default_factory=list)


class StoryAssetItem(OpenAPIAllowExtra):
    asset_id: str
    position: int = 0
    note: str = ""
    created_at: Optional[str] = None


class StoryDocumentItem(OpenAPIAllowExtra):
    document_id: str
    position: int = 0
    note: str = ""
    created_at: Optional[str] = None


class StoryDetailResponse(OpenAPIAllowExtra):
    ok: bool = True
    id: str
    space_id: str
    created_by_user_id: Optional[str] = None

    title: str
    description: str = ""
    cover_asset_id: Optional[str] = None
    metadata_json: Optional[str] = None

    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    deleted_at: Optional[str] = None

    assets: List[StoryAssetItem] = Field(default_factory=list)
    documents: List[StoryDocumentItem] = Field(default_factory=list)


class StoryAddAssetRequest(OpenAPIAllowExtra):
    asset_id: str
    position: int = 0
    note: str = ""


class StoryAddDocumentRequest(OpenAPIAllowExtra):
    document_id: str
    position: int = 0
    note: str = ""


class DocumentListItem(OpenAPIAllowExtra):
    id: str
    space_id: str
    content_hash: Optional[str] = None
    created_at: Optional[str] = None
    source_type: Optional[str] = None
    metadata_json: Optional[str] = None

class DocumentListResponse(OpenAPIAllowExtra):
    ok: bool = True
    space_id: str
    items: List[DocumentListItem] = Field(default_factory=list)


# -----------------------------
# /faces supplemental responses
# -----------------------------

class PersonAssetsItem(OpenAPIAllowExtra):
    space_id: Optional[str] = None
    asset_id: Optional[str] = None
    document_id: Optional[str] = None
    caption: Optional[str] = None
    path: Optional[str] = None
    url: Optional[str] = None


class PersonAssetsResponse(OpenAPIAllowExtra):
    cluster_id: str
    assets: List[PersonAssetsItem] = Field(default_factory=list)


class AssetFaceItem(OpenAPIAllowExtra):
    cluster_id: Optional[str] = None
    label: Optional[str] = None
    bbox: Optional[List[float]] = None
    score: Optional[float] = None
    figure_id: Optional[str] = None
    source: Optional[str] = None
    override: Optional[Dict[str, Any]] = None
    has_override: bool = False
    override_person_id: Optional[str] = None
    override_excluded: bool = False
    override_note: Optional[str] = None


class AssetFacesResponse(OpenAPIAllowExtra):
    asset_id: str
    asset_id_canon: Optional[str] = None
    faces: List[AssetFaceItem] = Field(default_factory=list)


class PersonLabelUpdateResponse(OpenAPIAllowExtra):
    ok: bool
    space_id: str
    cluster_id: str
    label: str


class ImmGenericResponse(OpenAPIAllowExtra):
    """English: IMM provider operations vary per provider; keep it flexible."""
    ok: Optional[bool] = None
    space_id: Optional[str] = None


# -----------------------------
# /admin
# -----------------------------

class AdminRebuildResponse(OpenAPIAllowExtra):
    ok: Optional[bool] = None
    store: Optional[str] = None


class PeopleIndexHealthResponse(OpenAPIAllowExtra):
    ok: bool
    store: str

    collection: Optional[str] = None
    dim: Optional[int] = None

    points: Optional[int] = None
    vectors_count: Optional[int] = None

    sample: Optional[List[Dict[str, Any]]] = None


class CleanupAudioResponse(OpenAPIAllowExtra):
    ok: bool
    space_id: str
    dry_run: bool

    orphans: Optional[int] = None
    deleted: Optional[bool] = None
    deleted_files: Optional[int] = None
    errors: Optional[int] = None

    note: Optional[str] = None


class AdminUserDisableResponse(OpenAPIAllowExtra):
    ok: bool
    user_id: str
    is_disabled: bool


class AdminUserAdminFlagResponse(OpenAPIAllowExtra):
    ok: bool
    user_id: str
    is_admin: bool


class AdminUserApiKeyRevokeResponse(OpenAPIAllowExtra):
    ok: bool
    user_id: str
    revoked: bool


class AdminUserDeleteResponse(OpenAPIAllowExtra):
    ok: bool
    user_id: str



class AdminUserRevokeSessionsResponse(OpenAPIAllowExtra):
    ok: bool
    user_id: str
    revoked_sessions: int


class AdminUserGlobalAdminFlagResponse(OpenAPIAllowExtra):
    ok: bool
    user_id: str
    is_global_admin: bool



# -----------------------------
# /admin/meta-rag/*
# -----------------------------

class MetaRagDebugRecord(OpenAPIAllowExtra):
    debug_id: str
    created_at: str
    kind: Optional[str] = None
    space_id: Optional[str] = None

    query: Optional[str] = None
    query_retrieval: Optional[str] = None

    route: Optional[str] = None
    policy: Optional[str] = None
    generator_mode: Optional[str] = None
    used_vlm: Optional[bool] = None
    retry_count: Optional[int] = None

    strategy: Optional[Dict[str, Any]] = None
    verifier: Optional[Dict[str, Any]] = None
    evidence_stats: Optional[Dict[str, Any]] = None
    trace: Optional[Dict[str, Any]] = None


class MetaRagDebugRecentResponse(OpenAPIAllowExtra):
    items: List[MetaRagDebugRecord] = Field(default_factory=list)


class MetaRagDebugClearResponse(OpenAPIAllowExtra):
    ok: bool = True
    cleared: int = 0
