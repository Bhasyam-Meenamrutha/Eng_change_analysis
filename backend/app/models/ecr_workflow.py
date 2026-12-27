from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class EcrRecord(Base):
    __tablename__ = "ecr_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    ecr_number: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    part_id: Mapped[Optional[str]] = mapped_column(
        String(32), ForeignKey("parts.part_id"), index=True, nullable=True
    )
    requested_part_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    scope_status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    status: Mapped[str] = mapped_column(String(40), index=True, nullable=False, default="DRAFT")
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    active_document_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("documents.id"), nullable=True
    )
    revision_history_json: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    active_analysis_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    proposed_parameters_json: Mapped[Dict[str, float]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    preliminary_risk_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    preliminary_risk_level: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    readiness_indicator: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    preliminary_risk_breakdown_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON, nullable=True
    )
    fix_decisions_json: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    last_return_comment_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON, nullable=True
    )
    created_by: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


class AgentRun(Base):
    __tablename__ = "agent_runs"
    __table_args__ = (
        Index("ix_agent_runs_ecr_rev_agent", "ecr_id", "revision", "agent_name"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    ecr_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ecr_records.id"), index=True, nullable=False
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    pipeline_stage: Mapped[str] = mapped_column(String(16), nullable=False)
    agent_name: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    input_snapshot_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    output_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    token_usage_json: Mapped[Dict[str, int]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    triggered_by: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class WorkflowTransition(Base):
    __tablename__ = "workflow_transitions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    ecr_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ecr_records.id"), index=True, nullable=False
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    from_status: Mapped[str] = mapped_column(String(40), nullable=False)
    to_status: Mapped[str] = mapped_column(String(40), nullable=False)
    actor_username: Mapped[str] = mapped_column(String(128), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
