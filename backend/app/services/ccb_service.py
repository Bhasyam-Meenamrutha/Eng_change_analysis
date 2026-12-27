import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.roles import Role
from app.models.ccb import CcbComment, CcbDecision
from app.models.ecr_workflow import EcrRecord
from app.schemas.ccb import (
    CcbCommentEditHistoryEntry,
    CcbCommentRecord,
    CcbDecisionRecord,
    CcbDecisionType,
    CcbQueueBucket,
    CcbQueueCounts,
    CcbQueueResponse,
    ConsolidatedEcrPackage,
)
from app.services.cad_service import CadService
from app.services.workflow_service import (
    EcrStatus,
    build_ecr_detail_response,
    build_ecr_list_items,
    transition_ecr,
)

AWAITING_CCB_STATUSES = {
    EcrStatus.SUBMITTED_TO_CCB.value,
    EcrStatus.ON_HOLD.value,
}
RETURNED_STATUSES = {
    EcrStatus.RETURNED_TO_DESIGN_ENGINEER.value,
    EcrStatus.RETURNED_TO_MANAGER.value,
}
FINALIZED_STATUSES = {
    EcrStatus.APPROVED.value,
    EcrStatus.REJECTED.value,
}

DECISION_TARGET_MAP: Dict[str, Tuple[str, Optional[str]]] = {
    "APPROVE": (EcrStatus.APPROVED.value, None),
    "HOLD": (EcrStatus.ON_HOLD.value, None),
    "REJECT": (EcrStatus.REJECTED.value, None),
    "SEND_BACK_TO_DESIGN_ENGINEER": (
        EcrStatus.RETURNED_TO_DESIGN_ENGINEER.value,
        Role.DESIGN_ENGINEER.value,
    ),
    "SEND_BACK_TO_MANAGER": (
        EcrStatus.RETURNED_TO_MANAGER.value,
        Role.ENGINEERING_MANAGER.value,
    ),
}

COMMENT_REQUIRED_DECISIONS = {
    "HOLD",
    "REJECT",
    "SEND_BACK_TO_DESIGN_ENGINEER",
    "SEND_BACK_TO_MANAGER",
}


def get_ecr_or_404(db: Session, ecr_id: str) -> EcrRecord:
    ecr = db.get(EcrRecord, ecr_id)
    if not ecr:
        ecr = db.scalar(select(EcrRecord).where(EcrRecord.ecr_number == ecr_id))
    if not ecr:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"ECR '{ecr_id}' not found.",
        )
    return ecr


def _allowed_decisions_for_status(current_status: str) -> List[CcbDecisionType]:
    if current_status == EcrStatus.SUBMITTED_TO_CCB.value:
        return [
            "APPROVE",
            "HOLD",
            "REJECT",
            "SEND_BACK_TO_DESIGN_ENGINEER",
            "SEND_BACK_TO_MANAGER",
        ]
    if current_status == EcrStatus.ON_HOLD.value:
        return [
            "APPROVE",
            "REJECT",
            "SEND_BACK_TO_DESIGN_ENGINEER",
            "SEND_BACK_TO_MANAGER",
        ]
    return []


def _to_comment_record(comment: CcbComment, active_revision: int) -> CcbCommentRecord:
    history = [
        CcbCommentEditHistoryEntry(**entry)
        for entry in (comment.edit_history_json or [])
    ]
    return CcbCommentRecord(
        id=comment.id,
        ecr_id=comment.ecr_id,
        revision=comment.revision,
        section_key=comment.section_key,
        comment=comment.comment,
        is_edited=bool(comment.is_edited),
        is_editable=int(comment.revision) == int(active_revision),
        edit_history=history,
        author_username=comment.author_username,
        created_at=comment.created_at,
        updated_at=comment.updated_at,
    )


def _to_decision_record(row: CcbDecision) -> CcbDecisionRecord:
    return CcbDecisionRecord(
        id=row.id,
        ecr_id=row.ecr_id,
        revision=row.revision,
        decision=row.decision,
        target_role=row.target_role,
        from_status=row.from_status,
        to_status=row.to_status,
        comment=row.comment,
        override_acknowledged=bool(row.override_acknowledged),
        override_reason=row.override_reason,
        override_triggers=list(row.override_triggers_json or []),
        actor_username=row.actor_username,
        created_at=row.created_at,
    )


