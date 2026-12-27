import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.schemas import (
    AgentRunSummary,
    EcrDetailResponse,
    EcrListItem,
    FixDecisionRecord,
    ManagerCommentRecord,
    RevisionHistoryItem,
    RiskScoreBreakdown,
    WorkflowTransitionItem,
)
from app.core.roles import Role
from app.models.ccb import CcbComment
from app.models.document import Document
from app.models.ecr_workflow import AgentRun, EcrRecord, WorkflowTransition
from app.models.part import Part
from app.schemas.ccb import CcbCommentPublicRecord


class EcrStatus(str, Enum):
    DRAFT = "DRAFT"
    ROLE1_RUNNING = "ROLE1_RUNNING"
    ROLE1_READY = "ROLE1_READY"
    SUBMITTED_TO_MANAGER = "SUBMITTED_TO_MANAGER"
    ROLE2_RUNNING = "ROLE2_RUNNING"
    ROLE2_READY = "ROLE2_READY"
    SUBMITTED_TO_CCB = "SUBMITTED_TO_CCB"
    RETURNED_TO_DESIGN_ENGINEER = "RETURNED_TO_DESIGN_ENGINEER"
    RETURNED_TO_MANAGER = "RETURNED_TO_MANAGER"
    APPROVED = "APPROVED"
    ON_HOLD = "ON_HOLD"
    REJECTED = "REJECTED"


EDITABLE_ROLE1_STATUSES: Set[str] = {
    EcrStatus.DRAFT.value,
    EcrStatus.ROLE1_READY.value,
    EcrStatus.RETURNED_TO_DESIGN_ENGINEER.value,
}

COMMENT_REQUIRED_TARGET_STATUSES: Set[str] = {
    EcrStatus.RETURNED_TO_DESIGN_ENGINEER.value,
    EcrStatus.RETURNED_TO_MANAGER.value,
    EcrStatus.ON_HOLD.value,
    EcrStatus.REJECTED.value,
}

# Authoritative 12-state workflow transition matrix shared across BL-007, BL-008, BL-009.
# Maps (from_status, to_status) -> set of allowed Role values.
ALLOWED_TRANSITIONS: Dict[Tuple[str, str], Set[str]] = {
    # Role 1: Design Engineer
    (EcrStatus.DRAFT.value, EcrStatus.ROLE1_RUNNING.value): {Role.DESIGN_ENGINEER.value},
    (EcrStatus.ROLE1_RUNNING.value, EcrStatus.ROLE1_READY.value): {Role.DESIGN_ENGINEER.value},
    (EcrStatus.ROLE1_RUNNING.value, EcrStatus.DRAFT.value): {Role.DESIGN_ENGINEER.value},
    (EcrStatus.ROLE1_RUNNING.value, EcrStatus.RETURNED_TO_DESIGN_ENGINEER.value): {
        Role.DESIGN_ENGINEER.value
    },
    (EcrStatus.ROLE1_READY.value, EcrStatus.ROLE1_RUNNING.value): {Role.DESIGN_ENGINEER.value},
    (EcrStatus.ROLE1_READY.value, EcrStatus.SUBMITTED_TO_MANAGER.value): {
        Role.DESIGN_ENGINEER.value
    },
    (EcrStatus.RETURNED_TO_DESIGN_ENGINEER.value, EcrStatus.ROLE1_RUNNING.value): {
        Role.DESIGN_ENGINEER.value
    },
    # Role 2: Engineering Manager (extended in BL-008)
    (EcrStatus.SUBMITTED_TO_MANAGER.value, EcrStatus.ROLE2_RUNNING.value): {
        Role.ENGINEERING_MANAGER.value
    },
    (EcrStatus.SUBMITTED_TO_MANAGER.value, EcrStatus.RETURNED_TO_DESIGN_ENGINEER.value): {
        Role.ENGINEERING_MANAGER.value
    },
    (EcrStatus.ROLE2_RUNNING.value, EcrStatus.ROLE2_READY.value): {
        Role.ENGINEERING_MANAGER.value
    },
    (EcrStatus.ROLE2_RUNNING.value, EcrStatus.SUBMITTED_TO_MANAGER.value): {
        Role.ENGINEERING_MANAGER.value
    },
    (EcrStatus.ROLE2_RUNNING.value, EcrStatus.RETURNED_TO_MANAGER.value): {
        Role.ENGINEERING_MANAGER.value
    },
    (EcrStatus.ROLE2_READY.value, EcrStatus.ROLE2_RUNNING.value): {
        Role.ENGINEERING_MANAGER.value
    },
    (EcrStatus.ROLE2_READY.value, EcrStatus.RETURNED_TO_DESIGN_ENGINEER.value): {
        Role.ENGINEERING_MANAGER.value
    },
    (EcrStatus.ROLE2_READY.value, EcrStatus.SUBMITTED_TO_CCB.value): {
        Role.ENGINEERING_MANAGER.value
    },
    (EcrStatus.RETURNED_TO_MANAGER.value, EcrStatus.ROLE2_RUNNING.value): {
        Role.ENGINEERING_MANAGER.value
    },
    (EcrStatus.RETURNED_TO_MANAGER.value, EcrStatus.RETURNED_TO_DESIGN_ENGINEER.value): {
        Role.ENGINEERING_MANAGER.value
    },
    # Role 3: Chief Engineer / CCB (extended in BL-009)
    (EcrStatus.SUBMITTED_TO_CCB.value, EcrStatus.APPROVED.value): {Role.CHIEF_ENGINEER.value},
    (EcrStatus.SUBMITTED_TO_CCB.value, EcrStatus.ON_HOLD.value): {Role.CHIEF_ENGINEER.value},
    (EcrStatus.SUBMITTED_TO_CCB.value, EcrStatus.REJECTED.value): {Role.CHIEF_ENGINEER.value},
    (EcrStatus.SUBMITTED_TO_CCB.value, EcrStatus.RETURNED_TO_DESIGN_ENGINEER.value): {
        Role.CHIEF_ENGINEER.value
    },
    (EcrStatus.SUBMITTED_TO_CCB.value, EcrStatus.RETURNED_TO_MANAGER.value): {
        Role.CHIEF_ENGINEER.value
    },
    (EcrStatus.ON_HOLD.value, EcrStatus.APPROVED.value): {Role.CHIEF_ENGINEER.value},
    (EcrStatus.ON_HOLD.value, EcrStatus.REJECTED.value): {Role.CHIEF_ENGINEER.value},
    (EcrStatus.ON_HOLD.value, EcrStatus.RETURNED_TO_DESIGN_ENGINEER.value): {
        Role.CHIEF_ENGINEER.value
    },
    (EcrStatus.ON_HOLD.value, EcrStatus.RETURNED_TO_MANAGER.value): {
        Role.CHIEF_ENGINEER.value
    },
}


