from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

CcbSectionKey = Literal[
    "overall",
    "executive_summary",
    "change_request",
    "cad_bom",
    "supplier",
    "manufacturing",
    "cost_risk",
    "audit_timeline",
]

CcbDecisionType = Literal[
    "APPROVE",
    "HOLD",
    "REJECT",
    "SEND_BACK_TO_DESIGN_ENGINEER",
    "SEND_BACK_TO_MANAGER",
]

CcbQueueBucket = Literal["awaiting_ccb", "returned", "finalized", "all"]


class CcbCommentCreateRequest(BaseModel):
    section_key: CcbSectionKey = "overall"
    comment: str = Field(max_length=4000)

    @field_validator("comment")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Comment must not be empty.")
        return cleaned


class CcbCommentUpdateRequest(BaseModel):
    comment: str = Field(max_length=4000)

    @field_validator("comment")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Comment must not be empty.")
        return cleaned


class CcbCommentEditHistoryEntry(BaseModel):
    previous_comment: str
    edited_by: str
    edited_at: str


class CcbCommentPublicRecord(BaseModel):
    """Read-only projection exposed to Role 1 & Role 2 (strips edit_history)."""

    id: str
    ecr_id: str
    revision: int
    section_key: CcbSectionKey
    comment: str
    is_edited: bool
    author_username: str
    created_at: datetime
    updated_at: datetime


class CcbCommentRecord(CcbCommentPublicRecord):
    """Full CCB comment record exposed strictly to chief_engineer."""

    is_editable: bool
    edit_history: List[CcbCommentEditHistoryEntry] = Field(default_factory=list)


class CcbDecisionRequest(BaseModel):
    decision: CcbDecisionType
    comment: Optional[str] = Field(default=None, max_length=4000)
    override_acknowledged: bool = False


class CcbDecisionRecord(BaseModel):
    id: str
    ecr_id: str
    revision: int
    decision: CcbDecisionType
    target_role: Optional[str] = None
    from_status: str
    to_status: str
    comment: Optional[str] = None
    override_acknowledged: bool = False
    override_reason: Optional[str] = None
    override_triggers: List[str] = Field(default_factory=list)
    actor_username: str
    created_at: datetime


class CcbQueueCounts(BaseModel):
    awaiting_ccb: int
    returned: int
    finalized: int
    all: int


class CcbQueueResponse(BaseModel):
    bucket: CcbQueueBucket
    counts: CcbQueueCounts
    items: List[Dict[str, Any]] = Field(default_factory=list)


class ConsolidatedEcrPackage(BaseModel):
    ecr: Dict[str, Any]
    sections: Dict[str, Any]
    requires_override: bool
    override_triggers: List[str] = Field(default_factory=list)
    can_decide: bool
    allowed_decisions: List[CcbDecisionType] = Field(default_factory=list)
    ccb_comments: List[CcbCommentRecord] = Field(default_factory=list)
    ccb_decisions: List[CcbDecisionRecord] = Field(default_factory=list)
    latest_ccb_decision: Optional[CcbDecisionRecord] = None


class CcbDecisionResponse(BaseModel):
    decision: CcbDecisionRecord
    package: ConsolidatedEcrPackage
