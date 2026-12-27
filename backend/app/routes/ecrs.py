import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agents.orchestrator import AgentOrchestrator
from app.agents.schemas import (
    AgentRunSummary,
    EcrCreateRequest,
    EcrDetailResponse,
    EcrListItem,
    FixDecisionRecord,
    FixDecisionRequest,
    ManagerCommentRecord,
    ManagerCommentRequest,
    ReturnToDesignEngineerRequest,
    RevisionHistoryItem,
    RiskScoreBreakdown,
    RunRole1Response,
    RunRole2Response,
    SubmitToCcbRequest,
    SubmitToManagerRequest,
    WorkflowTransitionItem,
)
from app.core.config import Settings
from app.core.roles import Role
from app.core.security import validate_request_origin
from app.db.session import get_db
from app.models.document import Document
from app.models.ecr_workflow import AgentRun, EcrRecord, WorkflowTransition
from app.models.part import Part
from app.routes.auth import get_current_user, require_roles
from app.schemas.auth import UserProfile
from app.services.bom_parser import VALID_PART_IDS
from app.services.cad_service import CadService
from app.services.doc_extractor import extract_text
from app.services.indexing_service import IndexingService
from app.services.storage import (
    StorageProvider,
    build_object_key,
    validate_upload_constraints,
)
from app.services.workflow_service import (
    EcrStatus,
    add_manager_comment,
    append_revision,
    derive_assigned_role,
    ensure_role1_editable,
    log_creation_transition,
    record_fix_decision,
    transition_ecr,
)

router = APIRouter(prefix="/api/ecrs", tags=["ecrs"])


def _next_ecr_number(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    count = int(db.scalar(select(func.count(EcrRecord.id))) or 0)
    candidate_num = count + 1
    while True:
        code = f"ECR-{year}-{candidate_num:03d}"
        exists = db.scalar(select(EcrRecord.id).where(EcrRecord.ecr_number == code))
        if not exists:
            return code
        candidate_num += 1


def _to_run_summary(run: AgentRun) -> AgentRunSummary:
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


def _build_detail_response(db: Session, ecr: EcrRecord) -> EcrDetailResponse:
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
            action=(
                "COMMENT"
                if t.from_status == t.to_status
                else t.to_status
            ),
            actor_username=t.actor_username,
            created_at=t.created_at,
        )
        for t in transitions
        if t.actor_role == Role.ENGINEERING_MANAGER.value and (t.comment or "").strip()
        and (
            t.from_status == t.to_status
            or t.to_status in {
                EcrStatus.RETURNED_TO_DESIGN_ENGINEER.value,
                EcrStatus.SUBMITTED_TO_CCB.value,
            }
        )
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
        revision_history=[RevisionHistoryItem(**item) for item in (ecr.revision_history_json or [])],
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
        last_return_comment=ecr.last_return_comment_json,
        latest_change_request_run=_to_run_summary(latest_cr) if latest_cr else None,
        latest_cad_bom_run=_to_run_summary(latest_cad) if latest_cad else None,
        latest_supplier_run=_to_run_summary(latest_sup) if latest_sup else None,
        latest_manufacturing_run=_to_run_summary(latest_mfg) if latest_mfg else None,
        latest_cost_risk_run=_to_run_summary(latest_cost) if latest_cost else None,
        agent_runs=[_to_run_summary(r) for r in runs],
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


def _get_ecr_or_404(db: Session, ecr_id: str) -> EcrRecord:
    ecr = db.get(EcrRecord, ecr_id)
    if not ecr:
        # Also allow lookup by human-readable ecr_number for clean URLs
        ecr = db.scalar(select(EcrRecord).where(EcrRecord.ecr_number == ecr_id))
    if not ecr:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"ECR '{ecr_id}' not found.",
        )
    return ecr


def _validate_param_bounds(
    cad_service: CadService,
    part_id: str,
    params: Dict[str, float],
) -> Dict[str, float]:
    spec_map = {p["part_id"]: p for p in cad_service.list_parts()}
    spec = spec_map.get(part_id)
    if not spec:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Part '{part_id}' has no CAD parameter specification.",
        )
    param_specs = {p["name"]: p for p in spec.get("parameters", [])}
    validated: Dict[str, float] = {}
    for pname, raw_val in params.items():
        if pname not in param_specs:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Unknown parameter '{pname}' for part '{part_id}'.",
            )
        val = float(raw_val)
        pmin = float(param_specs[pname]["min_value"])
        pmax = float(param_specs[pname]["max_value"])
        if val < pmin or val > pmax:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Parameter '{pname}' value {val} is outside safe bounds [{pmin}, {pmax}].",
            )
        validated[pname] = val
    return validated