def list_ccb_queue(
    db: Session,
    bucket: CcbQueueBucket = "awaiting_ccb",
) -> CcbQueueResponse:
    all_rows = list(
        db.scalars(select(EcrRecord).order_by(EcrRecord.updated_at.desc())).all()
    )
    counts = CcbQueueCounts(
        awaiting_ccb=sum(1 for e in all_rows if e.status in AWAITING_CCB_STATUSES),
        returned=sum(1 for e in all_rows if e.status in RETURNED_STATUSES),
        finalized=sum(1 for e in all_rows if e.status in FINALIZED_STATUSES),
        all=len(all_rows),
    )

    if bucket == "awaiting_ccb":
        filtered = [e for e in all_rows if e.status in AWAITING_CCB_STATUSES]
    elif bucket == "returned":
        filtered = [e for e in all_rows if e.status in RETURNED_STATUSES]
    elif bucket == "finalized":
        filtered = [e for e in all_rows if e.status in FINALIZED_STATUSES]
    else:
        filtered = all_rows

    items = [item.model_dump(mode="json") for item in build_ecr_list_items(db, filtered)]
    return CcbQueueResponse(bucket=bucket, counts=counts, items=items)


def compute_override_state(
    detail_dict: Dict[str, Any],
    ecr: EcrRecord,
    cad_service: Optional[CadService] = None,
) -> Tuple[bool, List[str]]:
    triggers: List[str] = []

    cost_run = detail_dict.get("latest_cost_risk_run") or {}
    cost_out = cost_run.get("output_json") or {}
    recommendation = str(cost_out.get("recommendation") or "").upper()
    if recommendation == "HOLD" or bool(cost_out.get("forced_hold")):
        triggers.append("COST_RISK_HOLD")

    clash_volume = 0.0
    cad_run = detail_dict.get("latest_cad_bom_run") or {}
    cad_out = cad_run.get("output_json") or {}
    cad_metrics = cad_out.get("cad_metrics") or {}
    if cad_metrics.get("clash_volume_mm3") is not None:
        try:
            clash_volume = max(clash_volume, float(cad_metrics.get("clash_volume_mm3") or 0.0))
        except (TypeError, ValueError):
            pass

    if clash_volume <= 0.0 and ecr.active_analysis_id and cad_service is not None:
        try:
            analysis = cad_service.get_analysis(ecr.active_analysis_id)
            raw_vol = (
                analysis.get("max_clash_volume_mm3")
                or analysis.get("clash_volume_mm3")
                or 0.0
            )
            clash_volume = max(clash_volume, float(raw_vol))
            for pair in analysis.get("pairs") or []:
                pv = float(pair.get("clash_volume_mm3") or 0.0)
                if pv > clash_volume:
                    clash_volume = pv
        except Exception:
            pass

    if clash_volume > 0.0:
        triggers.append("UNRESOLVED_CLASH")

    return (len(triggers) > 0, triggers)


