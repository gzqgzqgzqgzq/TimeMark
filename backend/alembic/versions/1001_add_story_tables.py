"""add story tables

Revision ID: 1001_add_story_tables
Revises: 1000_baseline_current_schema
Create Date: 2026-04-01 10:30:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "1001_add_story_tables"
down_revision = "1000_baseline_current_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "stories",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("space_id", sa.String(length=64), nullable=False),
        sa.Column("created_by_user_id", sa.String(length=64), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("cover_asset_id", sa.String(length=128), nullable=True),
        sa.Column("metadata_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["cover_asset_id"], ["assets.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_stories_space_id"), "stories", ["space_id"], unique=False)
    op.create_index(op.f("ix_stories_created_by_user_id"), "stories", ["created_by_user_id"], unique=False)
    op.create_index(op.f("ix_stories_title"), "stories", ["title"], unique=False)
    op.create_index(op.f("ix_stories_cover_asset_id"), "stories", ["cover_asset_id"], unique=False)
    op.create_index(op.f("ix_stories_created_at"), "stories", ["created_at"], unique=False)
    op.create_index(op.f("ix_stories_deleted_at"), "stories", ["deleted_at"], unique=False)

    op.create_table(
        "story_assets",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("space_id", sa.String(length=64), nullable=False),
        sa.Column("story_id", sa.String(length=128), nullable=False),
        sa.Column("asset_id", sa.String(length=128), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("note", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["story_id"], ["stories.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("story_id", "asset_id", name="uq_story_assets_story_asset"),
    )
    op.create_index(op.f("ix_story_assets_space_id"), "story_assets", ["space_id"], unique=False)
    op.create_index(op.f("ix_story_assets_story_id"), "story_assets", ["story_id"], unique=False)
    op.create_index(op.f("ix_story_assets_asset_id"), "story_assets", ["asset_id"], unique=False)
    op.create_index(op.f("ix_story_assets_position"), "story_assets", ["position"], unique=False)
    op.create_index(op.f("ix_story_assets_created_at"), "story_assets", ["created_at"], unique=False)

    op.create_table(
        "story_documents",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("space_id", sa.String(length=64), nullable=False),
        sa.Column("story_id", sa.String(length=128), nullable=False),
        sa.Column("document_id", sa.String(length=128), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("note", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["story_id"], ["stories.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("story_id", "document_id", name="uq_story_documents_story_document"),
    )
    op.create_index(op.f("ix_story_documents_space_id"), "story_documents", ["space_id"], unique=False)
    op.create_index(op.f("ix_story_documents_story_id"), "story_documents", ["story_id"], unique=False)
    op.create_index(op.f("ix_story_documents_document_id"), "story_documents", ["document_id"], unique=False)
    op.create_index(op.f("ix_story_documents_position"), "story_documents", ["position"], unique=False)
    op.create_index(op.f("ix_story_documents_created_at"), "story_documents", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_story_documents_created_at"), table_name="story_documents")
    op.drop_index(op.f("ix_story_documents_position"), table_name="story_documents")
    op.drop_index(op.f("ix_story_documents_document_id"), table_name="story_documents")
    op.drop_index(op.f("ix_story_documents_story_id"), table_name="story_documents")
    op.drop_index(op.f("ix_story_documents_space_id"), table_name="story_documents")
    op.drop_table("story_documents")

    op.drop_index(op.f("ix_story_assets_created_at"), table_name="story_assets")
    op.drop_index(op.f("ix_story_assets_position"), table_name="story_assets")
    op.drop_index(op.f("ix_story_assets_asset_id"), table_name="story_assets")
    op.drop_index(op.f("ix_story_assets_story_id"), table_name="story_assets")
    op.drop_index(op.f("ix_story_assets_space_id"), table_name="story_assets")
    op.drop_table("story_assets")

    op.drop_index(op.f("ix_stories_deleted_at"), table_name="stories")
    op.drop_index(op.f("ix_stories_created_at"), table_name="stories")
    op.drop_index(op.f("ix_stories_cover_asset_id"), table_name="stories")
    op.drop_index(op.f("ix_stories_title"), table_name="stories")
    op.drop_index(op.f("ix_stories_created_by_user_id"), table_name="stories")
    op.drop_index(op.f("ix_stories_space_id"), table_name="stories")
    op.drop_table("stories")
