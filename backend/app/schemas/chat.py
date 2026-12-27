from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class Citation(BaseModel):
    document_id: str
    filename: str
    folder_prefix: str
    location_label: str
    excerpt: str
    score: float


class EcrPatchSuggestion(BaseModel):
    target_document_id: Optional[str] = None
    target_filename: Optional[str] = None
    section: str
    before: str
    after: str
    rationale: str


class ChatMessageRequest(BaseModel):
    conversation_id: Optional[str] = None
    session_id: Optional[str] = None
    message: str = Field(min_length=1, max_length=4000)
    mode: Literal["ask", "ecr_assist"] = "ask"
    folder_filter: Optional[str] = None
    part_filter: Optional[str] = None
    active_ecr_doc_id: Optional[str] = None

    @field_validator("message")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message must not be empty.")
        return cleaned


class ChatMessageItem(BaseModel):
    id: str
    conversation_id: str
    direction: Literal["user", "assistant"]
    mode: Literal["ask", "ecr_assist"]
    content: str
    citations: List[Citation] = Field(default_factory=list)
    suggested_ecr_patch: Optional[EcrPatchSuggestion] = None
    created_at: datetime


class ChatMessageResponse(BaseModel):
    conversation_id: str
    session_id: str
    message_id: str
    answer: str
    mode: Literal["ask", "ecr_assist"]
    citations: List[Citation] = Field(default_factory=list)
    suggested_ecr_patch: Optional[EcrPatchSuggestion] = None
    created_at: datetime


class ConversationSummary(BaseModel):
    conversation_id: str
    session_id: str
    title: str
    updated_at: datetime


class ConversationDetailResponse(BaseModel):
    conversation_id: str
    session_id: str
    title: str
    messages: List[ChatMessageItem]


class ApplyEcrPatchRequest(BaseModel):
    target_document_id: str
    ecr_id: Optional[str] = None
    section: str = Field(min_length=1)
    before: str = ""
    after: str = Field(min_length=1)
    rationale: str = Field(min_length=1)


class ApplyEcrPatchResponse(BaseModel):
    document_id: str
    filename: str
    version: int
    folder_prefix: str
    indexed_chunks: int
    ecr_id: Optional[str] = None
    ecr_revision: Optional[int] = None


class ReindexResponse(BaseModel):
    document_id: str
    indexed_chunks: int
    ingestion_status: str