def build_consolidated_package(
    db: Session,
    ecr: EcrRecord,
    cad_service: Optional[CadService] = None,
) -> ConsolidatedEcrPackage:
    detail = build_ecr_detail_response(db, ecr)
    detail_dict = detail.model_dump(mode="json")

    comment_rows = list(
        db.scalars(
            select(CcbComment)
            .where(CcbComment.ecr_id == ecr.id)
            .order_by(CcbComment.created_at.asc())
        ).all()
    )
    decision_rows = list(
        db.scalars(
            select(CcbDecision)
            .where(CcbDecision.ecr_id == ecr.id)
            .order_by(CcbDecision.created_at.desc())
        ).all()
    )

    comments = [_to_comment_record(c, ecr.revision) for c in comment_rows]
    decisions = [_to_decision_record(d) for d in decision_rows]
    latest_decision = decisions[0] if decisions else None

    requires_override, override_triggers = compute_override_state(
        detail_dict, ecr, cad_service
    )
    allowed_decisions = _allowed_decisions_for_status(ecr.status)

    cr_out = (detail_dict.get("latest_change_request_run") or {}).get("output_json")
    cad_out = (detail_dict.get("latest_cad_bom_run") or {}).get("output_json")
    sup_out = (detail_dict.get("latest_supplier_run") or {}).get("output_json")
    mfg_out = (detail_dict.get("latest_manufacturing_run") or {}).get("output_json")
    cost_out = (detail_dict.get("latest_cost_risk_run") or {}).get("output_json")

    audit_events: List[Dict[str, Any]] = []
    for rev in detail_dict.get("revision_history") or []:
        audit_events.append(
            {
                "kind": "REVISION",
                "revision": rev.get("revision"),
                "timestamp": rev.get("created_at"),
                "actor": rev.get("created_by"),
                "role": Role.DESIGN_ENGINEER.value,
                "label": f"Revision v{rev.get('revision')}",
                "detail": rev.get("summary") or rev.get("filename") or "",
            }
        )
    for tr in detail_dict.get("transitions") or []:
        audit_events.append(
            {
                "kind": "TRANSITION",
                "revision": tr.get("revision"),
                "timestamp": tr.get("created_at"),
                "actor": tr.get("actor_username"),
                "role": tr.get("actor_role"),
                "label": (
                    "Comment"
                    if tr.get("from_status") == tr.get("to_status")
                    else f"{tr.get('from_status')} → {tr.get('to_status')}"
                ),
                "detail": tr.get("comment") or "",
            }
        )
    for dec in decisions:
        audit_events.append(
            {
                "kind": "CCB_DECISION",
                "revision": dec.revision,
                "timestamp": dec.created_at.isoformat(),
                "actor": dec.actor_username,
                "role": Role.CHIEF_ENGINEER.value,
                "label": f"CCB {dec.decision}",
                "detail": dec.override_reason or dec.comment or "",
                "override_acknowledged": dec.override_acknowledged,
                "override_triggers": dec.override_triggers,
                "target_role": dec.target_role,
            }
        )
    audit_events.sort(key=lambda item: str(item.get("timestamp") or ""))

    sections = {
        "executive_summary": {
            "ecr_number": detail.ecr_number,
            "title": detail.title,
            "description": detail.description,
            "part_id": detail.part_id,
            "part_name": detail.part_name,
            "requested_part_name": detail.requested_part_name,
            "scope_status": detail.scope_status,
            "status": detail.status,
            "assigned_role": detail.assigned_role,
            "revision": detail.revision,
            "preliminary_risk_score": detail.preliminary_risk_score,
            "preliminary_risk_level": detail.preliminary_risk_level,
            "role2_risk_score": detail.role2_risk_score,
            "role2_risk_level": detail.role2_risk_level,
            "role2_recommendation": detail.role2_recommendation,
            "total_one_time_cost_usd": detail.total_one_time_cost_usd,
            "latest_ccb_decision": latest_decision.model_dump(mode="json")
            if latest_decision
            else None,
        },
        "change_request": cr_out,
        "cad_bom": {
            "agent_output": cad_out,
            "active_analysis_id": detail.active_analysis_id,
            "proposed_parameters": detail.proposed_parameters,
            "fix_decisions": detail_dict.get("fix_decisions") or [],
            "preliminary_risk_breakdown": detail_dict.get("preliminary_risk_breakdown"),
        },
        "supplier": sup_out,
        "manufacturing": mfg_out,
        "cost_risk": cost_out,
        "audit_timeline": audit_events,
    }

    return ConsolidatedEcrPackage(
        ecr=detail_dict,
        sections=sections,
        requires_override=requires_override,
        override_triggers=override_triggers,
        can_decide=len(allowed_decisions) > 0,
        allowed_decisions=allowed_decisions,
        ccb_comments=comments,
        ccb_decisions=decisions,
        latest_ccb_decision=latest_decision,
    )