@router.post("", response_model=EcrDetailResponse, status_code=status.HTTP_201_CREATED)
def create_ecr(
    body: EcrCreateRequest,
    request: Request,
    current_user: UserProfile = Depends(require_roles(Role.DESIGN_ENGINEER)),
    db: Session = Depends(get_db),
) -> EcrDetailResponse:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)

    doc_filename = None
    if body.active_document_id:
        doc = db.get(Document, body.active_document_id)
        if not doc or doc.is_deleted or doc.folder_prefix != "ecr":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Linked ECR document not found in 'ecr/'.",
            )
        doc_filename = doc.filename

    resolved_part_id: Optional[str] = None
    scope_status = "PENDING"
    requested_name = (body.requested_part_name or "").strip() or None
    if body.part_id:
        pid = body.part_id.strip().upper()
        if pid in VALID_PART_IDS:
            resolved_part_id = pid
            scope_status = "IN_SCOPE"
            if not requested_name:
                part = db.get(Part, pid)
                requested_name = part.part_name if part else pid
        else:
            scope_status = "OUT_OF_SCOPE"
            requested_name = requested_name or body.part_id.strip()

    now = datetime.now(timezone.utc)
    ecr = EcrRecord(
        id=str(uuid.uuid4()),
        ecr_number=_next_ecr_number(db),
        title=body.title,
        description=body.description.strip(),
        part_id=resolved_part_id,
        requested_part_name=requested_name,
        scope_status=scope_status,
        status=EcrStatus.DRAFT.value,
        revision=1,
        active_document_id=body.active_document_id,
        revision_history_json=[
            {
                "revision": 1,
                "document_id": body.active_document_id,
                "filename": doc_filename,
                "summary": "Initial ECR draft created.",
                "source": "manual_create",
                "created_by": current_user.username,
                "created_at": now.isoformat(),
            }
        ],
        proposed_parameters_json={k: float(v) for k, v in body.proposed_parameters.items()},
        fix_decisions_json=[],
        created_by=current_user.username,
        created_at=now,
        updated_at=now,
    )
    db.add(ecr)
    db.flush()
    log_creation_transition(
        db=db,
        ecr=ecr,
        actor_username=current_user.username,
        actor_role=current_user.role.value,
    )
    db.commit()
    db.refresh(ecr)
    return _build_detail_response(db, ecr)


@router.get("", response_model=List[EcrListItem])
def list_ecrs(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    part_id: Optional[str] = Query(default=None),
    current_user: UserProfile = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[EcrListItem]:
    stmt = select(EcrRecord).order_by(EcrRecord.updated_at.desc())
    if status_filter:
        stmt = stmt.where(EcrRecord.status == status_filter.strip().upper())
    if part_id:
        stmt = stmt.where(EcrRecord.part_id == part_id.strip().upper())
    rows = list(db.scalars(stmt).all())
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
            total_one_time_cost_usd=(latest_cost_map.get(e.id) or {}).get("total_one_time_cost_usd"),
            has_return_comment=bool(e.last_return_comment_json),
            created_by=e.created_by,
            created_at=e.created_at,
            updated_at=e.updated_at,
        )
        for e in rows
    ]


