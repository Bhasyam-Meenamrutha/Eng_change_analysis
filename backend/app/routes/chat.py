import hashlib
import uuid
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.roles import Role
from app.core.security import validate_request_origin
from app.db.session import get_db
from app.models.chat import ChatConversation, ChatMessage
from app.models.document import Document
from app.models.ecr_workflow import EcrRecord
from app.routes.auth import get_current_user, require_roles
from app.schemas.auth import UserProfile
from app.schemas.chat import (
    ApplyEcrPatchRequest,
    ApplyEcrPatchResponse,
    ChatMessageItem,
    ChatMessageRequest,
    ChatMessageResponse,
    Citation,
    ConversationDetailResponse,
    ConversationSummary,
    EcrPatchSuggestion,
    ReindexResponse,
)
from app.services.bigquery_audit import ChatAuditLogger
from app.services.chat_generator import ChatGenerator
from app.services.folder_rbac import can_upload_to_folder
from app.services.indexing_service import IndexingService
from app.services.rag_retriever import RagContextPort
from app.services.storage import StorageProvider, build_object_key
from app.services.workflow_service import append_revision, ensure_role1_editable

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat/messages", response_model=ChatMessageResponse)
def send_chat_message(
    body: ChatMessageRequest,
    request: Request,
    current_user: UserProfile = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatMessageResponse:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)

    now = datetime.now(timezone.utc)
    conversation: ChatConversation | None = None
    if body.conversation_id:
        conversation = db.get(ChatConversation, body.conversation_id)
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found.",
            )
        if conversation.username != current_user.username:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot access another user's conversation.",
            )
        conversation.updated_at = now
    else:
        conversation = ChatConversation(
            conversation_id=str(uuid.uuid4()),
            session_id=body.session_id or str(uuid.uuid4()),
            username=current_user.username,
            role=current_user.role.value,
            title=body.message[:80],
            created_at=now,
            updated_at=now,
        )
        db.add(conversation)
        db.flush()

    user_msg = ChatMessage(
        id=str(uuid.uuid4()),
        conversation_id=conversation.conversation_id,
        direction="user",
        mode=body.mode,
        content=body.message,
        citations_json=[],
        suggested_ecr_patch_json=None,
        created_at=now,
    )
    db.add(user_msg)

    retriever: RagContextPort = request.app.state.rag_retriever
    retrieved = retriever.retrieve(
        db=db,
        query=body.message,
        role=current_user.role.value,
        folder_filter=body.folder_filter,
        part_filter=body.part_filter,
        top_k=8,
    )

    active_ecr_filename = None
    if body.active_ecr_doc_id:
        ecr_doc = db.get(Document, body.active_ecr_doc_id)
        if ecr_doc and not ecr_doc.is_deleted:
            active_ecr_filename = ecr_doc.filename

    generator: ChatGenerator = request.app.state.chat_generator
    answer_text, patch = generator.generate(
        question=body.message,
        mode=body.mode,
        chunks=retrieved,
        active_ecr_doc_id=body.active_ecr_doc_id,
        active_ecr_filename=active_ecr_filename,
    )

    citations = [c.to_citation() for c in retrieved[:6]]
    assistant_msg = ChatMessage(
        id=str(uuid.uuid4()),
        conversation_id=conversation.conversation_id,
        direction="assistant",
        mode=body.mode,
        content=answer_text,
        citations_json=[c.model_dump() for c in citations],
        suggested_ecr_patch_json=patch.model_dump() if patch else None,
        created_at=datetime.now(timezone.utc),
    )
    db.add(assistant_msg)
    db.commit()

    audit_logger: ChatAuditLogger = request.app.state.chat_audit_logger
    audit_logger.log_turn(
        username=current_user.username,
        question=body.message,
        answer=answer_text,
        conversation_id=conversation.conversation_id,
        session_id=conversation.session_id,
    )

    return ChatMessageResponse(
        conversation_id=conversation.conversation_id,
        session_id=conversation.session_id,
        message_id=assistant_msg.id,
        answer=answer_text,
        mode=body.mode,
        citations=citations,
        suggested_ecr_patch=patch,
        created_at=assistant_msg.created_at,
    )