def create_ccb_comment(
    db: Session,
    ecr: EcrRecord,
    actor_username: str,
    section_key: str,
    comment: str,
) -> CcbCommentRecord:
    cleaned = (comment or "").strip()
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Comment must not be empty.",
        )
    now = datetime.now(timezone.utc)
    row = CcbComment(
        id=str(uuid.uuid4()),
        ecr_id=ecr.id,
        revision=ecr.revision,
        section_key=section_key,
        comment=cleaned,
        is_edited=False,
        edit_history_json=[],
        author_username=actor_username,
        created_at=now,
        updated_at=now,
    )
    db.add(row)
    ecr.updated_at = now
    db.commit()
    db.refresh(row)
    return _to_comment_record(row, ecr.revision)


def update_ccb_comment(
    db: Session,
    ecr: EcrRecord,
    comment_id: str,
    actor_username: str,
    comment: str,
) -> CcbCommentRecord:
    cleaned = (comment or "").strip()
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Comment must not be empty.",
        )
    row = db.scalar(
        select(CcbComment).where(
            CcbComment.id == comment_id,
            CcbComment.ecr_id == ecr.id,
        )
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"CCB comment '{comment_id}' not found on ECR '{ecr.ecr_number}'.",
        )
    if int(row.revision) != int(ecr.revision):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Comment belongs to prior revision v{row.revision} and is read-only "
                f"(active revision is v{ecr.revision})."
            ),
        )

    now = datetime.now(timezone.utc)
    history = list(row.edit_history_json or [])
    history.append(
        {
            "previous_comment": row.comment,
            "edited_by": actor_username,
            "edited_at": now.isoformat(),
        }
    )
    row.comment = cleaned
    row.is_edited = True
    row.edit_history_json = history
    row.updated_at = now
    ecr.updated_at = now
    db.commit()
    db.refresh(row)
    return _to_comment_record(row, ecr.revision)


def submit_ccb_decision(
    db: Session,
    ecr: EcrRecord,
    actor_username: str,
    decision: CcbDecisionType,
    comment: Optional[str],
    override_acknowledged: bool,
    cad_service: Optional[CadService] = None,
) -> Tuple[CcbDecisionRecord, ConsolidatedEcrPackage]:
    if decision not in DECISION_TARGET_MAP:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported CCB decision '{decision}'.",
        )

    cleaned_comment = (comment or "").strip() or None
    if decision in COMMENT_REQUIRED_DECISIONS and not cleaned_comment:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"A non-empty comment is required for decision '{decision}'.",
        )

    target_status, target_role = DECISION_TARGET_MAP[decision]
    from_status = ecr.status

    # Pre-check transition legality before override check so illegal state yields 409.
    if decision not in _allowed_decisions_for_status(from_status):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Decision '{decision}' is not allowed from status '{from_status}'."
            ),
        )

    detail_dict = build_ecr_detail_response(db, ecr).model_dump(mode="json")
    requires_override, override_triggers = compute_override_state(
        detail_dict, ecr, cad_service
    )

    is_override = False
    override_reason = None
    if decision == "APPROVE" and requires_override:
        if not override_acknowledged or not cleaned_comment:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    "Approving an ECR with a HOLD recommendation or unresolved clash "
                    "requires override_acknowledged=true and a non-empty justification comment."
                ),
            )
        is_override = True
        override_reason = cleaned_comment

    transition_ecr(
        db=db,
        ecr=ecr,
        to_status=target_status,
        actor_username=actor_username,
        actor_role=Role.CHIEF_ENGINEER.value,
        comment=cleaned_comment,
    )

    now = datetime.now(timezone.utc)
    dec_row = CcbDecision(
        id=str(uuid.uuid4()),
        ecr_id=ecr.id,
        revision=ecr.revision,
        decision=decision,
        target_role=target_role,
        from_status=from_status,
        to_status=target_status,
        comment=cleaned_comment,
        override_acknowledged=is_override,
        override_reason=override_reason,
        override_triggers_json=override_triggers if is_override else [],
        actor_username=actor_username,
        created_at=now,
    )
    db.add(dec_row)
    db.commit()
    db.refresh(dec_row)
    db.refresh(ecr)

    package = build_consolidated_package(db, ecr, cad_service)
    return _to_decision_record(dec_row), package
