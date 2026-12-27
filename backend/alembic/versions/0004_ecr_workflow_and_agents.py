"""Create ecr_records, agent_runs, and workflow_transitions tables.

Revision ID: 0004_ecr_workflow_and_agents
Revises: 0003_rag_chunks_and_chat
Create Date: 2026-12-27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_ecr_workflow_and_agents"
down_revision: Union[str, None] = "0003_rag_chunks_and_chat"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ecr_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("ecr_number", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("part_id", sa.String(length=32), nullable=True),
        sa.Column("requested_part_name", sa.String(length=128), nullable=True),
        sa.Column("scope_status", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("active_document_id", sa.String(length=36), nullable=True),
        sa.Column("revision_history_json", sa.JSON(), nullable=False),
        sa.Column("active_analysis_id", sa.String(length=64), nullable=True),
        sa.Column("proposed_parameters_json", sa.JSON(), nullable=False),
        sa.Column("preliminary_risk_score", sa.Integer(), nullable=True),
        sa.Column("preliminary_risk_level", sa.String(length=16), nullable=True),
        sa.Column("readiness_indicator", sa.String(length=24), nullable=True),
        sa.Column("preliminary_risk_breakdown_json", sa.JSON(), nullable=True),
        sa.Column("fix_decisions_json", sa.JSON(), nullable=False),
        sa.Column("last_return_comment_json", sa.JSON(), nullable=True),
        sa.Column("created_by", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["active_document_id"], ["documents.id"]),
        sa.ForeignKeyConstraint(["part_id"], ["parts.part_id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ecr_number"),
    )
    op.create_index("ix_ecr_records_status", "ecr_records", ["status"])
    op.create_index("ix_ecr_records_part_id", "ecr_records", ["part_id"])
    op.create_index("ix_ecr_records_ecr_number", "ecr_records", ["ecr_number"])

    op.create_table(
        "agent_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("ecr_id", sa.String(length=36), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("pipeline_stage", sa.String(length=16), nullable=False),
        sa.Column("agent_name", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=False),
        sa.Column("input_snapshot_json", sa.JSON(), nullable=False),
        sa.Column("output_json", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("token_usage_json", sa.JSON(), nullable=False),
        sa.Column("triggered_by", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["ecr_id"], ["ecr_records.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agent_runs_ecr_id", "agent_runs", ["ecr_id"])
    op.create_index(
        "ix_agent_runs_ecr_rev_agent",
        "agent_runs",
        ["ecr_id", "revision", "agent_name"],
    )

    op.create_table(
        "workflow_transitions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("ecr_id", sa.String(length=36), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("from_status", sa.String(length=40), nullable=False),
        sa.Column("to_status", sa.String(length=40), nullable=False),
        sa.Column("actor_username", sa.String(length=128), nullable=False),
        sa.Column("actor_role", sa.String(length=32), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["ecr_id"], ["ecr_records.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_workflow_transitions_ecr_id", "workflow_transitions", ["ecr_id"]
    )


def downgrade() -> None:
    op.drop_table("workflow_transitions")
    op.drop_table("agent_runs")
    op.drop_table("ecr_records")
