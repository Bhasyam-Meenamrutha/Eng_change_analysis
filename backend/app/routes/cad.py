from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from app.core.config import Settings
from app.core.security import validate_request_origin
from app.routes.auth import get_current_user
from app.schemas.auth import UserProfile
from app.services.cad_service import CadService

router = APIRouter(prefix="/api/cad", tags=["cad"])


class CadAnalyzeRequest(BaseModel):
    part_id: str = Field(min_length=1)
    parameters: Optional[Dict[str, float]] = None
    include_fix_suggestions: bool = True


class ApplyFixRequest(BaseModel):
    suggestion_id: str = Field(min_length=1)


@router.get("/parts")
def list_cad_parts(
    request: Request,
    current_user: UserProfile = Depends(get_current_user),
) -> Dict:
    cad: CadService = request.app.state.cad_service
    return {
        "parts": cad.list_parts(),
        "scenarios": cad.list_scenarios(),
    }


@router.post("/analyze")
def analyze_cad(
    body: CadAnalyzeRequest,
    request: Request,
    current_user: UserProfile = Depends(get_current_user),
) -> Dict:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)
    cad: CadService = request.app.state.cad_service
    return cad.run_analysis(
        part_id=body.part_id,
        parameters=body.parameters,
        include_fix_suggestions=body.include_fix_suggestions,
    )


@router.get("/analyses/{analysis_id}")
def get_cad_analysis(
    analysis_id: str,
    request: Request,
    current_user: UserProfile = Depends(get_current_user),
) -> Dict:
    cad: CadService = request.app.state.cad_service
    return cad.get_analysis(analysis_id)


@router.get("/analyses/{analysis_id}/assets/{filename}")
def get_cad_asset(
    analysis_id: str,
    filename: str,
    request: Request,
    current_user: UserProfile = Depends(get_current_user),
) -> Response:
    cad: CadService = request.app.state.cad_service
    data, media_type = cad.get_asset(analysis_id, filename)
    return Response(
        content=data,
        media_type=media_type,
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.post("/analyses/{analysis_id}/apply-fix")
def apply_cad_fix(
    analysis_id: str,
    body: ApplyFixRequest,
    request: Request,
    current_user: UserProfile = Depends(get_current_user),
) -> Dict:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)
    cad: CadService = request.app.state.cad_service
    return cad.apply_fix(analysis_id, body.suggestion_id)
