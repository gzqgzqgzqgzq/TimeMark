# app/core/config.py
import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        case_sensitive=False,
    )

    # =========================
    # Storage / DB (canonical)
    # =========================
    serve_frontend: bool = Field(default=False, validation_alias="SERVE_FRONTEND")
    storage_dir: str = Field(default="./rag_storage", validation_alias="STORAGE_DIR")

    # English:
    # If DATABASE_URL is not explicitly set, it will be derived from STORAGE_DIR.
    database_url: str = Field(default="", validation_alias="DATABASE_URL")

    # English: Unified limit for user-uploaded image/audio/document payloads.
    upload_max_bytes: int = Field(default=1 * 1024 * 1024, validation_alias="UPLOAD_MAX_BYTES")

    # English:
    # Legacy field kept for backward compatibility (some code may still reference it).
    # If FAISS_INDEX_PATH is not explicitly set, it will be derived from STORAGE_DIR.
    faiss_index_path: str = Field(default="", validation_alias="FAISS_INDEX_PATH")

    # English:
    # Allow override, otherwise derive from STORAGE_DIR.
    image_faiss_index_path: str = Field(default="", validation_alias="IMAGE_FAISS_INDEX_PATH")
    assets_dir: str = Field(default="", validation_alias="ASSETS_DIR")

    # =========================
    # OSS (Object Storage)
    # =========================
    oss_bucket: str = Field(default="", validation_alias="OSS_BUCKET")
    oss_region: str = Field(default="cn-hangzhou", validation_alias="OSS_REGION")
    oss_endpoint: str = Field(default="https://oss-cn-hangzhou.aliyuncs.com", validation_alias="OSS_ENDPOINT")
    oss_access_key_id: str = Field(default="", validation_alias="OSS_ACCESS_KEY_ID")
    oss_access_key_secret: str = Field(default="", validation_alias="OSS_ACCESS_KEY_SECRET")
    oss_key_prefix: str = Field(default="photos/", validation_alias="OSS_KEY_PREFIX")
    oss_signed_url_ttl_s: int = Field(default=600, validation_alias="OSS_SIGNED_URL_TTL_S")

    # English: When enabled, ingest/image will upload sanitized images to OSS and store oss:// URI in DB.
    oss_enable_upload: bool = Field(default=False, validation_alias="OSS_ENABLE_UPLOAD")

    # English: When OSS upload is enabled, keep a local normalized image cache only if this is True.
    oss_keep_local_cache: bool = Field(default=True, validation_alias="OSS_KEEP_LOCAL_CACHE")

    # =========================
    # IMM
    # =========================
    imm_endpoint: str = Field(default="imm.cn-hangzhou.aliyuncs.com", validation_alias="IMM_ENDPOINT")
    imm_region: str = Field(default="cn-hangzhou", validation_alias="IMM_REGION")
    imm_access_key_id: str = Field(default="", validation_alias="IMM_ACCESS_KEY_ID")
    imm_access_key_secret: str = Field(default="", validation_alias="IMM_ACCESS_KEY_SECRET")
    imm_project_name: str = Field(default="", validation_alias="IMM_PROJECT_NAME")
    imm_dataset_name: str = Field(default="", validation_alias="IMM_DATASET_NAME")

    # =========================
    # DB migration
    # =========================
    run_migrations_on_startup: bool = Field(default=False, validation_alias="RUN_MIGRATIONS_ON_STARTUP")

    db_allow_create_all_fallback: bool = Field(
        default=False,
        validation_alias="DB_ALLOW_CREATE_ALL_FALLBACK",
    )

    # =========================
    # RAG params
    # =========================
    top_k: int = Field(default=5, validation_alias="TOP_K")
    chunk_size: int = Field(default=800, validation_alias="CHUNK_SIZE")
    chunk_overlap: int = Field(default=120, validation_alias="CHUNK_OVERLAP")
    # =========================
    # Meta RAG Orchestration (v1)
    # =========================
    meta_rag_enable: bool = Field(default=False, validation_alias="META_RAG_ENABLE")
    meta_rag_return_trace: bool = Field(default=False, validation_alias="META_RAG_RETURN_TRACE")
    meta_rag_stream_trace: bool = Field(default=False, validation_alias="META_RAG_STREAM_TRACE")

    meta_rag_classifier_enable: bool = Field(default=True, validation_alias="META_RAG_CLASSIFIER_ENABLE")
    meta_rag_rewrite_enable: bool = Field(default=True, validation_alias="META_RAG_REWRITE_ENABLE")
    meta_rag_verifier_enable: bool = Field(default=True, validation_alias="META_RAG_VERIFIER_ENABLE")

    meta_rag_max_retry: int = Field(default=1, validation_alias="META_RAG_MAX_RETRY")
    meta_rag_retry_topk_text_delta: int = Field(default=3, validation_alias="META_RAG_RETRY_TOPK_TEXT_DELTA")
    meta_rag_retry_topk_image_delta: int = Field(default=2, validation_alias="META_RAG_RETRY_TOPK_IMAGE_DELTA")

    meta_rag_min_chunks_text_query: int = Field(default=1, validation_alias="META_RAG_MIN_CHUNKS_TEXT_QUERY")
    meta_rag_min_images_image_query: int = Field(default=1, validation_alias="META_RAG_MIN_IMAGES_IMAGE_QUERY")

    # Meta RAG classifier / generation policy (v1.5)
    meta_rag_classifier_mode: str = Field(default="llm", validation_alias="META_RAG_CLASSIFIER_MODE")
    meta_rag_classifier_llm_timeout_sec: int = Field(default=10, validation_alias="META_RAG_CLASSIFIER_LLM_TIMEOUT_SEC")

    # Generation policy: always_vlm | always_llm | auto | dual_if_images
    meta_rag_generation_policy: str = Field(default="always_vlm", validation_alias="META_RAG_GENERATION_POLICY")

    # When generation policy requires images (e.g. always_vlm), ensure text route also retrieves images.
    meta_rag_global_image_top_k: int = Field(default=4, validation_alias="META_RAG_GLOBAL_IMAGE_TOP_K")
    meta_rag_min_image_for_vlm: int = Field(default=1, validation_alias="META_RAG_MIN_IMAGE_FOR_VLM")

    # Optional small model configs for meta-rag stages.
    meta_rag_small_model: str | None = Field(default=None, validation_alias="META_RAG_SMALL_MODEL")
    meta_rag_classifier_model: str | None = Field(default=None, validation_alias="META_RAG_CLASSIFIER_MODEL")
    meta_rag_rewrite_model: str | None = Field(default=None, validation_alias="META_RAG_REWRITE_MODEL")
    meta_rag_verifier_model: str | None = Field(default=None, validation_alias="META_RAG_VERIFIER_MODEL")
    meta_rag_small_timeout_sec: int = Field(default=10, validation_alias="META_RAG_SMALL_TIMEOUT_SEC")
    # =========================
    # Image rerank (Phase 2)
    # =========================
    image_score_w_vec: float = Field(default=0.80, validation_alias="IMAGE_SCORE_W_VEC")
    image_score_w_face: float = Field(default=0.20, validation_alias="IMAGE_SCORE_W_FACE")
    image_score_w_caption: float = Field(default=0.15, validation_alias="IMAGE_SCORE_W_CAPTION")
    image_score_w_caption_vec: float = Field(default=0.25, validation_alias="IMAGE_SCORE_W_CAPTION_VEC")

    # English: Limit how many face-linked assets we union into candidate scoring.
    image_face_cand_limit: int = Field(default=800, validation_alias="IMAGE_FACE_CAND_LIMIT")
    # English: Hard-union a small set of face-matched assets to avoid vector recall miss.
    image_face_hard_union_limit: int = Field(default=50, validation_alias="IMAGE_FACE_HARD_UNION_LIMIT")

    # =========================
    # Caption embedding (Qdrant-only)
    # =========================
    image_caption_vec_enable: bool = Field(default=False, validation_alias="IMAGE_CAPTION_VEC_ENABLE")
    image_caption_vec_top_k: int = Field(default=50, validation_alias="IMAGE_CAPTION_VEC_TOP_K")

    # =========================
    # People embedding (Qdrant-only)
    # =========================
    # English: Enable a dedicated people vector collection for name/alias matching fallback.
    people_vec_enable: bool = Field(default=False, validation_alias="PEOPLE_VEC_ENABLE")
    # English: how many people candidates to retrieve from vector search.
    people_vec_top_k: int = Field(default=5, validation_alias="PEOPLE_VEC_TOP_K")
    # English: minimum similarity to accept a vector hit (Distance.DOT).
    people_vec_min_score: float = Field(default=0.30, validation_alias="PEOPLE_VEC_MIN_SCORE")


    # =========================
    # Vector store
    # =========================
    vector_store: str = Field(default="faiss", validation_alias="VECTOR_STORE")  # faiss | qdrant

    qdrant_url: str = Field(default="http://127.0.0.1:6333", validation_alias="QDRANT_URL")
    qdrant_api_key: str = Field(default="", validation_alias="QDRANT_API_KEY")

    qdrant_content_collection: str = Field(default="rag_content", validation_alias="QDRANT_CONTENT_COLLECTION")
    qdrant_image_collection: str = Field(default="rag_images", validation_alias="QDRANT_IMAGE_COLLECTION")

    qdrant_caption_collection: str = Field(default="rag_captions", validation_alias="QDRANT_CAPTION_COLLECTION")

    # English: Dedicated people vectors collection (root people only).
    qdrant_people_collection: str = Field(default="rag_people", validation_alias="QDRANT_PEOPLE_COLLECTION")

    # =========================
    # API security
    # =========================
    app_api_key: str = Field(default="", validation_alias="APP_API_KEY")

    # =========================
    # BootStrap
    # =========================
    bootstrap_admin_email: str = Field(default="", validation_alias="BOOTSTRAP_ADMIN_EMAIL")

    # =========================
    # Legacy default admin bootstrap
    # =========================
    legacy_default_admin_enable: bool = Field(default=False, validation_alias="LEGACY_DEFAULT_ADMIN_ENABLE")
    legacy_default_admin_user_id: str = Field(default="user_default", validation_alias="LEGACY_DEFAULT_ADMIN_USER_ID")
    legacy_default_admin_email: str = Field(default="", validation_alias="LEGACY_DEFAULT_ADMIN_EMAIL")
    legacy_default_admin_password: str = Field(default="", validation_alias="LEGACY_DEFAULT_ADMIN_PASSWORD")
    legacy_default_admin_space_id: str = Field(default="space_default", validation_alias="LEGACY_DEFAULT_ADMIN_SPACE_ID")
    legacy_default_admin_space_name: str = Field(default="Default Space", validation_alias="LEGACY_DEFAULT_ADMIN_SPACE_NAME")
    legacy_default_admin_role: str = Field(default="owner", validation_alias="LEGACY_DEFAULT_ADMIN_ROLE")

    # =========================
    # Auth (JWT)
    # =========================
    auth_require_login: bool = Field(default=True, validation_alias="AUTH_REQUIRE_LOGIN")
    auth_allow_api_key_bypass: bool = Field(default=False, validation_alias="AUTH_ALLOW_API_KEY_BYPASS")

    jwt_secret: str = Field(default="", validation_alias="JWT_SECRET")
    jwt_access_ttl_s: int = Field(default=86400, validation_alias="JWT_ACCESS_TTL_S")  # 1 day
    jwt_refresh_ttl_s: int = Field(default=2592000, validation_alias="JWT_REFRESH_TTL_S")  # 30 days (optional)

    # =========================
    # Embedding provider
    # =========================
    embed_provider: str = Field(default="fake", validation_alias="EMBED_PROVIDER")
    embed_api_key: str = Field(default="", validation_alias="EMBED_API_KEY")
    embed_base_url: str = Field(default="", validation_alias="EMBED_BASE_URL")
    embed_model: str = Field(default="", validation_alias="EMBED_MODEL")
    embed_dimensions: int = Field(default=1024, validation_alias="EMBED_DIMENSIONS")

    # =========================
    # LLM provider
    # =========================
    llm_provider: str = Field(default="mock", validation_alias="LLM_PROVIDER")
    llm_api_key: str = Field(default="", validation_alias="LLM_API_KEY")
    llm_base_url: str = Field(default="", validation_alias="LLM_BASE_URL")
    chat_model: str = Field(default="", validation_alias="CHAT_MODEL")

    # =========================
    # Multimodal embedding
    # =========================
    mm_embed_provider: str = Field(default="dashscope_mm", validation_alias="MM_EMBED_PROVIDER")
    mm_embed_api_key: str = Field(default="", validation_alias="MM_EMBED_API_KEY")
    mm_embed_endpoint: str = Field(
        default="https://dashscope.aliyuncs.com/api/v1/services/embeddings/multimodal-embedding/multimodal-embedding",
        validation_alias="MM_EMBED_ENDPOINT",
    )
    mm_embed_model: str = Field(default="multimodal-embedding-v1", validation_alias="MM_EMBED_MODEL")
    mm_embed_dimensions: int = Field(default=1024, validation_alias="MM_EMBED_DIMENSIONS")

    # =========================
    # VLM (optional)
    # =========================
    vlm_provider: str = Field(default="openai_compat", validation_alias="VLM_PROVIDER")
    vlm_api_key: str = Field(default="", validation_alias="VLM_API_KEY")
    vlm_base_url: str = Field(default="", validation_alias="VLM_BASE_URL")
    vlm_model: str = Field(default="", validation_alias="VLM_MODEL")
    # English: Max number of images to feed into VLM prompt.
    vlm_image_max: int = Field(default=3, validation_alias="VLM_IMAGE_MAX")

    # =========================
    # Security / crypto
    # =========================
    field_enc_key: str = Field(default="", validation_alias="FIELD_ENC_KEY")

    # =========================
    # Generation params
    # =========================
    timeout_s: int = Field(default=60, validation_alias="TIMEOUT_S")
    temperature: float = Field(default=0.2, validation_alias="TEMPERATURE")
    max_tokens: int = Field(default=800, validation_alias="MAX_TOKENS")

    # =========================
    # Face provider
    # =========================
    face_provider: str = Field(default="aliyun_imm", validation_alias="FACE_PROVIDER")

    # =========================
    # Face automation (optional)
    # =========================
    # English: Keep defaults OFF to avoid surprising behavior in production.
    face_auto_enable: bool = Field(default=False, validation_alias="FACE_AUTO_ENABLE")

    # English: Whether to periodically trigger clustering tasks.
    face_auto_run_clustering: bool = Field(default=True, validation_alias="FACE_AUTO_RUN_CLUSTERING")

    # English: Minimum seconds between two clustering triggers.
    # NOTE: IMM clustering is async and may take time; keep this interval relatively large.
    face_auto_cluster_interval_s: int = Field(default=900, validation_alias="FACE_AUTO_CLUSTER_INTERVAL_S")

    # English: How often to sync provider results into local DB.
    face_auto_sync_interval_s: int = Field(default=900, validation_alias="FACE_AUTO_SYNC_INTERVAL_S")

    # English: If enabled, a change in local assets count can force a clustering trigger.
    # This is a lightweight heuristic without DB schema changes.
    face_auto_trigger_on_asset_change: bool = Field(
        default=True,
        validation_alias="FACE_AUTO_TRIGGER_ON_ASSET_CHANGE",
    )

    face_auto_sync_max_clusters: int = Field(default=50, validation_alias="FACE_AUTO_SYNC_MAX_CLUSTERS")
    face_auto_sync_max_results_per_query: int = Field(
        default=100,
        validation_alias="FACE_AUTO_SYNC_MAX_RESULTS_PER_QUERY",
    )

    # =========================
    # Speech (ASR / TTS)
    # =========================
    # English:
    # Provider options:
    # - alibaba: DashScope (Qwen ASR + qwen-tts)
    # - byteplus: BytePlus/Volcengine (HTTP TTS; ASR optional)
    # - mock: no-op
    speech_provider: str = Field(default="alibaba", validation_alias="SPEECH_PROVIDER")
    speech_asr_provider: str = Field(default="", validation_alias="SPEECH_ASR_PROVIDER")
    speech_tts_provider: str = Field(default="", validation_alias="SPEECH_TTS_PROVIDER")

    # English: If empty, provider code will fall back to LLM_API_KEY/MM_EMBED_API_KEY when possible.
    speech_api_key: str = Field(default="", validation_alias="SPEECH_API_KEY")

    # Alibaba (DashScope) - ASR (OpenAI-compatible chat/completions)
    speech_asr_base_url: str = Field(
        default="https://dashscope.aliyuncs.com/compatible-mode/v1",
        validation_alias="SPEECH_ASR_BASE_URL",
    )
    speech_asr_model: str = Field(default="qwen3-asr-flash", validation_alias="SPEECH_ASR_MODEL")

    # Alibaba (DashScope) - TTS (multimodal-generation)
    speech_tts_endpoint: str = Field(
        default="https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation",
        validation_alias="SPEECH_TTS_ENDPOINT",
    )
    speech_tts_model: str = Field(default="qwen-tts", validation_alias="SPEECH_TTS_MODEL")
    speech_tts_voice: str = Field(default="Cherry", validation_alias="SPEECH_TTS_VOICE")
    speech_tts_language_type: str = Field(default="Auto", validation_alias="SPEECH_TTS_LANGUAGE_TYPE")
    speech_tts_format: str = Field(default="wav", validation_alias="SPEECH_TTS_FORMAT")
    speech_tts_max_input_len: int = Field(default=512, validation_alias="SPEECH_TTS_MAX_INPUT_LEN")
    speech_tts_max_total_len: int = Field(default=4096, validation_alias="SPEECH_TTS_MAX_TOTAL_LEN")
    speech_tts_max_chunks: int = Field(default=20, validation_alias="SPEECH_TTS_MAX_CHUNKS")

    # English: TTS result handling
    # - external: return provider URL directly (lowest backend load)
    # - asset: download and persist as an AssetRow (can be served locally or via OSS)
    speech_tts_store_mode: str = Field(default="external", validation_alias="SPEECH_TTS_STORE_MODE")

    # BytePlus/Volcengine (Oversea) - HTTP TTS
    byteplus_tts_url: str = Field(
        default="https://openspeech.byteoversea.com/api/v1/tts",
        validation_alias="BYTEPLUS_TTS_URL",
    )
    byteplus_appid: str = Field(default="", validation_alias="BYTEPLUS_APPID")
    byteplus_token: str = Field(default="", validation_alias="BYTEPLUS_TOKEN")
    byteplus_uid: str = Field(default="user", validation_alias="BYTEPLUS_UID")
    byteplus_voice: str = Field(default="BV700_streaming", validation_alias="BYTEPLUS_VOICE")
    byteplus_voice_type: str = Field(default="BV700_streaming", validation_alias="BYTEPLUS_VOICE_TYPE")

    # =========================
    # OCR
    # =========================
    ocr_provider: str = Field(default="qwen_ocr", validation_alias="OCR_PROVIDER")

    # If empty, fallback to LLM_API_KEY (so you don't need to duplicate keys)
    ocr_api_key: str = Field(default="", validation_alias="OCR_API_KEY")

    # OpenAI-compatible base_url for Qwen-OCR
    # Beijing:    https://dashscope.aliyuncs.com/compatible-mode/v1
    # Singapore:  https://dashscope-intl.aliyuncs.com/compatible-mode/v1
    # Virginia:   https://dashscope-us.aliyuncs.com/compatible-mode/v1
    ocr_base_url: str = Field(default="https://dashscope.aliyuncs.com/compatible-mode/v1",
                              validation_alias="OCR_BASE_URL")

    ocr_model: str = Field(default="qwen-vl-ocr-latest", validation_alias="OCR_MODEL")

    # Keep OCR stable and deterministic
    ocr_timeout_s: int = Field(default=60, validation_alias="OCR_TIMEOUT_S")
    ocr_max_tokens: int = Field(default=2048, validation_alias="OCR_MAX_TOKENS")

    # Optional: cap caption length for UI neatness (DB is Text anyway)
    ocr_caption_max_chars: int = Field(default=800, validation_alias="OCR_CAPTION_MAX_CHARS")

    # =========================
    # EXIF
    # =========================
    # English: If True, automatically fill AssetRow.captured_at from EXIF when user did not provide captured_at.
    exif_auto_fill_captured_at: bool = Field(default=False, validation_alias="EXIF_AUTO_FILL_CAPTURED_AT")

    # English: If True, append EXIF GPS to caption (user caption remains editable).
    exif_append_gps_to_caption: bool = Field(default=False, validation_alias="EXIF_APPEND_GPS_TO_CAPTION")

    # English: If True, append EXIF camera model to caption.
    exif_append_camera_to_caption: bool = Field(default=False, validation_alias="EXIF_APPEND_CAMERA_TO_CAPTION")

    def model_post_init(self, __context) -> None:
        """
        English:
        Derive storage-related paths from STORAGE_DIR when not explicitly provided.
        This improves readability and prevents path inconsistency.
        """
        storage_root = os.path.abspath(self.storage_dir)
        os.makedirs(storage_root, exist_ok=True)

        # 1) SQLite DB URL (only when not set)
        if not self.database_url:
            db_path = os.path.join(storage_root, "rag.db")
            self.database_url = f"sqlite:///{db_path}"

        # 2) Assets directory (only when not set)
        if not self.assets_dir:
            self.assets_dir = os.path.join(storage_root, "assets")

        # 3) Image FAISS index path (only when not set)
        if not self.image_faiss_index_path:
            self.image_faiss_index_path = os.path.join(storage_root, "image.index.faiss")

        # 4) Legacy FAISS index path (only when not set)
        # Keep the original file name to avoid any surprise behavior change.
        if not self.faiss_index_path:
            self.faiss_index_path = os.path.join(storage_root, "faiss.index")

        # 5) Speech: default to existing provider config when possible
        # English: Keep backward compatibility - if the user already configured LLM_BASE_URL,
        # reuse it for ASR when it looks like an OpenAI-compatible endpoint.
        if (not self.speech_asr_base_url) and self.llm_base_url:
            self.speech_asr_base_url = self.llm_base_url


settings = Settings()