@router.get("/chat/conversations", response_model=List[ConversationSummary])
def list_conversations(
    current_user: UserProfile = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[ConversationSummary]:
    rows = db.scalars(
        select(ChatConversation)
        .where(ChatConversation.username == current_user.username)
        .order_by(ChatConversation.updated_at.desc())
    ).all()
    return [
        ConversationSummary(
            conversation_id=c.conversation_id,
            session_id=c.session_id,
            title=c.title,
            updated_at=c.updated_at,
        )
        for c in rows
    ]


@router.get(
    "/chat/conversations/{conversation_id}",
    response_model=ConversationDetailResponse,
)
def get_conversation(
    conversation_id: str,
    current_user: UserProfile = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationDetailResponse:
    conv = db.get(ChatConversation, conversation_id)
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    if conv.username != current_user.username:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot access another user's conversation.",
        )
    msgs = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conversation_id)
        .order_by(ChatMessage.created_at.asc())
    ).all()
    return ConversationDetailResponse(
        conversation_id=conv.conversation_id,
        session_id=conv.session_id,
        title=conv.title,
        messages=[
            ChatMessageItem(
                id=m.id,
                conversation_id=m.conversation_id,
                direction=m.direction,  # type: ignore[arg-type]
                mode=m.mode,  # type: ignore[arg-type]
                content=m.content,
                citations=[Citation(**c) for c in (m.citations_json or [])],
                suggested_ecr_patch=(
                    EcrPatchSuggestion(**m.suggested_ecr_patch_json)
                    if m.suggested_ecr_patch_json
                    else None
                ),
                created_at=m.created_at,
            )
            for m in msgs
        ],
    )


@router.post("/chat/ecr-patch/apply", response_model=ApplyEcrPatchResponse)
def apply_ecr_patch(
    body: ApplyEcrPatchRequest,
    request: Request,
    current_user: UserProfile = Depends(require_roles(Role.DESIGN_ENGINEER)),
    db: Session = Depends(get_db),
) -> ApplyEcrPatchResponse:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)

    target = db.get(Document, body.target_document_id)
    if not target or target.is_deleted or target.folder_prefix != "ecr":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target ECR document not found in ecr/.",
        )

    linked_ecr: EcrRecord | None = None
    if body.ecr_id:
        linked_ecr = db.get(EcrRecord, body.ecr_id)
        if not linked_ecr:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"ECR '{body.ecr_id}' not found.",
            )
        ensure_role1_editable(linked_ecr)

    base_text = (target.extracted_text or "").rstrip()
    patch_block = (
        f"\n\n## Revision Update ({body.section})\n"
        f"- **Previous**: {body.before or 'N/A'}\n"
        f"- **Updated**: {body.after}\n"
        f"- **Rationale**: {body.rationale}\n"
        f"- **Applied By**: {current_user.username}\n"
    )
    new_text = base_text + patch_block
    raw_bytes = new_text.encode("utf-8")

    max_ver = db.scalar(
        select(func.max(Document.version)).where(
            Document.folder_prefix == "ecr",
            Document.sanitized_filename == target.sanitized_filename,
        )
    )
    next_version = int(max_ver or 1) + 1
    new_doc_id = str(uuid.uuid4())
    object_key = build_object_key("ecr", new_doc_id, target.sanitized_filename)

    storage: StorageProvider = request.app.state.storage_provider
    storage_uri = storage.put_bytes(object_key, raw_bytes, "text/markdown")
    now = datetime.now(timezone.utc)

    revised = Document(
        id=new_doc_id,
        filename=target.filename,
        sanitized_filename=target.sanitized_filename,
        folder_prefix="ecr",
        part_tags=list(target.part_tags or ["ALL"]),
        content_type="text/markdown",
        size_bytes=len(raw_bytes),
        sha256=hashlib.sha256(raw_bytes).hexdigest(),
        storage_uri=storage_uri,
        object_key=object_key,
        uploaded_by=current_user.username,
        allowed_roles=[r.value for r in Role],
        ingestion_status="INDEXED",
        error_message=None,
        version=next_version,
        is_deleted=False,
        extracted_text=new_text,
        created_at=now,
        updated_at=now,
    )
    db.add(revised)
    ecr_rev: int | None = None
    if linked_ecr is not None:
        db.flush()
        ecr_rev = append_revision(
            ecr=linked_ecr,
            document_id=revised.id,
            filename=revised.filename,
            summary=f"RAG Chat patch applied ({body.section}): {body.after[:120]}",
            source="rag_chat_patch",
            actor_username=current_user.username,
        )
    db.commit()
    db.refresh(revised)

    indexing: IndexingService = request.app.state.indexing_service
    indexed_chunks = indexing.index_document(db, revised.id)

    return ApplyEcrPatchResponse(
        document_id=revised.id,
        filename=revised.filename,
        version=revised.version,
        folder_prefix=revised.folder_prefix,
        indexed_chunks=indexed_chunks,
        ecr_id=linked_ecr.id if linked_ecr else None,
        ecr_revision=ecr_rev,
    )


@router.post("/documents/{document_id}/reindex", response_model=ReindexResponse)
def reindex_document(
    document_id: str,
    request: Request,
    current_user: UserProfile = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReindexResponse:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)

    doc = db.get(Document, document_id)
    if not doc or doc.is_deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )
    if not can_upload_to_folder(current_user.role, doc.folder_prefix):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{current_user.role.value}' cannot reindex '{doc.folder_prefix}/'.",
        )

    indexing: IndexingService = request.app.state.indexing_service
    count = indexing.index_document(db, doc.id)
    return ReindexResponse(
        document_id=doc.id,
        indexed_chunks=count,
        ingestion_status=doc.ingestion_status,
    )