@router.get("/{ecr_id}", response_model=EcrDetailResponse)
def get_ecr_detail(
    ecr_id: str,
    current_user: UserProfile = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EcrDetailResponse:
    ecr = _get_ecr_or_404(db, ecr_id)
    return _build_detail_response(db, ecr)


@router.post("/{ecr_id}/revisions", response_model=EcrDetailResponse)
async def upload_ecr_revision(
    ecr_id: str,
    request: Request,
    file: UploadFile = File(...),
    summary: str = Form(default=""),
    proposed_parameters_json: Optional[str] = Form(default=None),
    current_user: UserProfile = Depends(require_roles(Role.DESIGN_ENGINEER)),
    db: Session = Depends(get_db),
) -> EcrDetailResponse:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)

    ecr = _get_ecr_or_404(db, ecr_id)
    ensure_role1_editable(ecr)

    parsed_params: Optional[Dict[str, float]] = None
    if proposed_parameters_json and proposed_parameters_json.strip():
        try:
            raw_obj = json.loads(proposed_parameters_json)
            if not isinstance(raw_obj, dict):
                raise ValueError("must be a JSON object")
            parsed_params = {str(k): float(v) for k, v in raw_obj.items()}
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid proposed_parameters_json: {exc}",
            ) from exc

    raw_bytes = await file.read()
    sanitized_name, _ext = validate_upload_constraints(
        filename=file.filename or "",
        size_bytes=len(raw_bytes),
        max_doc_mb=settings.MAX_UPLOAD_MB,
        max_cad_mb=settings.MAX_CAD_UPLOAD_MB,
    )

    max_ver = db.scalar(
        select(func.max(Document.version)).where(
            Document.folder_prefix == "ecr",
            Document.sanitized_filename == sanitized_name,
        )
    )
    next_doc_ver = int(max_ver or 0) + 1
    doc_id = str(uuid.uuid4())
    object_key = build_object_key("ecr", doc_id, sanitized_name)
    content_type = file.content_type or "application/octet-stream"

    storage: StorageProvider = request.app.state.storage_provider
    storage_uri = storage.put_bytes(object_key, raw_bytes, content_type)
    extracted_text, extract_err = extract_text(sanitized_name, raw_bytes)
    now = datetime.now(timezone.utc)

    doc = Document(
        id=doc_id,
        filename=file.filename or sanitized_name,
        sanitized_filename=sanitized_name,
        folder_prefix="ecr",
        part_tags=[ecr.part_id] if ecr.part_id else ["ALL"],
        content_type=content_type,
        size_bytes=len(raw_bytes),
        sha256=hashlib.sha256(raw_bytes).hexdigest(),
        storage_uri=storage_uri,
        object_key=object_key,
        uploaded_by=current_user.username,
        allowed_roles=[r.value for r in Role],
        ingestion_status="FAILED" if extract_err else "INDEXED",
        error_message=extract_err,
        version=next_doc_ver,
        is_deleted=False,
        extracted_text=extracted_text,
        created_at=now,
        updated_at=now,
    )
    db.add(doc)
    db.flush()

    next_rev = append_revision(
        ecr=ecr,
        document_id=doc.id,
        filename=doc.filename,
        summary=summary.strip() or f"Uploaded revised ECR document {doc.filename}.",
        source="upload",
        actor_username=current_user.username,
        proposed_parameters=parsed_params,
    )
    db.commit()
    db.refresh(doc)
    db.refresh(ecr)

    if doc.ingestion_status == "INDEXED":
        indexing: Optional[IndexingService] = getattr(request.app.state, "indexing_service", None)
        if indexing is not None:
            indexing.index_document(db, doc.id)

    return _build_detail_response(db, ecr)


@router.post("/{ecr_id}/run-role1", response_model=RunRole1Response)
def run_role1_pipeline(
    ecr_id: str,
    request: Request,
    current_user: UserProfile = Depends(require_roles(Role.DESIGN_ENGINEER)),
    db: Session = Depends(get_db),
) -> RunRole1Response:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)

    ecr = _get_ecr_or_404(db, ecr_id)
    orchestrator: AgentOrchestrator = request.app.state.agent_orchestrator
    try:
        cr_run, cad_run = orchestrator.run_role1(
            db=db,
            ecr=ecr,
            actor_username=current_user.username,
            actor_role=current_user.role.value,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Role 1 agent pipeline failed and rolled back: {exc}",
        ) from exc

    return RunRole1Response(
        ecr=_build_detail_response(db, ecr),
        change_request_run=_to_run_summary(cr_run),
        cad_bom_run=_to_run_summary(cad_run),
    )


@router.post("/{ecr_id}/fix-decisions", response_model=EcrDetailResponse)
def save_fix_decision(
    ecr_id: str,
    body: FixDecisionRequest,
    request: Request,
    current_user: UserProfile = Depends(require_roles(Role.DESIGN_ENGINEER)),
    db: Session = Depends(get_db),
) -> EcrDetailResponse:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)

    ecr = _get_ecr_or_404(db, ecr_id)
    ensure_role1_editable(ecr)

    cad_service: CadService = request.app.state.cad_service
    prior_analysis = cad_service.get_analysis(body.analysis_id)
    match = next(
        (s for s in prior_analysis.get("fix_suggestions", []) if s["suggestion_id"] == body.suggestion_id),
        None,
    )
    if not match:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Fix suggestion '{body.suggestion_id}' not found on analysis '{body.analysis_id}'.",
        )

    part_id = str(prior_analysis["modified_part_id"])
    applied_params: Dict[str, float] = {}
    resulting_analysis_id: Optional[str] = None

    if body.decision == "ACCEPT":
        new_analysis = cad_service.apply_fix(body.analysis_id, body.suggestion_id)
        resulting_analysis_id = str(new_analysis["analysis_id"])
        applied_params = {
            k: float(v) for k, v in (new_analysis.get("parameters_applied") or {}).items()
        }
    elif body.decision == "MODIFY":
        if not body.modified_parameters:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="modified_parameters are required when decision is 'MODIFY'.",
            )
        merged = dict(prior_analysis.get("parameters_applied") or {})
        merged.update(body.modified_parameters)
        validated = _validate_param_bounds(cad_service, part_id, merged)
        new_analysis = cad_service.run_analysis(
            part_id=part_id,
            parameters=validated,
            include_fix_suggestions=True,
        )
        resulting_analysis_id = str(new_analysis["analysis_id"])
        applied_params = validated

    record_fix_decision(
        ecr=ecr,
        analysis_id=body.analysis_id,
        suggestion_id=body.suggestion_id,
        decision=body.decision,
        actor_username=current_user.username,
        parameter_changes=dict(match.get("parameter_changes") or {}),
        applied_parameters=applied_params or None,
        resulting_analysis_id=resulting_analysis_id,
        comment=body.comment,
    )
    db.commit()
    db.refresh(ecr)
    return _build_detail_response(db, ecr)


