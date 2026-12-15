from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import String, Text, Integer, Float, ForeignKey, DateTime, UniqueConstraint, Boolean
from datetime import datetime
from typing import Optional


class Base(DeclarativeBase):
    pass


# English: Default space id used before auth/multi-space UI is ready.
DEFAULT_SPACE_ID = "space_default"


# English: Minimal multi-tenant skeleton (space/user).
class UserRow(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # English: Global admin can access system-level admin APIs.
    is_global_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # English: Disabled/deleted users cannot login (JWT rejected).
    is_disabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    disabled_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class SpaceRow(Base):
    __tablename__ = "spaces"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # English: soft-delete fields
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    deleted_by_user_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    purge_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class SpaceMemberRow(Base):
    __tablename__ = "space_members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    space_id: Mapped[str] = mapped_column(String(64), ForeignKey("spaces.id"), nullable=False)
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id"), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="owner")
    # English: in this space, which canonical person represents the current logged-in user.
    self_person_id: Mapped[Optional[str]] = mapped_column(
        String(128),
        ForeignKey("people.id"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("space_id", "user_id", name="uq_space_members_space_user"),
    )


class SpaceInviteRow(Base):
    __tablename__ = "space_invites"

    code: Mapped[str] = mapped_column(String(64), primary_key=True)  # invite code
    space_id: Mapped[str] = mapped_column(String(64), ForeignKey("spaces.id"), nullable=False, index=True)

    role: Mapped[str] = mapped_column(String(32), nullable=False, default="viewer")

    created_by_user_id: Mapped[Optional[str]] = mapped_column(String(64), ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)

    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, index=True)
    max_uses: Mapped[int] = mapped_column(Integer, default=1)
    used_count: Mapped[int] = mapped_column(Integer, default=0)


class UserSessionRow(Base):
    __tablename__ = "user_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # session id (uuid)
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id"), nullable=False, index=True)

    refresh_token_hash: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, index=True)


class DocumentRow(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)

    # English: Multi-tenant partition key.
    # NOTE: We keep it as a plain string (no FK) to simplify SQLite migrations.
    space_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, default=DEFAULT_SPACE_ID)

    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    source_type: Mapped[str] = mapped_column(String(32), default="manual_text")
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")

    chunks: Mapped[list["ChunkRow"]] = relationship(back_populates="document", cascade="all, delete-orphan")


class ChunkRow(Base):
    __tablename__ = "chunks"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)

    # English: Multi-tenant partition key.
    space_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, default=DEFAULT_SPACE_ID)

    document_id: Mapped[str] = mapped_column(String(128), ForeignKey("documents.id"), index=True)
    chunk_index: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    chunk_hash: Mapped[str] = mapped_column(String(64), index=True)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")

    document: Mapped[DocumentRow] = relationship(back_populates="chunks")
    vector: Mapped[Optional["VectorRow"]] = relationship(
        back_populates="chunk", uselist=False, cascade="all, delete-orphan"
    )


class VectorRow(Base):
    __tablename__ = "vectors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # English: Multi-tenant partition key.
    space_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, default=DEFAULT_SPACE_ID)

    chunk_id: Mapped[str] = mapped_column(String(128), ForeignKey("chunks.id"), unique=True, index=True)

    # English: The ID used by the active vector store.
    # - Qdrant mode: UUID string (stable/deterministic).
    # - FAISS mode: numeric id as string.
    store_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    score_hint: Mapped[float] = mapped_column(Float, default=0.0)

    chunk: Mapped[ChunkRow] = relationship(back_populates="vector")


# app/core/storage/models.py  (add below existing tables)