def validate_transition(from_status: str, to_status: str, actor_role: str) -> None:
    """Validate that (from_status -> to_status) is legal and permitted for actor_role."""
    valid_states = {s.value for s in EcrStatus}
    if to_status not in valid_states:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Unknown target status '{to_status}'.",
        )
    allowed_roles = ALLOWED_TRANSITIONS.get((from_status, to_status))
    if allowed_roles is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Illegal workflow transition from '{from_status}' to '{to_status}'.",
        )
    if actor_role not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Role '{actor_role}' is not authorized to transition "
                f"from '{from_status}' to '{to_status}'."
            ),
        )


def log_creation_transition(
    db: Session,
    ecr: EcrRecord,
    actor_username: str,
    actor_role: str,
    comment: Optional[str] = "ECR draft created.",
) -> WorkflowTransition:
    entry = WorkflowTransition(
        id=str(uuid.uuid4()),
        ecr_id=ecr.id,
        revision=ecr.revision,
        from_status="NONE",
        to_status=ecr.status,
        actor_username=actor_username,
        actor_role=actor_role,
        comment=comment,
        created_at=datetime.now(timezone.utc),
    )
    db.add(entry)
    return entry


def transition_ecr(
    db: Session,
    ecr: EcrRecord,
    to_status: str,
    actor_username: str,
    actor_role: str,
    comment: Optional[str] = None,
    allow_system_rollback: bool = False,
) -> WorkflowTransition:
    """Execute a validated workflow transition and append an immutable audit row."""
    from_status = ecr.status
    if not allow_system_rollback:
        validate_transition(from_status, to_status, actor_role)
    cleaned_comment = comment.strip() if comment else None
    if (
        not allow_system_rollback
        and to_status in COMMENT_REQUIRED_TARGET_STATUSES
        and not cleaned_comment
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"A comment is required when transitioning to '{to_status}'.",
        )

    now = datetime.now(timezone.utc)
    ecr.status = to_status
    ecr.updated_at = now

    if to_status in {
        EcrStatus.RETURNED_TO_DESIGN_ENGINEER.value,
        EcrStatus.RETURNED_TO_MANAGER.value,
    }:
        ecr.last_return_comment_json = {
            "from_status": from_status,
            "to_status": to_status,
            "actor_username": actor_username,
            "actor_role": actor_role,
            "comment": cleaned_comment or "",
            "created_at": now.isoformat(),
        }

    entry = WorkflowTransition(
        id=str(uuid.uuid4()),
        ecr_id=ecr.id,
        revision=ecr.revision,
        from_status=from_status,
        to_status=to_status,
        actor_username=actor_username,
        actor_role=actor_role,
        comment=cleaned_comment,
        created_at=now,
    )
    db.add(entry)
    return entry


