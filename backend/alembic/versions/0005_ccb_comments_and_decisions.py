"""Create ccb_comments and ccb_decisions tables.

Revision ID: 0005_ccb_comments_and_decisions
Revises: 0004_ecr_workflow_and_agents
Create Date: 2026-12-28
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_ccb_comments_and_decisions"
down_revision: Union[str, None] = "0004_ecr_workflow_and_agents"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ccb_comments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("ecr_id", sa.String(length=36), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("section_key", sa.String(length=40), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("is_edited", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("edit_history_json", sa.JSON(), nullable=False),
        sa.Column("author_username", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["ecr_id"], ["ecr_records.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ccb_comments_ecr_id", "ccb_comments", ["ecr_id"])
    op.create_index("ix_ccb_comments_ecr_rev", "ccb_comments", ["ecr_id", "revision"])

    op.create_table(
        "ccb_decisions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("ecr_id", sa.String(length=36), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("decision", sa.String(length=40), nullable=False),
        sa.Column("target_role", sa.String(length=32), nullable=True),
        sa.Column("from_status", sa.String(length=40), nullable=False),
        sa.Column("to_status", sa.String(length=40), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column(
            "override_acknowledged", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column("override_reason", sa.Text(), nullable=True),
        sa.Column("override_triggers_json", sa.JSON(), nullable=False),
        sa.Column("actor_username", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["ecr_id"], ["ecr_records.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ccb_decisions_ecr_id", "ccb_decisions", ["ecr_id"])
    op.create_index("ix_ccb_decisions_ecr_rev", "ccb_decisions", ["ecr_id", "revision"])


def downgrade() -> None:
    op.drop_table("ccb_decisions")
    op.drop_table("ccb_comments")
