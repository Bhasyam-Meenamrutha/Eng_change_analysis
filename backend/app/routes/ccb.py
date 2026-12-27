from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.roles import Role
from app.core.security import validate_request_origin
from app.db.session import get_db
from app.routes.auth import require_roles
from app.schemas.auth import UserProfile
from app.schemas.ccb import (
    CcbCommentCreateRequest,
    CcbCommentRecord,
    CcbCommentUpdateRequest,
    CcbDecisionRequest,
    CcbDecisionResponse,
    CcbQueueBucket,
    CcbQueueResponse,
    ConsolidatedEcrPackage,
)
from app.services.cad_service import CadService
from app.services.ccb_service import (
    build_consolidated_package,
    create_ccb_comment,
    get_ecr_or_404,
    list_ccb_queue,
    submit_ccb_decision,
    update_ccb_comment,
)
from app.services.report_generator import (
    generate_and_store_report,
    get_latest_report,
)
from app.services.storage import StorageProvider

router = APIRouter(prefix="/api/ccb", tags=["ccb"])


@router.get("/queue", response_model=CcbQueueResponse)
def get_ccb_queue(
    bucket: CcbQueueBucket = Query(default="awaiting_ccb"),
    current_user: UserProfile = Depends(require_roles(Role.CHIEF_ENGINEER)),
    db: Session = Depends(get_db),
) -> CcbQueueResponse:
    return list_ccb_queue(db, bucket=bucket)


@router.get("/ecrs/{ecr_id}", response_model=ConsolidatedEcrPackage)
def get_ccb_ecr_package(
    ecr_id: str,
    request: Request,
    current_user: UserProfile = Depends(require_roles(Role.CHIEF_ENGINEER)),
    db: Session = Depends(get_db),
) -> ConsolidatedEcrPackage:
    ecr = get_ecr_or_404(db, ecr_id)
    cad_service: CadService = request.app.state.cad_service
    return build_consolidated_package(db, ecr, cad_service)


@router.post(
    "/ecrs/{ecr_id}/comments",
    response_model=CcbCommentRecord,
    status_code=status.HTTP_201_CREATED,
)
def add_ccb_comment(
    ecr_id: str,
    body: CcbCommentCreateRequest,
    request: Request,
    current_user: UserProfile = Depends(require_roles(Role.CHIEF_ENGINEER)),
    db: Session = Depends(get_db),
) -> CcbCommentRecord:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)
    ecr = get_ecr_or_404(db, ecr_id)
    return create_ccb_comment(
        db=db,
        ecr=ecr,
        actor_username=current_user.username,
        section_key=body.section_key,
        comment=body.comment,
    )


@router.patch(
    "/ecrs/{ecr_id}/comments/{comment_id}",
    response_model=CcbCommentRecord,
)
def edit_ccb_comment(
    ecr_id: str,
    comment_id: str,
    body: CcbCommentUpdateRequest,
    request: Request,
    current_user: UserProfile = Depends(require_roles(Role.CHIEF_ENGINEER)),
    db: Session = Depends(get_db),
) -> CcbCommentRecord:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)
    ecr = get_ecr_or_404(db, ecr_id)
    return update_ccb_comment(
        db=db,
        ecr=ecr,
        comment_id=comment_id,
        actor_username=current_user.username,
        comment=body.comment,
    )


@router.post("/ecrs/{ecr_id}/decision", response_model=CcbDecisionResponse)
def decide_ccb_ecr(
    ecr_id: str,
    body: CcbDecisionRequest,
    request: Request,
    current_user: UserProfile = Depends(require_roles(Role.CHIEF_ENGINEER)),
    db: Session = Depends(get_db),
) -> CcbDecisionResponse:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)
    ecr = get_ecr_or_404(db, ecr_id)
    cad_service: CadService = request.app.state.cad_service
    decision_record, package = submit_ccb_decision(
        db=db,
        ecr=ecr,
        actor_username=current_user.username,
        decision=body.decision,
        comment=body.comment,
        override_acknowledged=body.override_acknowledged,
        cad_service=cad_service,
    )
    return CcbDecisionResponse(decision=decision_record, package=package)


@router.post("/ecrs/{ecr_id}/report")
def export_ccb_report(
    ecr_id: str,
    request: Request,
    format: str = Query(default="pdf"),
    current_user: UserProfile = Depends(
        require_roles(Role.CHIEF_ENGINEER, Role.ENGINEERING_MANAGER)
    ),
    db: Session = Depends(get_db),
) -> Response:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)
    ecr = get_ecr_or_404(db, ecr_id)
    cad_service: CadService = request.app.state.cad_service
    storage: StorageProvider = request.app.state.storage_provider
    package = build_consolidated_package(db, ecr, cad_service)
    artifact = generate_and_store_report(
        package=package,
        storage=storage,
        requested_by=current_user.username,
        report_format=format,
    )
    return Response(
        content=artifact.data,
        media_type=artifact.content_type,
        headers={
            "Content-Disposition": f'attachment; filename="{artifact.download_filename}"',
            "X-Report-Object-Key": artifact.object_key,
            "X-Report-Revision": str(artifact.revision),
            "X-Report-Generated-At": artifact.generated_at,
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/ecrs/{ecr_id}/report/latest")
def download_latest_ccb_report(
    ecr_id: str,
    request: Request,
    format: str = Query(default="pdf"),
    current_user: UserProfile = Depends(
        require_roles(Role.CHIEF_ENGINEER, Role.ENGINEERING_MANAGER)
    ),
    db: Session = Depends(get_db),
) -> Response:
    ecr = get_ecr_or_404(db, ecr_id)
    storage: StorageProvider = request.app.state.storage_provider
    artifact = get_latest_report(
        storage=storage,
        ecr_id=ecr.id,
        ecr_number=ecr.ecr_number,
        report_format=format,
    )
    return Response(
        content=artifact.data,
        media_type=artifact.content_type,
        headers={
            "Content-Disposition": f'attachment; filename="{artifact.download_filename}"',
            "X-Report-Object-Key": artifact.object_key,
            "X-Content-Type-Options": "nosniff",
        },
    )
