"""add person relation + document_people tables

Revision ID: 1002_add_relation_tables
Revises: 1001_add_story_tables
Create Date: 2026-04-23 19:40:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "1002_add_relation_tables"
down_revision = "1001_add_story_tables"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("space_members", sa.Column("self_person_id", sa.String(length=128), nullable=True))
    op.create_index(op.f("ix_space_members_self_person_id"), "space_members", ["self_person_id"], unique=False)
    with op.batch_alter_table("space_members") as batch_op:
        batch_op.create_foreign_key("fk_space_members_self_person_id_people", "people", ["self_person_id"], ["id"])

    op.create_table(
        "document_people",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("space_id", sa.String(length=64), nullable=False),
        sa.Column("document_id", sa.String(length=128), nullable=False),
        sa.Column("person_id", sa.String(length=128), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False, server_default="asset"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("meta_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"]),
        sa.ForeignKeyConstraint(["person_id"], ["people.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("document_id", "person_id", "source", name="uq_document_people_doc_person_source"),
    )
    op.create_index(op.f("ix_document_people_space_id"), "document_people", ["space_id"], unique=False)
    op.create_index(op.f("ix_document_people_document_id"), "document_people", ["document_id"], unique=False)
    op.create_index(op.f("ix_document_people_person_id"), "document_people", ["person_id"], unique=False)
    op.create_index(op.f("ix_document_people_source"), "document_people", ["source"], unique=False)
    op.create_index(op.f("ix_document_people_created_at"), "document_people", ["created_at"], unique=False)

    op.create_table(
        "person_relations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("space_id", sa.String(length=64), nullable=False),
        sa.Column("src_person_id", sa.String(length=128), nullable=False),
        sa.Column("relation_type", sa.String(length=64), nullable=False),
        sa.Column("dst_person_id", sa.String(length=128), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False, server_default="manual"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("note", sa.Text(), nullable=False, server_default=""),
        sa.Column("metadata_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_by_user_id", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["src_person_id"], ["people.id"]),
        sa.ForeignKeyConstraint(["dst_person_id"], ["people.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("space_id", "src_person_id", "relation_type", "dst_person_id", name="uq_person_relations_space_src_rel_dst"),
    )
    op.create_index(op.f("ix_person_relations_space_id"), "person_relations", ["space_id"], unique=False)
    op.create_index(op.f("ix_person_relations_src_person_id"), "person_relations", ["src_person_id"], unique=False)
    op.create_index(op.f("ix_person_relations_relation_type"), "person_relations", ["relation_type"], unique=False)
    op.create_index(op.f("ix_person_relations_dst_person_id"), "person_relations", ["dst_person_id"], unique=False)
    op.create_index(op.f("ix_person_relations_source"), "person_relations", ["source"], unique=False)
    op.create_index(op.f("ix_person_relations_created_by_user_id"), "person_relations", ["created_by_user_id"], unique=False)
    op.create_index(op.f("ix_person_relations_created_at"), "person_relations", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_person_relations_created_at"), table_name="person_relations")
    op.drop_index(op.f("ix_person_relations_created_by_user_id"), table_name="person_relations")
    op.drop_index(op.f("ix_person_relations_source"), table_name="person_relations")
    op.drop_index(op.f("ix_person_relations_dst_person_id"), table_name="person_relations")
    op.drop_index(op.f("ix_person_relations_relation_type"), table_name="person_relations")
    op.drop_index(op.f("ix_person_relations_src_person_id"), table_name="person_relations")
    op.drop_index(op.f("ix_person_relations_space_id"), table_name="person_relations")
    op.drop_table("person_relations")

    op.drop_index(op.f("ix_document_people_created_at"), table_name="document_people")
    op.drop_index(op.f("ix_document_people_source"), table_name="document_people")
    op.drop_index(op.f("ix_document_people_person_id"), table_name="document_people")
    op.drop_index(op.f("ix_document_people_document_id"), table_name="document_people")
    op.drop_index(op.f("ix_document_people_space_id"), table_name="document_people")
    op.drop_table("document_people")

    with op.batch_alter_table("space_members") as batch_op:
        batch_op.drop_constraint("fk_space_members_self_person_id_people", type_="foreignkey")
    op.drop_index(op.f("ix_space_members_self_person_id"), table_name="space_members")
    op.drop_column("space_members", "self_person_id")
