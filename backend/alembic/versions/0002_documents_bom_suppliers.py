"""Create parts, documents, bom_items, and suppliers tables.

Revision ID: 0002_documents_bom_suppliers
Revises: 0001_enable_pgvector
Create Date: 2026-12-27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_documents_bom_suppliers"
down_revision: Union[str, None] = "0001_enable_pgvector"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "parts",
        sa.Column("part_id", sa.String(length=32), nullable=False),
        sa.Column("part_name", sa.String(length=120), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("baseline_revision", sa.String(length=32), nullable=False),
        sa.Column("cad_metadata", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("part_id"),
        sa.UniqueConstraint("part_name"),
    )

    op.create_table(
        "documents",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("sanitized_filename", sa.String(length=255), nullable=False),
        sa.Column("folder_prefix", sa.String(length=32), nullable=False),
        sa.Column("part_tags", sa.JSON(), nullable=False),
        sa.Column("content_type", sa.String(length=128), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("storage_uri", sa.String(length=512), nullable=False),
        sa.Column("object_key", sa.String(length=512), nullable=False),
        sa.Column("uploaded_by", sa.String(length=128), nullable=False),
        sa.Column("allowed_roles", sa.JSON(), nullable=False),
        sa.Column("ingestion_status", sa.String(length=24), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), nullable=False),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("object_key"),
    )
    op.create_index("ix_documents_folder_prefix", "documents", ["folder_prefix"])
    op.create_index("ix_documents_sha256", "documents", ["sha256"])
    op.create_index("ix_documents_ingestion_status", "documents", ["ingestion_status"])

    op.create_table(
        "bom_items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("part_number", sa.String(length=64), nullable=False),
        sa.Column("part_name", sa.String(length=160), nullable=False),
        sa.Column("parent_part_number", sa.String(length=64), nullable=True),
        sa.Column("part_id", sa.String(length=32), nullable=True),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("material", sa.String(length=120), nullable=False),
        sa.Column("quantity", sa.Float(), nullable=False),
        sa.Column("vehicle_variants", sa.JSON(), nullable=False),
        sa.Column("tier1_supplier", sa.String(length=160), nullable=True),
        sa.Column("tier2_supplier", sa.String(length=160), nullable=True),
        sa.Column("revision", sa.String(length=32), nullable=False),
        sa.Column("unit_cost", sa.Float(), nullable=False),
        sa.Column("source_document_id", sa.String(length=36), nullable=True),
        sa.ForeignKeyConstraint(["part_id"], ["parts.part_id"]),
        sa.ForeignKeyConstraint(["source_document_id"], ["documents.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_bom_items_part_number", "bom_items", ["part_number"])
    op.create_index("ix_bom_items_part_id", "bom_items", ["part_id"])
    op.create_index("ix_bom_items_source_document_id", "bom_items", ["source_document_id"])

    op.create_table(
        "suppliers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("tier", sa.Integer(), nullable=False),
        sa.Column("is_single_source", sa.Boolean(), nullable=False),
        sa.Column("lead_time_days", sa.Integer(), nullable=False),
        sa.Column("ppap_level", sa.String(length=32), nullable=True),
        sa.Column("ppap_status", sa.String(length=40), nullable=False),
        sa.Column("parts_supplied", sa.JSON(), nullable=False),
        sa.Column("location", sa.String(length=160), nullable=True),
        sa.Column("risk_notes", sa.Text(), nullable=True),
        sa.Column("source_document_id", sa.String(length=36), nullable=True),
        sa.ForeignKeyConstraint(["source_document_id"], ["documents.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_suppliers_name", "suppliers", ["name"])
    op.create_index("ix_suppliers_source_document_id", "suppliers", ["source_document_id"])


def downgrade() -> None:
    op.drop_table("suppliers")
    op.drop_table("bom_items")
    op.drop_table("documents")
    op.drop_table("parts")
