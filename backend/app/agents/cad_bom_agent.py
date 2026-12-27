import time
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.schemas import (
    AffectedBomPart,
    CadBomOutput,
    CadMetricsSnapshot,
    ChangeRequestOutput,
    RiskScoreBreakdown,
)
from app.models.bom import BomItem
from app.services.cad_service import CadService
from app.services.rag_retriever import RagContextPort


def compute_preliminary_risk_score(
    scope_status: str,
    clash_volume_mm3: float,
    min_distance_mm: Optional[float],
    required_clearance_mm: Optional[float],
    affected_part_count: int,
    missing_flag_count: int,
) -> RiskScoreBreakdown:
    """Deterministic preliminary CAD/BOM risk score (0-100) computed purely in Python."""
    if scope_status == "OUT_OF_SCOPE":
        clash_pts = 15
        clash_note = "Out-of-scope baseline penalty (+15 pts; no CAD clash evaluated)."
    elif clash_volume_mm3 > 0:
        scaled = min(20, int(round((clash_volume_mm3 / 2500.0) * 20)))
        clash_pts = min(55, 35 + scaled)
        clash_note = f"Physical clash detected ({clash_volume_mm3} mm³ -> {clash_pts}/55 pts)."
    elif (
        min_distance_mm is not None
        and required_clearance_mm is not None
        and min_distance_mm < required_clearance_mm
    ):
        denom = max(required_clearance_mm, 1.0)
        ratio = min(1.0, (required_clearance_mm - min_distance_mm) / denom)
        clash_pts = 15 + int(round(ratio * 18))
        clash_note = (
            f"Clearance shortfall ({min_distance_mm} mm < {required_clearance_mm} mm -> {clash_pts}/55 pts)."
        )
    else:
        clash_pts = 0
        clash_note = "No clash or clearance shortfall detected (0/55 pts)."

    bom_pts = min(25, max(0, affected_part_count) * 5)
    missing_pts = min(20, max(0, missing_flag_count) * 5)
    total = min(100, clash_pts + bom_pts + missing_pts)

    if total >= 70:
        risk_level = "CRITICAL"
    elif total >= 50:
        risk_level = "HIGH"
    elif total >= 25:
        risk_level = "MEDIUM"
    else:
        risk_level = "LOW"

    needs_revise = (
        scope_status == "OUT_OF_SCOPE"
        or clash_volume_mm3 > 0
        or total >= 50
        or missing_flag_count > 0
    )
    readiness = "REVISE" if needs_revise else "READY_TO_SUBMIT"
    rationale = (
        f"{clash_note} BOM/affected parts: {affected_part_count} ({bom_pts}/25 pts). "
        f"Missing specs: {missing_flag_count} ({missing_pts}/20 pts). "
        f"Total: {total}/100 ({risk_level}) -> {readiness}."
    )
    return RiskScoreBreakdown(
        clash_points=clash_pts,
        bom_points=bom_pts,
        missing_spec_points=missing_pts,
        total_score=total,
        risk_level=risk_level,
        readiness_indicator=readiness,
        rationale=rationale,
    )


def _derive_cad_parameters(
    cr_output: ChangeRequestOutput,
    explicit_params: Dict[str, float],
    cad_service: CadService,
) -> Dict[str, float]:
    """Build parameter dictionary constrained to known parameters for the target part."""
    merged: Dict[str, float] = {}
    if not cr_output.target_part_id:
        return merged

    spec_map = {p["part_id"]: p for p in cad_service.list_parts()}
    spec = spec_map.get(cr_output.target_part_id)
    valid_param_names = {
        param["name"] for param in (spec.get("parameters", []) if spec else [])
    }

    for delta in cr_output.parameter_deltas:
        if delta.after_value is not None and delta.parameter_name in valid_param_names:
            merged[delta.parameter_name] = float(delta.after_value)

    for pname, pval in explicit_params.items():
        if pname in valid_param_names:
            merged[pname] = float(pval)

    return merged