def ensure_role1_editable(ecr: EcrRecord) -> None:
    if ecr.status not in EDITABLE_ROLE1_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"ECR '{ecr.ecr_number}' is in status '{ecr.status}' and cannot be edited "
                "or revised by Role 1 until returned to Design Engineer."
            ),
        )


def append_revision(
    ecr: EcrRecord,
    document_id: Optional[str],
    filename: Optional[str],
    summary: str,
    source: str,
    actor_username: str,
    proposed_parameters: Optional[Dict[str, float]] = None,
) -> int:
    """Increment ECR revision immutably while keeping all prior revisions in history."""
    now = datetime.now(timezone.utc)
    next_rev = int(ecr.revision) + 1
    history: List[Dict[str, Any]] = list(ecr.revision_history_json or [])
    history.append(
        {
            "revision": next_rev,
            "document_id": document_id,
            "filename": filename,
            "summary": summary.strip() or f"Revision v{next_rev} uploaded.",
            "source": source,
            "created_by": actor_username,
            "created_at": now.isoformat(),
        }
    )
    ecr.revision = next_rev
    if document_id:
        ecr.active_document_id = document_id
    if proposed_parameters is not None:
        merged = dict(ecr.proposed_parameters_json or {})
        merged.update(proposed_parameters)
        ecr.proposed_parameters_json = merged
    ecr.revision_history_json = history
    # Reset readiness indicator when a new revision arrives so engineer re-runs Role 1.
    ecr.readiness_indicator = "REVISE"
    ecr.updated_at = now
    return next_rev


def record_fix_decision(
    ecr: EcrRecord,
    analysis_id: str,
    suggestion_id: str,
    decision: str,
    actor_username: str,
    parameter_changes: Dict[str, Any],
    applied_parameters: Optional[Dict[str, float]] = None,
    resulting_analysis_id: Optional[str] = None,
    comment: Optional[str] = None,
) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    entry: Dict[str, Any] = {
        "id": str(uuid.uuid4()),
        "revision": ecr.revision,
        "analysis_id": analysis_id,
        "suggestion_id": suggestion_id,
        "decision": decision,
        "parameter_changes": parameter_changes,
        "applied_parameters": applied_parameters or {},
        "resulting_analysis_id": resulting_analysis_id,
        "comment": (comment or "").strip() or None,
        "actor_username": actor_username,
        "created_at": now.isoformat(),
    }
    decisions = list(ecr.fix_decisions_json or [])
    decisions.append(entry)
    ecr.fix_decisions_json = decisions
    if applied_parameters:
        merged = dict(ecr.proposed_parameters_json or {})
        merged.update(applied_parameters)
        ecr.proposed_parameters_json = merged
    if resulting_analysis_id:
        ecr.active_analysis_id = resulting_analysis_id
    ecr.updated_at = now
    return entry


def derive_assigned_role(current_status: str) -> str:
    """Map current ECR workflow status to the responsible role owner."""
    if current_status in {
        EcrStatus.DRAFT.value,
        EcrStatus.ROLE1_RUNNING.value,
        EcrStatus.ROLE1_READY.value,
        EcrStatus.RETURNED_TO_DESIGN_ENGINEER.value,
    }:
        return Role.DESIGN_ENGINEER.value
    if current_status in {
        EcrStatus.SUBMITTED_TO_MANAGER.value,
        EcrStatus.ROLE2_RUNNING.value,
        EcrStatus.ROLE2_READY.value,
        EcrStatus.RETURNED_TO_MANAGER.value,
    }:
        return Role.ENGINEERING_MANAGER.value
    return Role.CHIEF_ENGINEER.value


