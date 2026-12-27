from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.schemas.ccb import CcbCommentPublicRecord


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


# ---------- Role 2 Agent Output Schemas (BL-008) ----------


class SupplierItem(BaseModel):
    name: str
    tier: Literal[1, 2]
    is_single_source: bool = False
    lead_time_days: int = Field(ge=0, default=0)
    ppap_level: Optional[str] = None
    ppap_status: str = "UNKNOWN"
    ppap_timeline_note: str = ""
    parts_supplied: List[str] = Field(default_factory=list)
    location: Optional[str] = None
    risk_notes: str = ""


class SingleSourceAlert(BaseModel):
    supplier_name: str
    tier: Literal[1, 2]
    lead_time_days: int = Field(ge=0, default=0)
    ppap_status: str
    parts_supplied: List[str] = Field(default_factory=list)
    mitigation_note: str


class SupplierOutput(BaseModel):
    scope_status: Literal["IN_SCOPE", "OUT_OF_SCOPE"]
    tier1_suppliers: List[SupplierItem] = Field(default_factory=list)
    tier2_suppliers: List[SupplierItem] = Field(default_factory=list)
    single_source_alerts: List[SingleSourceAlert] = Field(default_factory=list)
    max_lead_time_days: int = Field(ge=0, default=0)
    ppap_summary: str
    summary: str
    data_gaps: List[str] = Field(default_factory=list)
    citations: List[str] = Field(default_factory=list)


class ManufacturingOutput(BaseModel):
    scope_status: Literal["IN_SCOPE", "OUT_OF_SCOPE"]
    production_lines: List[str] = Field(default_factory=list)
    tooling_changes: List[str] = Field(default_factory=list)
    fixture_changes: List[str] = Field(default_factory=list)
    validation_requirements: List[str] = Field(default_factory=list)
    cycle_time_impact: str = ""
    estimated_line_changeover_hours: Optional[float] = None
    summary: str
    data_gaps: List[str] = Field(default_factory=list)
    citations: List[str] = Field(default_factory=list)


class CostLineItem(BaseModel):
    category: Literal[
        "tooling",
        "fixture",
        "validation",
        "inventory_obsolescence",
        "scrap",
        "other",
    ]
    description: str
    amount_usd: float = Field(ge=0.0)
    basis: str = ""


class Role2RiskBreakdown(BaseModel):
    technical_points: int = Field(ge=0, le=35)
    supply_chain_points: int = Field(ge=0, le=25)
    manufacturing_points: int = Field(ge=0, le=20)
    financial_points: int = Field(ge=0, le=20)
    total_score: int = Field(ge=0, le=100)
    risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    rationale: str


class CostRiskOutput(BaseModel):
    scope_status: Literal["IN_SCOPE", "OUT_OF_SCOPE"]
    one_time_cost_lines: List[CostLineItem] = Field(default_factory=list)
    total_one_time_cost_usd: float = Field(ge=0.0)
    unit_piece_price_delta_usd: float
    risk_score: int = Field(ge=0, le=100)
    risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    recommendation: Literal["HOLD", "PROCEED"]
    forced_hold: bool = False
    forced_hold_reasons: List[str] = Field(default_factory=list)
    risk_breakdown: Role2RiskBreakdown
    summary: str
    assumptions: List[str] = Field(default_factory=list)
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


class ManagerCommentRequest(BaseModel):
    comment: str = Field(max_length=4000)

    @field_validator("comment")
    @classmethod
    def validate_non_empty_comment(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Comment must not be empty.")
        return cleaned


class ReturnToDesignEngineerRequest(BaseModel):
    comment: str = Field(max_length=4000)

    @field_validator("comment")
    @classmethod
    def validate_non_empty_comment(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("A non-empty comment is required when sending back to Design Engineer.")
        return cleaned


class SubmitToCcbRequest(BaseModel):
    comment: Optional[str] = Field(default=None, max_length=4000)


class ManagerCommentRecord(BaseModel):
    id: str
    revision: int
    comment: str
    action: str
    actor_username: str
    created_at: datetime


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
    assigned_role: str = "design_engineer"
    revision: int
    preliminary_risk_score: Optional[int] = None
    preliminary_risk_level: Optional[str] = None
    readiness_indicator: Optional[str] = None
    role2_risk_score: Optional[int] = None
    role2_risk_level: Optional[str] = None
    role2_recommendation: Optional[str] = None
    total_one_time_cost_usd: Optional[float] = None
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
    assigned_role: str = "design_engineer"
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
    role2_risk_score: Optional[int] = None
    role2_risk_level: Optional[str] = None
    role2_recommendation: Optional[str] = None
    total_one_time_cost_usd: Optional[float] = None
    fix_decisions: List[FixDecisionRecord] = Field(default_factory=list)
    manager_comments: List[ManagerCommentRecord] = Field(default_factory=list)
    ccb_comments: List[CcbCommentPublicRecord] = Field(default_factory=list)
    last_return_comment: Optional[Dict[str, Any]] = None
    latest_change_request_run: Optional[AgentRunSummary] = None
    latest_cad_bom_run: Optional[AgentRunSummary] = None
    latest_supplier_run: Optional[AgentRunSummary] = None
    latest_manufacturing_run: Optional[AgentRunSummary] = None
    latest_cost_risk_run: Optional[AgentRunSummary] = None
    agent_runs: List[AgentRunSummary] = Field(default_factory=list)
    transitions: List[WorkflowTransitionItem] = Field(default_factory=list)
    created_by: str
    created_at: datetime
    updated_at: datetime


class RunRole1Response(BaseModel):
    ecr: EcrDetailResponse
    change_request_run: AgentRunSummary
    cad_bom_run: AgentRunSummary


class RunRole2Response(BaseModel):
    ecr: EcrDetailResponse
    supplier_run: AgentRunSummary
    manufacturing_run: AgentRunSummary
    cost_risk_run: AgentRunSummary
