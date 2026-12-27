import json
import time
from typing import Any, Dict, List, Optional, Tuple

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.change_request_agent import StructuredModelRunner, _strip_json_fences
from app.agents.schemas import (
    CadBomOutput,
    ChangeRequestOutput,
    CostLineItem,
    CostRiskOutput,
    ManufacturingOutput,
    Role2RiskBreakdown,
    SupplierOutput,
)
from app.models.bom import BomItem
from app.services.rag_retriever import RagContextPort
from app.services.risk_calculator import compute_cost_and_risk

COST_RISK_SYSTEM_PROMPT = (
    "You are the Cost & Risk Agent for an automotive Engineering Change Impact Analyzer. "
    "Return STRICT JSON matching CostRiskOutput. "
    "Estimate one_time_cost_lines across tooling, fixture, validation, inventory_obsolescence, and scrap, "
    "plus unit_piece_price_delta_usd grounded in the provided BOM unit costs and supplier/manufacturing outputs. "
    "Flag every assumed rate in assumptions[] and missing quote data in data_gaps[]. "
    "All final totals, risk scores, and forced HOLD rules are deterministically recomputed in Python."
)


class LocalCostRiskRunner:
    """Deterministic offline runner for CostRiskAgent when APP_ENV=dev."""

    model_name = "local-dev-cost-risk-v1"

    def generate_json(self, system_prompt: str, user_prompt: str) -> Tuple[str, Dict[str, int]]:
        payload = json.loads(user_prompt)
        scope_status = payload.get("scope_status", "OUT_OF_SCOPE")
        citations: List[str] = list(payload.get("citations") or [])
        data_gaps: List[str] = list(payload.get("data_gaps") or [])
        assumptions: List[str] = []

        if scope_status == "OUT_OF_SCOPE":
            data_gaps.append(
                "Target part is OUT_OF_SCOPE; cost lines were not estimated."
            )
            calc = compute_cost_and_risk(
                scope_status="OUT_OF_SCOPE",
                clash_volume_mm3=0.0,
                min_distance_mm=None,
                required_clearance_mm=None,
                severity_status="OUT_OF_SCOPE",
                single_source_count=0,
                max_lead_time_days=0,
                ppap_pending_count=0,
                tooling_change_count=0,
                fixture_change_count=0,
                validation_req_count=0,
                one_time_cost_lines=[],
                unit_piece_price_delta_usd=0.0,
            )
            out = CostRiskOutput(
                scope_status="OUT_OF_SCOPE",
                one_time_cost_lines=[],
                total_one_time_cost_usd=calc["total_one_time_cost_usd"],  # type: ignore[arg-type]
                unit_piece_price_delta_usd=calc["unit_piece_price_delta_usd"],  # type: ignore[arg-type]
                risk_score=calc["risk_score"],  # type: ignore[arg-type]
                risk_level=calc["risk_level"],  # type: ignore[arg-type]
                recommendation=calc["recommendation"],  # type: ignore[arg-type]
                forced_hold=calc["forced_hold"],  # type: ignore[arg-type]
                forced_hold_reasons=calc["forced_hold_reasons"],  # type: ignore[arg-type]
                risk_breakdown=Role2RiskBreakdown(**calc["risk_breakdown"]),  # type: ignore[arg-type]
                summary="Cost & Risk analysis skipped detailed estimates for OUT_OF_SCOPE part.",
                assumptions=assumptions,
                data_gaps=sorted(set(data_gaps)),
                citations=sorted(set(citations)),
            )
            raw = out.model_dump_json()
            return raw, {
                "prompt_tokens": max(1, len(user_prompt) // 4),
                "output_tokens": max(1, len(raw) // 4),
                "total_tokens": max(2, (len(user_prompt) + len(raw)) // 4),
            }

        tooling_cnt = int(payload.get("tooling_change_count", 0))
        fixture_cnt = int(payload.get("fixture_change_count", 0))
        validation_cnt = int(payload.get("validation_req_count", 0))
        clash_vol = float(payload.get("clash_volume_mm3", 0.0))
        base_unit_cost = float(payload.get("primary_unit_cost_usd", 0.0))
        single_source_cnt = int(payload.get("single_source_count", 0))
        max_lead = int(payload.get("max_lead_time_days", 0))
        ppap_pending_cnt = int(payload.get("ppap_pending_count", 0))

        cost_lines: List[Dict[str, Any]] = [
            {
                "category": "tooling",
                "description": f"Mold / die modification across {max(1, tooling_cnt)} tooling item(s)",
                "amount_usd": round(max(1, tooling_cnt) * 28000.0, 2),
                "basis": "Standard Tier 1 exterior polymer insert rate ($28,000/item baseline)",
            },
            {
                "category": "fixture",
                "description": f"Checking fixtures & torque gauges ({max(1, fixture_cnt)} update(s))",
                "amount_usd": round(max(1, fixture_cnt) * 6500.0, 2),
                "basis": "Standard assembly line fixture update rate ($6,500/fixture)",
            },
            {
                "category": "validation",
                "description": f"Testing & validation gates ({max(1, validation_cnt)} requirement(s))",
                "amount_usd": round(max(1, validation_cnt) * 4500.0, 2),
                "basis": "Bench/vehicle validation allowance ($4,500/test gate)",
            },
            {
                "category": "inventory_obsolescence",
                "description": "Transition obsolescence exposure for prior-rev stock",
                "amount_usd": round(max(2500.0, base_unit_cost * 60.0), 2),
                "basis": f"60 units WIP buffer × ${base_unit_cost:.2f} BOM unit cost",
            },
            {
                "category": "scrap",
                "description": "Trial run-at-rate & ramp scrap allowance",
                "amount_usd": round(max(1500.0, base_unit_cost * 35.0) + (5000.0 if clash_vol > 0 else 0.0), 2),
                "basis": "35 ramp units × BOM unit cost (+$5,000 rework allowance if clash present)",
            },
        ]

        piece_delta = round(max(0.75, base_unit_cost * 0.045) + (1.20 if clash_vol > 0 else 0.0), 2)
        assumptions.append(
            "Baseline tooling ($28k), fixture ($6.5k), and validation ($4.5k) rates used until formal supplier quotes are uploaded to reference/."
        )
        if base_unit_cost <= 0:
            data_gaps.append("Primary BOM unit_cost missing or $0.00; fallback obsolescence/scrap floors applied.")
        else:
            assumptions.append(
                f"Obsolescence and scrap lines derived from database BOM unit cost (${base_unit_cost:.2f})."
            )
        data_gaps.append(
            "Confirm annual build volume & exact phase-in cutover date to finalize amortized piece-price delta."
        )

        calc = compute_cost_and_risk(
            scope_status="IN_SCOPE",
            clash_volume_mm3=clash_vol,
            min_distance_mm=payload.get("min_distance_mm"),
            required_clearance_mm=payload.get("required_clearance_mm"),
            severity_status=str(payload.get("severity_status") or "PASS"),
            single_source_count=single_source_cnt,
            max_lead_time_days=max_lead,
            ppap_pending_count=ppap_pending_cnt,
            tooling_change_count=tooling_cnt,
            fixture_change_count=fixture_cnt,
            validation_req_count=validation_cnt,
            one_time_cost_lines=cost_lines,
            unit_piece_price_delta_usd=piece_delta,
        )

        summary = (
            f"Estimated total one-time cost: ${calc['total_one_time_cost_usd']:,.2f} "
            f"(piece-price delta: +${calc['unit_piece_price_delta_usd']:,.2f}/unit). "
            f"Deterministic risk score: {calc['risk_score']}/100 ({calc['risk_level']}). "
            f"Recommendation: {calc['recommendation']}."
        )
        if calc["forced_hold"]:
            summary += " Forced HOLD triggered: " + " ".join(calc["forced_hold_reasons"])  # type: ignore[arg-type]

        out = CostRiskOutput(
            scope_status="IN_SCOPE",
            one_time_cost_lines=[CostLineItem(**c) for c in cost_lines],
            total_one_time_cost_usd=calc["total_one_time_cost_usd"],  # type: ignore[arg-type]
            unit_piece_price_delta_usd=calc["unit_piece_price_delta_usd"],  # type: ignore[arg-type]
            risk_score=calc["risk_score"],  # type: ignore[arg-type]
            risk_level=calc["risk_level"],  # type: ignore[arg-type]
            recommendation=calc["recommendation"],  # type: ignore[arg-type]
            forced_hold=calc["forced_hold"],  # type: ignore[arg-type]
            forced_hold_reasons=calc["forced_hold_reasons"],  # type: ignore[arg-type]
            risk_breakdown=Role2RiskBreakdown(**calc["risk_breakdown"]),  # type: ignore[arg-type]
            summary=summary,
            assumptions=assumptions,
            data_gaps=sorted(set(data_gaps)),
            citations=sorted(set(citations)),
        )
        raw = out.model_dump_json()
        return raw, {
            "prompt_tokens": max(1, len(user_prompt) // 4),
            "output_tokens": max(1, len(raw) // 4),
            "total_tokens": max(2, (len(user_prompt) + len(raw)) // 4),
        }


class CostRiskAgent:
    """Computes cost breakdown & deterministically enforces Python risk/forced-HOLD calculation."""

    agent_name = "cost_risk_agent"

    def __init__(
        self,
        runner: StructuredModelRunner,
        rag_retriever: RagContextPort,
        max_retries: int = 2,
    ) -> None:
        self._runner = runner
        self._rag_retriever = rag_retriever
        self._max_retries = max_retries

    @property
    def model_name(self) -> str:
        return self._runner.model_name

    def run(
        self,
        db: Session,
        role: str,
        cr_output: ChangeRequestOutput,
        cad_output: CadBomOutput,
        supplier_output: SupplierOutput,
        mfg_output: ManufacturingOutput,
    ) -> Tuple[CostRiskOutput, Dict[str, Any], int, Dict[str, int]]:
        start = time.perf_counter()
        citations: List[str] = sorted(
            set(cad_output.citations + supplier_output.citations + mfg_output.citations)
        )
        data_gaps: List[str] = []

        primary_unit_cost = 0.0
        if cr_output.target_part_id:
            bom_rows = db.scalars(
                select(BomItem).where(BomItem.part_id == cr_output.target_part_id)
            ).all()
            if bom_rows:
                # Prefer level-0 assembly unit cost
                primary = next((b for b in bom_rows if b.level == 0), bom_rows[0])
                primary_unit_cost = float(primary.unit_cost or 0.0)

            rag_chunks = self._rag_retriever.retrieve(
                db=db,
                query=f"{cr_output.target_part_name} tooling cost scrap obsolescence quote",
                role=role,
                part_filter=cr_output.target_part_id,
                top_k=4,
            )
            for ch in rag_chunks:
                citations.append(f"[{ch.filename} {ch.location_label}]")

        all_suppliers = list(supplier_output.tier1_suppliers) + list(supplier_output.tier2_suppliers)
        ppap_pending_count = sum(1 for s in all_suppliers if s.ppap_status.upper() != "APPROVED")

        input_snapshot: Dict[str, Any] = {
            "scope_status": cr_output.scope_status,
            "target_part_id": cr_output.target_part_id,
            "primary_unit_cost_usd": primary_unit_cost,
            "clash_volume_mm3": cad_output.cad_metrics.clash_volume_mm3,
            "min_distance_mm": cad_output.cad_metrics.min_distance_mm,
            "required_clearance_mm": cad_output.cad_metrics.required_clearance_mm,
            "severity_status": cad_output.cad_metrics.severity_status,
            "single_source_count": len(supplier_output.single_source_alerts),
            "max_lead_time_days": supplier_output.max_lead_time_days,
            "ppap_pending_count": ppap_pending_count,
            "tooling_change_count": len(mfg_output.tooling_changes),
            "fixture_change_count": len(mfg_output.fixture_changes),
            "validation_req_count": len(mfg_output.validation_requirements),
            "data_gaps": data_gaps,
            "citations": sorted(set(citations)),
        }

        user_prompt = json.dumps(input_snapshot)
        total_tokens = {"prompt_tokens": 0, "output_tokens": 0, "total_tokens": 0}
        last_error: Optional[Exception] = None

        for attempt in range(self._max_retries + 1):
            prompt = user_prompt
            if last_error is not None:
                prompt = (
                    f"{user_prompt}\n\n"
                    f"Previous response failed schema validation (attempt {attempt}): {last_error}. "
                    "Return valid JSON only matching CostRiskOutput."
                )
            raw, usage = self._runner.generate_json(COST_RISK_SYSTEM_PROMPT, prompt)
            for k in total_tokens:
                total_tokens[k] += int(usage.get(k, 0))
            try:
                parsed = CostRiskOutput.model_validate_json(_strip_json_fences(raw))
                # Always recompute cost sum, weighted risk score, and forced-HOLD deterministically in Python!
                calc = compute_cost_and_risk(
                    scope_status=cr_output.scope_status,
                    clash_volume_mm3=cad_output.cad_metrics.clash_volume_mm3,
                    min_distance_mm=cad_output.cad_metrics.min_distance_mm,
                    required_clearance_mm=cad_output.cad_metrics.required_clearance_mm,
                    severity_status=cad_output.cad_metrics.severity_status,
                    single_source_count=len(supplier_output.single_source_alerts),
                    max_lead_time_days=supplier_output.max_lead_time_days,
                    ppap_pending_count=ppap_pending_count,
                    tooling_change_count=len(mfg_output.tooling_changes),
                    fixture_change_count=len(mfg_output.fixture_changes),
                    validation_req_count=len(mfg_output.validation_requirements),
                    one_time_cost_lines=[c.model_dump() for c in parsed.one_time_cost_lines],
                    unit_piece_price_delta_usd=parsed.unit_piece_price_delta_usd,
                )
                parsed.total_one_time_cost_usd = calc["total_one_time_cost_usd"]  # type: ignore[assignment]
                parsed.unit_piece_price_delta_usd = calc["unit_piece_price_delta_usd"]  # type: ignore[assignment]
                parsed.risk_score = calc["risk_score"]  # type: ignore[assignment]
                parsed.risk_level = calc["risk_level"]  # type: ignore[assignment]
                parsed.recommendation = calc["recommendation"]  # type: ignore[assignment]
                parsed.forced_hold = calc["forced_hold"]  # type: ignore[assignment]
                parsed.forced_hold_reasons = calc["forced_hold_reasons"]  # type: ignore[assignment]
                parsed.risk_breakdown = Role2RiskBreakdown(**calc["risk_breakdown"])  # type: ignore[arg-type]

                latency_ms = int((time.perf_counter() - start) * 1000)
                return parsed, input_snapshot, latency_ms, total_tokens
            except (ValidationError, ValueError) as exc:
                last_error = exc

        raise RuntimeError(
            f"CostRiskAgent failed schema validation after {self._max_retries + 1} attempts: {last_error}"
        )
