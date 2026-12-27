from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class ParameterDelta(BaseModel):
    parameter_name: str
    before_value: Optional[float] = None
    after_value: Optional[float] = None
    unit: str = "mm"
    notes: str = ""


class RecommendedEcrUpdate(BaseModel):
    field: str
    priority: Literal["HIGH", "MEDIUM", "LOW"] = "MEDIUM"
    action: str
    rationale: str


class ChangeRequestOutput(BaseModel):
    scope_status: Literal["IN_SCOPE", "OUT_OF_SCOPE"]
    target_part_id: Optional[str] = None
    target_part_name: Optional[str] = None
    change_type: str
    summary: str
    design_engineer_guidance: str
    parameter_deltas: List[ParameterDelta] = Field(default_factory=list)
    affected_variants: List[str] = Field(default_factory=list)
    missing_information_flags: List[str] = Field(default_factory=list)
    compliance_triggers: List[str] = Field(default_factory=list)
    recommended_ecr_updates: List[RecommendedEcrUpdate] = Field(default_factory=list)
    citations: List[str] = Field(default_factory=list)


class AffectedBomPart(BaseModel):
    part_number: str
    part_name: str
    part_id: str
    level: int
    material: str
    vehicle_variants: List[str] = Field(default_factory=list)
    tier1_supplier: Optional[str] = None
    tier2_supplier: Optional[str] = None
    impact_reason: str = ""


class CadMetricsSnapshot(BaseModel):
    analysis_id: Optional[str] = None
    modified_part_id: Optional[str] = None
    clash_volume_mm3: float = 0.0
    min_distance_mm: Optional[float] = None
    required_clearance_mm: Optional[float] = None
    severity_status: Literal["PASS", "WARNING", "CRITICAL", "OUT_OF_SCOPE", "UNAVAILABLE"] = "UNAVAILABLE"
    manual_redesign_required: bool = False
    fix_suggestions: List[Dict[str, Any]] = Field(default_factory=list)
    pairs: List[Dict[str, Any]] = Field(default_factory=list)
    parameters_applied: Dict[str, float] = Field(default_factory=dict)


class RiskScoreBreakdown(BaseModel):
    clash_points: int = Field(ge=0, le=55)
    bom_points: int = Field(ge=0, le=25)
    missing_spec_points: int = Field(ge=0, le=20)
    total_score: int = Field(ge=0, le=100)
    risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    readiness_indicator: Literal["REVISE", "READY_TO_SUBMIT"]
    rationale: str


class CadBomOutput(BaseModel):
    scope_status: Literal["IN_SCOPE", "OUT_OF_SCOPE"]
    affected_parts: List[AffectedBomPart] = Field(default_factory=list)
    affected_variants: List[str] = Field(default_factory=list)
    cad_metrics: CadMetricsSnapshot
    preliminary_risk_score: int = Field(ge=0, le=100)
    risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    readiness_indicator: Literal["REVISE", "READY_TO_SUBMIT"]
    risk_breakdown: RiskScoreBreakdown
    synthesis: str
    recommended_next_step: str
    data_gaps: List[str] = Field(default_factory=list)
    citations: List[str] = Field(default_factory=list)


# ---------- API Request / Response Schemas ----------


class EcrCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(default="", max_length=8000)
    part_id: Optional[str] = None
    requested_part_name: Optional[str] = None
    active_document_id: Optional[str] = None
    proposed_parameters: Dict[str, float] = Field(default_factory=dict)

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Title must be at least 3 characters.")
        return cleaned


class RevisionHistoryItem(BaseModel):
    revision: int
    document_id: Optional[str] = None
    filename: Optional[str] = None
    summary: str
    source: str
    created_by: str
    created_at: str


class FixDecisionRecord(BaseModel):
    id: str
    revision: int
    analysis_id: str
    suggestion_id: str
    decision: Literal["ACCEPT", "MODIFY", "REJECT"]
    parameter_changes: Dict[str, Any] = Field(default_factory=dict)
    applied_parameters: Dict[str, float] = Field(default_factory=dict)
    resulting_analysis_id: Optional[str] = None
    comment: Optional[str] = None
    actor_username: str
    created_at: str


class FixDecisionRequest(BaseModel):
    analysis_id: str = Field(min_length=1)
    suggestion_id: str = Field(min_length=1)
    decision: Literal["ACCEPT", "MODIFY", "REJECT"]
    modified_parameters: Optional[Dict[str, float]] = None
    comment: Optional[str] = Field(default=None, max_length=2000)


class SubmitToManagerRequest(BaseModel):
    comment: Optional[str] = Field(default=None, max_length=2000)


class AgentRunSummary(BaseModel):
    id: str
    ecr_id: str
    revision: int
    pipeline_stage: str
    agent_name: str
    status: str
    model_name: str
    input_snapshot_json: Dict[str, Any]
    output_json: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    latency_ms: int
    token_usage_json: Dict[str, int]
    triggered_by: str
    created_at: datetime


class WorkflowTransitionItem(BaseModel):
    id: str
    ecr_id: str
    revision: int
    from_status: str
    to_status: str
    actor_username: str
    actor_role: str
    comment: Optional[str] = None
    created_at: datetime


class EcrListItem(BaseModel):
    id: str
    ecr_number: str
    title: str
    part_id: Optional[str] = None
    part_name: Optional[str] = None
    requested_part_name: Optional[str] = None
    scope_status: str
    status: str
    revision: int
    preliminary_risk_score: Optional[int] = None
    preliminary_risk_level: Optional[str] = None
    readiness_indicator: Optional[str] = None
    has_return_comment: bool = False
    created_by: str
    created_at: datetime
    updated_at: datetime


class EcrDetailResponse(BaseModel):
    id: str
    ecr_number: str
    title: str
    description: str
    part_id: Optional[str] = None
    part_name: Optional[str] = None
    requested_part_name: Optional[str] = None
    scope_status: str
    status: str
    revision: int
    active_document_id: Optional[str] = None
    active_document_filename: Optional[str] = None
    revision_history: List[RevisionHistoryItem] = Field(default_factory=list)
    active_analysis_id: Optional[str] = None
    proposed_parameters: Dict[str, float] = Field(default_factory=dict)
    preliminary_risk_score: Optional[int] = None
    preliminary_risk_level: Optional[str] = None
    readiness_indicator: Optional[str] = None
    preliminary_risk_breakdown: Optional[RiskScoreBreakdown] = None
    fix_decisions: List[FixDecisionRecord] = Field(default_factory=list)
    last_return_comment: Optional[Dict[str, Any]] = None
    latest_change_request_run: Optional[AgentRunSummary] = None
    latest_cad_bom_run: Optional[AgentRunSummary] = None
    agent_runs: List[AgentRunSummary] = Field(default_factory=list)
    transitions: List[WorkflowTransitionItem] = Field(default_factory=list)
    created_by: str
    created_at: datetime
    updated_at: datetime


class RunRole1Response(BaseModel):
    ecr: EcrDetailResponse
    change_request_run: AgentRunSummary
    cad_bom_run: AgentRunSummary