@router.post("/{ecr_id}/submit-to-manager", response_model=EcrDetailResponse)
def submit_to_manager(
    ecr_id: str,
    body: SubmitToManagerRequest,
    request: Request,
    current_user: UserProfile = Depends(require_roles(Role.DESIGN_ENGINEER)),
    db: Session = Depends(get_db),
) -> EcrDetailResponse:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)

    ecr = _get_ecr_or_404(db, ecr_id)
    transition_ecr(
        db=db,
        ecr=ecr,
        to_status=EcrStatus.SUBMITTED_TO_MANAGER.value,
        actor_username=current_user.username,
        actor_role=current_user.role.value,
        comment=body.comment or "Submitted by Design Engineer for Engineering Manager review.",
    )
    db.commit()
    db.refresh(ecr)
    return _build_detail_response(db, ecr)


# ---------- Role 2: Engineering Manager Endpoints (BL-008) ----------


@router.post("/{ecr_id}/run-role2", response_model=RunRole2Response)
def run_role2_pipeline(
    ecr_id: str,
    request: Request,
    current_user: UserProfile = Depends(require_roles(Role.ENGINEERING_MANAGER)),
    db: Session = Depends(get_db),
) -> RunRole2Response:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)

    ecr = _get_ecr_or_404(db, ecr_id)
    orchestrator: AgentOrchestrator = request.app.state.agent_orchestrator
    try:
        sup_run, mfg_run, cost_run = orchestrator.run_role2(
            db=db,
            ecr=ecr,
            actor_username=current_user.username,
            actor_role=current_user.role.value,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Role 2 agent pipeline failed and rolled back: {exc}",
        ) from exc

    return RunRole2Response(
        ecr=_build_detail_response(db, ecr),
        supplier_run=_to_run_summary(sup_run),
        manufacturing_run=_to_run_summary(mfg_run),
        cost_risk_run=_to_run_summary(cost_run),
    )


@router.post("/{ecr_id}/manager-comments", response_model=EcrDetailResponse)
def post_manager_comment(
    ecr_id: str,
    body: ManagerCommentRequest,
    request: Request,
    current_user: UserProfile = Depends(require_roles(Role.ENGINEERING_MANAGER)),
    db: Session = Depends(get_db),
) -> EcrDetailResponse:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)

    ecr = _get_ecr_or_404(db, ecr_id)
    add_manager_comment(
        db=db,
        ecr=ecr,
        actor_username=current_user.username,
        actor_role=current_user.role.value,
        comment=body.comment,
    )
    db.commit()
    db.refresh(ecr)
    return _build_detail_response(db, ecr)


@router.post("/{ecr_id}/return-to-design-engineer", response_model=EcrDetailResponse)
def return_to_design_engineer(
    ecr_id: str,
    body: ReturnToDesignEngineerRequest,
    request: Request,
    current_user: UserProfile = Depends(require_roles(Role.ENGINEERING_MANAGER)),
    db: Session = Depends(get_db),
) -> EcrDetailResponse:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)

    ecr = _get_ecr_or_404(db, ecr_id)
    transition_ecr(
        db=db,
        ecr=ecr,
        to_status=EcrStatus.RETURNED_TO_DESIGN_ENGINEER.value,
        actor_username=current_user.username,
        actor_role=current_user.role.value,
        comment=body.comment,
    )
    db.commit()
    db.refresh(ecr)
    return _build_detail_response(db, ecr)


@router.post("/{ecr_id}/submit-to-ccb", response_model=EcrDetailResponse)
def submit_to_ccb(
    ecr_id: str,
    body: SubmitToCcbRequest,
    request: Request,
    current_user: UserProfile = Depends(require_roles(Role.ENGINEERING_MANAGER)),
    db: Session = Depends(get_db),
) -> EcrDetailResponse:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)

    ecr = _get_ecr_or_404(db, ecr_id)
    transition_ecr(
        db=db,
        ecr=ecr,
        to_status=EcrStatus.SUBMITTED_TO_CCB.value,
        actor_username=current_user.username,
        actor_role=current_user.role.value,
        comment=body.comment or "Approved by Engineering Manager and submitted to Chief Engineer / CCB.",
    )
    db.commit()
    db.refresh(ecr)
    return _build_detail_response(db, ecr)