class AssetRow(Base):
    __tablename__ = "assets"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)   # asset_id

    # English: Multi-tenant partition key.
    space_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, default=DEFAULT_SPACE_ID)

    document_id: Mapped[Optional[str]] = mapped_column(
        String(128),
        nullable=True,
        index=True,
    )

    # storage
    path: Mapped[str] = mapped_column(Text)          # local path under storage_dir
    mime: Mapped[str] = mapped_column(String(64))    # image/jpeg, image/png...
    sha256: Mapped[str] = mapped_column(String(64), index=True)  # dedup / integrity

    # optional text for UI/search
    caption: Mapped[str] = mapped_column(Text, default="")

    # reserved for people (encrypted JSON string)
    people_enc: Mapped[str] = mapped_column(Text, default="")  # encrypted, store JSON string

    # json blob for future extension
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    captured_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, index=True)

    # ---- Object storage mapping (OSS) ----
    # English: We intentionally keep this lightweight so you can support
    #   (1) Full-cloud providers (OSS + IMM manages media/analysis in cloud)
    #   (2) Hybrid providers (cloud computes vectors, you store/search locally)
    # For OSS-backed assets, we recommend storing `path` as an oss:// URI.
    storage_backend: Mapped[str] = mapped_column(String(16), default="local", index=True)
    oss_bucket: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    oss_key: Mapped[Optional[str]] = mapped_column(Text, nullable=True, index=True)
    oss_version_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    oss_etag: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)


class AssetVectorRow(Base):
    __tablename__ = "asset_vectors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # English: Multi-tenant partition key.
    space_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, default=DEFAULT_SPACE_ID)

    asset_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("assets.id"),
        unique=True,
        index=True,
    )
    # English: The ID used by the active vector store.
    # - Qdrant mode: UUID string (stable/deterministic).
    # - FAISS mode: numeric id as string.
    store_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    score_hint: Mapped[float] = mapped_column(Float, default=0.0)

    # (Optional but recommended) relationship back to asset
    # asset: Mapped["AssetRow"] = relationship()


# === Stories ORM tables ===

