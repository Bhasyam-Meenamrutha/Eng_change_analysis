from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CcbComment(Base):
    __tablename__ = "ccb_comments"
    __table_args__ = (
        Index("ix_ccb_comments_ecr_rev", "ecr_id", "revision"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    ecr_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ecr_records.id"), index=True, nullable=False
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    section_key: Mapped[str] = mapped_column(
        String(40), nullable=False, default="overall"
    )
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    is_edited: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    edit_history_json: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    author_username: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class CcbDecision(Base):
    __tablename__ = "ccb_decisions"
    __table_args__ = (
        Index("ix_ccb_decisions_ecr_rev", "ecr_id", "revision"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    ecr_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ecr_records.id"), index=True, nullable=False
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    decision: Mapped[str] = mapped_column(String(40), nullable=False)
    target_role: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    from_status: Mapped[str] = mapped_column(String(40), nullable=False)
    to_status: Mapped[str] = mapped_column(String(40), nullable=False)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    override_acknowledged: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    override_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    override_triggers_json: Mapped[List[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    actor_username: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
