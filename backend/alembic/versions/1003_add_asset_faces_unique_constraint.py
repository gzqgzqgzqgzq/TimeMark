"""add unique constraint on asset_faces (space_id, asset_id, cluster_id, figure_id)

Revision ID: 1003_add_asset_faces_unique_constraint
Revises: 1002_add_relation_tables
Create Date: 2026-04-23 22:30:00

English:
The on_conflict_do_update in sync_service.py requires a UNIQUE constraint on
(space_id, asset_id, cluster_id, figure_id) but the baseline migration
(1000) omitted it. This migration repairs the gap.

Steps:
1) Deduplicate existing rows (keep the row with the smallest id per group).
2) Create the UNIQUE index.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "1003_add_asset_faces_unique_constraint"
down_revision = "1002_add_relation_tables"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name

    if dialect == "sqlite":
        op.execute(
            sa.text(
                """
                DELETE FROM asset_faces
                WHERE figure_id IS NOT NULL AND figure_id != ''
                  AND id NOT IN (
                    SELECT MIN(id)
                    FROM asset_faces
                    WHERE figure_id IS NOT NULL AND figure_id != ''
                    GROUP BY space_id, asset_id, cluster_id, figure_id
                  );
                """
            )
        )

        op.execute(
            sa.text(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS uq_asset_faces_space_asset_cluster_figure
                ON asset_faces (space_id, asset_id, cluster_id, figure_id);
                """
            )
        )
    else:
        op.execute(
            sa.text(
                """
                DELETE FROM asset_faces
                WHERE figure_id IS NOT NULL AND figure_id != ''
                  AND id NOT IN (
                    SELECT MIN(id)
                    FROM asset_faces
                    WHERE figure_id IS NOT NULL AND figure_id != ''
                    GROUP BY space_id, asset_id, cluster_id, figure_id
                  );
                """
            )
        )

        op.create_unique_constraint(
            "uq_asset_faces_space_asset_cluster_figure",
            "asset_faces",
            ["space_id", "asset_id", "cluster_id", "figure_id"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name

    if dialect == "sqlite":
        op.execute(sa.text("DROP INDEX IF EXISTS uq_asset_faces_space_asset_cluster_figure;"))
    else:
        op.drop_constraint(
            "uq_asset_faces_space_asset_cluster_figure",
            "asset_faces",
            type_="unique",
        )