class CadBomAgent:
    """Checks BOM/variants via RagContextPort and exact geometry via CadService (verbatim)."""

    agent_name = "cad_bom_agent"
    model_name = "deterministic-cad-bom-v1"

    def __init__(self, cad_service: CadService, rag_retriever: RagContextPort) -> None:
        self._cad_service = cad_service
        self._rag_retriever = rag_retriever

    def run(
        self,
        db: Session,
        role: str,
        cr_output: ChangeRequestOutput,
        proposed_parameters: Dict[str, float],
    ) -> Tuple[CadBomOutput, Dict[str, Any], int, Dict[str, int]]:
        start = time.perf_counter()
        data_gaps: List[str] = []
        citations: List[str] = list(cr_output.citations)
        affected_parts: List[AffectedBomPart] = []
        variants_set = set(cr_output.affected_variants)

        input_snapshot: Dict[str, Any] = {
            "scope_status": cr_output.scope_status,
            "target_part_id": cr_output.target_part_id,
            "proposed_parameters": proposed_parameters,
            "missing_information_flags": cr_output.missing_information_flags,
        }

        if cr_output.scope_status == "OUT_OF_SCOPE" or not cr_output.target_part_id:
            data_gaps.append(
                "Target part is OUT_OF_SCOPE; CAD clash check and BOM lookup were skipped without fabricating metrics."
            )
            cad_metrics = CadMetricsSnapshot(severity_status="OUT_OF_SCOPE")
            breakdown = compute_preliminary_risk_score(
                scope_status="OUT_OF_SCOPE",
                clash_volume_mm3=0.0,
                min_distance_mm=None,
                required_clearance_mm=None,
                affected_part_count=0,
                missing_flag_count=len(cr_output.missing_information_flags),
            )
            out = CadBomOutput(
                scope_status="OUT_OF_SCOPE",
                affected_parts=[],
                affected_variants=sorted(variants_set),
                cad_metrics=cad_metrics,
                preliminary_risk_score=breakdown.total_score,
                risk_level=breakdown.risk_level,
                readiness_indicator=breakdown.readiness_indicator,
                risk_breakdown=breakdown,
                synthesis=(
                    "The requested part is outside the 6 supported in-scope parts. "
                    "No BOM records or OpenCASCADE clash metrics were fabricated."
                ),
                recommended_next_step=(
                    "Revise the ECR to target one of the 6 supported parts or close this request as out-of-scope."
                ),
                data_gaps=data_gaps,
                citations=sorted(set(citations)),
            )
            latency_ms = int((time.perf_counter() - start) * 1000)
            return out, input_snapshot, latency_ms, {
                "prompt_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0,
            }

        part_id = cr_output.target_part_id

        # 1. Ground BOM & engineering context via RagContextPort
        rag_query = f"{cr_output.target_part_name} {part_id} BOM variant clearance adjacent"
        rag_chunks = self._rag_retriever.retrieve(
            db=db,
            query=rag_query,
            role=role,
            part_filter=part_id,
            top_k=6,
        )
        for ch in rag_chunks:
            citations.append(f"[{ch.filename} {ch.location_label}]")

        # 2. Exact OpenCASCADE / CadService geometry analysis (copy numeric fields verbatim!)
        cad_params = _derive_cad_parameters(cr_output, proposed_parameters, self._cad_service)
        input_snapshot["applied_cad_parameters"] = cad_params
        cad_raw = self._cad_service.run_analysis(
            part_id=part_id,
            parameters=cad_params or None,
            include_fix_suggestions=True,
        )

        pairs = list(cad_raw.get("pairs", []))
        worst_dist = cad_raw.get("worst_min_distance_mm")
        max_clash = float(cad_raw.get("max_clash_volume_mm3", 0.0))
        req_clearance = None
        if pairs:
            req_vals = [
                float(p["required_clearance_mm"])
                for p in pairs
                if p.get("required_clearance_mm") is not None
            ]
            if req_vals:
                req_clearance = max(req_vals)

        overall_status = str(cad_raw.get("overall_status", "PASS"))
        if overall_status not in {"PASS", "WARNING", "CRITICAL"}:
            overall_status = "PASS"

        cad_metrics = CadMetricsSnapshot(
            analysis_id=str(cad_raw["analysis_id"]),
            modified_part_id=str(cad_raw["modified_part_id"]),
            clash_volume_mm3=max_clash,
            min_distance_mm=float(worst_dist) if worst_dist is not None else None,
            required_clearance_mm=req_clearance,
            severity_status=overall_status,  # type: ignore[arg-type]
            manual_redesign_required=bool(cad_raw.get("manual_redesign_required", False)),
            fix_suggestions=list(cad_raw.get("fix_suggestions", [])),
            pairs=pairs,
            parameters_applied={
                k: float(v) for k, v in (cad_raw.get("parameters_applied") or {}).items()
            },
        )

        # 3. Collect affected BOM rows for primary part + clashing/warning neighbor parts
        affected_part_ids = {part_id}
        neighbor_reasons: Dict[str, str] = {}
        for pair in pairs:
            if pair.get("status") in {"WARNING", "CRITICAL"}:
                nid = str(pair["neighbor_part_id"])
                affected_part_ids.add(nid)
                neighbor_reasons[nid] = (
                    f"{pair['status']}: min_distance={pair['min_distance_mm']} mm, "
                    f"clash_volume={pair['clash_volume_mm3']} mm³"
                )

        bom_rows = db.scalars(
            select(BomItem).where(BomItem.part_id.in_(sorted(affected_part_ids)))
        ).all()
        for row in bom_rows:
            for v in row.vehicle_variants or []:
                variants_set.add(str(v))
            reason = (
                "Primary modified part assembly"
                if row.part_id == part_id
                else neighbor_reasons.get(row.part_id, "Adjacent BOM impact")
            )
            affected_parts.append(
                AffectedBomPart(
                    part_number=row.part_number,
                    part_name=row.part_name,
                    part_id=row.part_id,
                    level=row.level,
                    material=row.material,
                    vehicle_variants=list(row.vehicle_variants or []),
                    tier1_supplier=row.tier1_supplier,
                    tier2_supplier=row.tier2_supplier,
                    impact_reason=reason,
                )
            )
        if not bom_rows:
            data_gaps.append(
                f"No structured BOM rows found in database for {', '.join(sorted(affected_part_ids))}."
            )
        if not rag_chunks:
            data_gaps.append(
                f"No indexed RAG document chunks matched {part_id}; upload BOM/reference files for citations."
            )

        breakdown = compute_preliminary_risk_score(
            scope_status="IN_SCOPE",
            clash_volume_mm3=cad_metrics.clash_volume_mm3,
            min_distance_mm=cad_metrics.min_distance_mm,
            required_clearance_mm=cad_metrics.required_clearance_mm,
            affected_part_count=len(affected_parts) or len(affected_part_ids),
            missing_flag_count=len(cr_output.missing_information_flags),
        )

        if breakdown.readiness_indicator == "REVISE":
            next_step = (
                "Review the recommended ECR updates and 3D CAD fix suggestions. Accept/modify a HITL "
                "fix or upload a revised ECR document (v+1) and re-run Role 1 before submitting."
            )
        else:
            next_step = (
                "Preliminary checks passed with acceptable clearance and complete specifications. "
                "You may submit this ECR to the Engineering Manager for Role 2 review."
            )

        synthesis = (
            f"CAD analysis {cad_metrics.analysis_id} reported status {cad_metrics.severity_status} "
            f"(clash_volume_mm3={cad_metrics.clash_volume_mm3}, "
            f"min_distance_mm={cad_metrics.min_distance_mm}). "
            f"{len(affected_parts)} BOM item(s) across {len(variants_set)} variant(s) evaluated. "
            f"Preliminary risk score: {breakdown.total_score}/100 ({breakdown.risk_level}, "
            f"{breakdown.readiness_indicator})."
        )

        output = CadBomOutput(
            scope_status="IN_SCOPE",
            affected_parts=affected_parts,
            affected_variants=sorted(variants_set),
            cad_metrics=cad_metrics,
            preliminary_risk_score=breakdown.total_score,
            risk_level=breakdown.risk_level,
            readiness_indicator=breakdown.readiness_indicator,
            risk_breakdown=breakdown,
            synthesis=synthesis,
            recommended_next_step=next_step,
            data_gaps=data_gaps,
            citations=sorted(set(citations)),
        )
        latency_ms = int((time.perf_counter() - start) * 1000)
        return output, input_snapshot, latency_ms, {
            "prompt_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0,
        }