class StoryRow(Base):
    __tablename__ = "stories"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)

    # English: Multi-tenant partition key.
    space_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, default=DEFAULT_SPACE_ID)

    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(64),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, default="")

    cover_asset_id: Mapped[Optional[str]] = mapped_column(
        String(128),
        ForeignKey("assets.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    metadata_json: Mapped[str] = mapped_column(Text, default="{}")

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, index=True)


class StoryAssetRow(Base):
    __tablename__ = "story_assets"
    __table_args__ = (
        UniqueConstraint("story_id", "asset_id", name="uq_story_assets_story_asset"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # English: Multi-tenant partition key.
    space_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, default=DEFAULT_SPACE_ID)

    story_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("stories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    asset_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("assets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    position: Mapped[int] = mapped_column(Integer, default=0, index=True)
    note: Mapped[str] = mapped_column(Text, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class StoryDocumentRow(Base):
    __tablename__ = "story_documents"
    __table_args__ = (
        UniqueConstraint("story_id", "document_id", name="uq_story_documents_story_document"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # English: Multi-tenant partition key.
    space_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, default=DEFAULT_SPACE_ID)

    story_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("stories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    position: Mapped[int] = mapped_column(Integer, default=0, index=True)
    note: Mapped[str] = mapped_column(Text, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class PersonClusterRow(Base):
    __tablename__ = "person_clusters"
    __table_args__ = (
        UniqueConstraint("space_id", "cluster_id", name="uq_person_clusters_space_cluster"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # English: Multi-tenant partition key.
    space_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, default=DEFAULT_SPACE_ID)

    # English: Cluster id is ONLY unique within a space.
    cluster_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)

    label: Mapped[Optional[str]] = mapped_column(String(256), nullable=True, index=True)
    person_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)

    project_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    dataset_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    cover_uri: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    face_count: Mapped[int] = mapped_column(Integer, default=0)
    image_count: Mapped[int] = mapped_column(Integer, default=0)


class AssetFaceRow(Base):
    __tablename__ = "asset_faces"
    __table_args__ = (
        UniqueConstraint(
            "space_id", "asset_id", "cluster_id", "figure_id",
            name="uq_asset_faces_space_asset_cluster_figure",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # English: Multi-tenant partition key.
    space_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, default=DEFAULT_SPACE_ID)

    asset_id: Mapped[str] = mapped_column(String(128), ForeignKey("assets.id"), index=True)
    cluster_id: Mapped[str] = mapped_column(String(128), index=True)
    figure_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    person_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)

    boundary_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class PersonRow(Base):
    __tablename__ = "people"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)

    # English: Multi-tenant partition key.
    space_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, default=DEFAULT_SPACE_ID)

    display_name: Mapped[Optional[str]] = mapped_column(String(256), nullable=True, index=True)
    aliases_json: Mapped[str] = mapped_column(Text, default="[]")
    # English: Soft-merge redirect pointer. If not null, this person is merged into the target person.
    merged_into_person_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class DocumentPersonRow(Base):
    __tablename__ = "document_people"
    __table_args__ = (
        UniqueConstraint("document_id", "person_id", "source", name="uq_document_people_doc_person_source"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    space_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, default=DEFAULT_SPACE_ID)
    document_id: Mapped[str] = mapped_column(String(128), ForeignKey("documents.id"), nullable=False, index=True)
    person_id: Mapped[str] = mapped_column(String(128), ForeignKey("people.id"), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(16), default="asset", index=True)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    meta_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class PersonRelationRow(Base):
    __tablename__ = "person_relations"
    __table_args__ = (
        UniqueConstraint(
            "space_id",
            "src_person_id",
            "relation_type",
            "dst_person_id",
            name="uq_person_relations_space_src_rel_dst",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    space_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, default=DEFAULT_SPACE_ID)
    src_person_id: Mapped[str] = mapped_column(String(128), ForeignKey("people.id"), nullable=False, index=True)
    relation_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    dst_person_id: Mapped[str] = mapped_column(String(128), ForeignKey("people.id"), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(16), default="manual", index=True)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    note: Mapped[str] = mapped_column(Text, default="")
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")
    created_by_user_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AssetPersonRow(Base):
    __tablename__ = "asset_people"
    __table_args__ = (
        UniqueConstraint("asset_id", "person_id", "source", name="uq_asset_people_asset_person_source"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # English: Multi-tenant partition key.
    space_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, default=DEFAULT_SPACE_ID)

    asset_id: Mapped[str] = mapped_column(String(128), ForeignKey("assets.id"), index=True)
    person_id: Mapped[str] = mapped_column(String(128), ForeignKey("people.id"), index=True)
    source: Mapped[str] = mapped_column(String(16), default="manual", index=True)  # face/manual/nlp
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    meta_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class PersonClusterLinkRow(Base):
    """English:
    Middle-layer mapping from provider cluster -> canonical person.

    - Cluster ids remain provider-owned (do NOT change).
    - Mapping can be locked by user edits (merge/assign) and should not be overwritten by sync.
    """

    __tablename__ = "person_cluster_links"
    __table_args__ = (
        UniqueConstraint("space_id", "cluster_id", name="uq_person_cluster_links_space_cluster"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    space_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, default=DEFAULT_SPACE_ID)
    cluster_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)

    # English: canonical person id (space_id::...)
    person_id: Mapped[str] = mapped_column(String(128), ForeignKey("people.id"), nullable=False, index=True)

    # English: if True, sync should NEVER overwrite this mapping.
    is_locked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AssetFaceOverrideRow(Base):
    """English:
    Per-face override layer for wrong recognitions.

    - excluded=True: ignore this face in local person mapping (do not create asset_people source='face').
    - override_person_id: force this face to map to another person (local-only).
    """

    __tablename__ = "asset_face_overrides"
    __table_args__ = (
        UniqueConstraint(
            "space_id",
            "asset_id",
            "cluster_id",
            "figure_id",
            name="uq_asset_face_overrides_space_asset_cluster_figure",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    space_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, default=DEFAULT_SPACE_ID)
    asset_id: Mapped[str] = mapped_column(String(128), ForeignKey("assets.id"), nullable=False, index=True)
    cluster_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    figure_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)

    override_person_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    excluded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AuditLogRow(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    actor_user_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    actor_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    action: Mapped[str] = mapped_column(String(64), nullable=False)

    target_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    target_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    space_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    method: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    ip: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    detail_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class UserOnboardingRow(Base):
    """Per-user onboarding progress. One row per user (not per space)."""
    __tablename__ = "user_onboarding"

    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id"), primary_key=True)

    step1_capture: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    step2_organize: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    step3_search: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    step4_stories: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    step5_people: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