def add_manager_comment(
    db: Session,
    ecr: EcrRecord,
    actor_username: str,
    actor_role: str,
    comment: str,
) -> WorkflowTransition:
    """Record an immutable standalone Engineering Manager comment without changing workflow state."""
    cleaned = (comment or "").strip()
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Comment must not be empty.",
        )
    now = datetime.now(timezone.utc)
    entry = WorkflowTransition(
        id=str(uuid.uuid4()),
        ecr_id=ecr.id,
        revision=ecr.revision,
        from_status=ecr.status,
        to_status=ecr.status,
        actor_username=actor_username,
        actor_role=actor_role,
        comment=cleaned,
        created_at=now,
    )
    db.add(entry)
    ecr.updated_at = now
    return entry


def to_agent_run_summary(run: AgentRun) -> AgentRunSummary:
    return AgentRunSummary(
        id=run.id,
        ecr_id=run.ecr_id,
        revision=run.revision,
        pipeline_stage=run.pipeline_stage,
        agent_name=run.agent_name,
        status=run.status,
        model_name=run.model_name,
        input_snapshot_json=run.input_snapshot_json or {},
        output_json=run.output_json,
        error_message=run.error_message,
        latency_ms=run.latency_ms,
        token_usage_json=run.token_usage_json or {},
        triggered_by=run.triggered_by,
        created_at=run.created_at,
    )


def build_ecr_list_items(db: Session, rows: List[EcrRecord]) -> List[EcrListItem]:
    parts_map = {p.part_id: p.part_name for p in db.scalars(select(Part)).all()}
    latest_cost_map: Dict[str, dict] = {}
    if rows:
        cost_runs = db.scalars(
            select(AgentRun)
            .where(
                AgentRun.ecr_id.in_([e.id for e in rows]),
                AgentRun.agent_name == "cost_risk_agent",
                AgentRun.status == "SUCCEEDED",
            )
            .order_by(AgentRun.created_at.desc())
        ).all()
        for run in cost_runs:
            if run.ecr_id not in latest_cost_map and run.output_json:
                latest_cost_map[run.ecr_id] = run.output_json
    return [
        EcrListItem(
            id=e.id,
            ecr_number=e.ecr_number,
            title=e.title,
            part_id=e.part_id,
            part_name=parts_map.get(e.part_id) if e.part_id else None,
            requested_part_name=e.requested_part_name,
            scope_status=e.scope_status,
            status=e.status,
            assigned_role=derive_assigned_role(e.status),
            revision=e.revision,
            preliminary_risk_score=e.preliminary_risk_score,
            preliminary_risk_level=e.preliminary_risk_level,
            readiness_indicator=e.readiness_indicator,
            role2_risk_score=(latest_cost_map.get(e.id) or {}).get("risk_score"),
            role2_risk_level=(latest_cost_map.get(e.id) or {}).get("risk_level"),
            role2_recommendation=(latest_cost_map.get(e.id) or {}).get("recommendation"),
            total_one_time_cost_usd=(latest_cost_map.get(e.id) or {}).get(
                "total_one_time_cost_usd"
            ),
            has_return_comment=bool(e.last_return_comment_json),
            created_by=e.created_by,
            created_at=e.created_at,
            updated_at=e.updated_at,
        )
        for e in rows
    ]


