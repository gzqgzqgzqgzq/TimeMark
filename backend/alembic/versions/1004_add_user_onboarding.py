"""add user_onboarding table for per-user progress tracking

Revision ID: 1004_add_user_onboarding
Revises: 1003_add_asset_faces_unique_constraint
Create Date: 2026-05-01 12:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "1004_add_user_onboarding"
down_revision = "1003_add_asset_faces_unique_constraint"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "user_onboarding",
        sa.Column("user_id", sa.String(length=64), nullable=False),
        sa.Column("step1_capture", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("step2_organize", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("step3_search", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("step4_stories", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("step5_people", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("user_id"),
    )


def downgrade() -> None:
    op.drop_table("user_onboarding")