def build_ecr_detail_response(db: Session, ecr: EcrRecord) -> EcrDetailResponse:
    part_name = None
    if ecr.part_id:
        part = db.get(Part, ecr.part_id)
        part_name = part.part_name if part else None

    doc_filename = None
    if ecr.active_document_id:
        doc = db.get(Document, ecr.active_document_id)
        doc_filename = doc.filename if doc else None

    runs = list(
        db.scalars(
            select(AgentRun)
            .where(AgentRun.ecr_id == ecr.id)
            .order_by(AgentRun.created_at.desc())
        ).all()
    )
    transitions = list(
        db.scalars(
            select(WorkflowTransition)
            .where(WorkflowTransition.ecr_id == ecr.id)
            .order_by(WorkflowTransition.created_at.asc())
        ).all()
    )
    ccb_comment_rows = list(
        db.scalars(
            select(CcbComment)
            .where(CcbComment.ecr_id == ecr.id)
            .order_by(CcbComment.created_at.asc())
        ).all()
    )

    latest_cr = next(
        (r for r in runs if r.agent_name == "change_request_agent" and r.status == "SUCCEEDED"),
        None,
    )
    latest_cad = next(
        (r for r in runs if r.agent_name == "cad_bom_agent" and r.status == "SUCCEEDED"),
        None,
    )
    latest_sup = next(
        (r for r in runs if r.agent_name == "supplier_agent" and r.status == "SUCCEEDED"),
        None,
    )
    latest_mfg = next(
        (r for r in runs if r.agent_name == "manufacturing_agent" and r.status == "SUCCEEDED"),
        None,
    )
    latest_cost = next(
        (r for r in runs if r.agent_name == "cost_risk_agent" and r.status == "SUCCEEDED"),
        None,
    )

    cost_out = latest_cost.output_json if latest_cost and latest_cost.output_json else {}
    manager_comments = [
        ManagerCommentRecord(
            id=t.id,
            revision=t.revision,
            comment=t.comment or "",
            action="COMMENT" if t.from_status == t.to_status else t.to_status,
            actor_username=t.actor_username,
            created_at=t.created_at,
        )
        for t in transitions
        if t.actor_role == Role.ENGINEERING_MANAGER.value
        and (t.comment or "").strip()
        and (
            t.from_status == t.to_status
            or t.to_status
            in {
                EcrStatus.RETURNED_TO_DESIGN_ENGINEER.value,
                EcrStatus.SUBMITTED_TO_CCB.value,
            }
        )
    ]

    # Public projection strips edit_history per Clarification Q2.
    public_ccb_comments = [
        CcbCommentPublicRecord(
            id=c.id,
            ecr_id=c.ecr_id,
            revision=c.revision,
            section_key=c.section_key,
            comment=c.comment,
            is_edited=c.is_edited,
            author_username=c.author_username,
            created_at=c.created_at,
            updated_at=c.updated_at,
        )
        for c in ccb_comment_rows
    ]

    breakdown = (
        RiskScoreBreakdown(**ecr.preliminary_risk_breakdown_json)
        if ecr.preliminary_risk_breakdown_json
        else None
    )

    return EcrDetailResponse(
        id=ecr.id,
        ecr_number=ecr.ecr_number,
        title=ecr.title,
        description=ecr.description,
        part_id=ecr.part_id,
        part_name=part_name,
        requested_part_name=ecr.requested_part_name,
        scope_status=ecr.scope_status,
        status=ecr.status,
        assigned_role=derive_assigned_role(ecr.status),
        revision=ecr.revision,
        active_document_id=ecr.active_document_id,
        active_document_filename=doc_filename,
        revision_history=[
            RevisionHistoryItem(**item) for item in (ecr.revision_history_json or [])
        ],
        active_analysis_id=ecr.active_analysis_id,
        proposed_parameters=dict(ecr.proposed_parameters_json or {}),
        preliminary_risk_score=ecr.preliminary_risk_score,
        preliminary_risk_level=ecr.preliminary_risk_level,
        readiness_indicator=ecr.readiness_indicator,
        preliminary_risk_breakdown=breakdown,
        role2_risk_score=cost_out.get("risk_score"),
        role2_risk_level=cost_out.get("risk_level"),
        role2_recommendation=cost_out.get("recommendation"),
        total_one_time_cost_usd=cost_out.get("total_one_time_cost_usd"),
        fix_decisions=[FixDecisionRecord(**d) for d in (ecr.fix_decisions_json or [])],
        manager_comments=manager_comments,
        ccb_comments=public_ccb_comments,
        last_return_comment=ecr.last_return_comment_json,
        latest_change_request_run=to_agent_run_summary(latest_cr) if latest_cr else None,
        latest_cad_bom_run=to_agent_run_summary(latest_cad) if latest_cad else None,
        latest_supplier_run=to_agent_run_summary(latest_sup) if latest_sup else None,
        latest_manufacturing_run=to_agent_run_summary(latest_mfg) if latest_mfg else None,
        latest_cost_risk_run=to_agent_run_summary(latest_cost) if latest_cost else None,
        agent_runs=[to_agent_run_summary(r) for r in runs],
        transitions=[
            WorkflowTransitionItem(
                id=t.id,
                ecr_id=t.ecr_id,
                revision=t.revision,
                from_status=t.from_status,
                to_status=t.to_status,
                actor_username=t.actor_username,
                actor_role=t.actor_role,
                comment=t.comment,
                created_at=t.created_at,
            )
            for t in transitions
        ],
        created_by=ecr.created_by,
        created_at=ecr.created_at,
        updated_at=ecr.updated_at,
    )
