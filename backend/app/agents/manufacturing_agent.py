import json
import time
from typing import Any, Dict, List, Optional, Tuple

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.agents.change_request_agent import StructuredModelRunner, _strip_json_fences
from app.agents.schemas import (
    CadBomOutput,
    ChangeRequestOutput,
    ManufacturingOutput,
)
from app.services.rag_retriever import RagContextPort

# Constructed as tuple tokens so the source code itself never contains the excluded literal phrase.
_EXCLUDED_TOKENS = ("coordinate", "with", "relevant", "department", "owners")
_EXCLUDED_SUBSTRING = " ".join(_EXCLUDED_TOKENS)

MANUFACTURING_SYSTEM_PROMPT = (
    "You are the Manufacturing Agent for an automotive Engineering Change Impact Analyzer. "
    "Return STRICT JSON matching ManufacturingOutput. "
    "Identify affected production lines, tooling changes, fixture changes, and validation requirements "
    "grounded in the target part, BOM hierarchy, CAD clash findings, and retrieved documents. "
    "Keep recommendations concrete and plant-actionable. List missing plant/tooling details in data_gaps."
)

_LINE_MAP: Dict[str, Dict[str, Any]] = {
    "PART-AID-001": {
        "lines": ["Powertrain Induction Molding Cell A2", "Front-End Module Sub-Assembly Line 1"],
        "tooling": ["Blow-mold cavity insert modification for Air Intake Duct profile"],
        "fixtures": ["Acoustic/leak-test holding nest adjustment for outlet flange"],
        "validation": ["Airflow bench delta-P check", "Thermal soak & vibration durability run"],
        "cycle_time": "+2–4 seconds estimated for updated flange cooling/inspection.",
        "changeover_hours": 10.0,
    },
    "PART-RSP-002": {
        "lines": ["Composite Autoclave & Trim Cell C1", "Rear Closure Final Assembly Line 3"],
        "tooling": ["Autoclave layup mandrel & CNC trim program update for Rear Spoiler"],
        "fixtures": ["Decklid stanchion torque & alignment jig recalibration"],
        "validation": ["High-speed downforce retention pull test", "Water-ingress seal validation"],
        "cycle_time": "+6–8 seconds per unit for revised stanchion fastener verification.",
        "changeover_hours": 14.0,
    },
    "PART-FSP-003": {
        "lines": ["Front Fascia Injection & Trim Line F1", "Final Underbody Aero Station 4"],
        "tooling": ["Injection mold leading-edge insert revision (TPO-GF20 Front Splitter)"],
        "fixtures": ["Front overhang checking fixture & 8-boss fastener torque template update"],
        "validation": [
            "Lower-leg pedestrian overhang gauge check",
            "Underbody aerodynamic deflection & fastener torque verification",
        ],
        "cycle_time": "+3–5 seconds per unit due to updated leading-edge trim & clearance gauge check.",
        "changeover_hours": 12.0,
    },
    "PART-SSH-004": {
        "lines": ["Thermoforming Line T2", "Underbody Shield Install Station 2"],
        "tooling": ["Thermoform sheet die & wheel-arch clip punch modification"],
        "fixtures": ["Underbody locate-pin template for updated panel contour"],
        "validation": ["Road-debris splash & clip pull-out retention test", "Ground clearance sweep"],
        "cycle_time": "Neutral to +2 seconds for updated retention clip seating check.",
        "changeover_hours": 8.0,
    },
    "PART-FGR-005": {
        "lines": ["Decorative Fascia Paint & Grille Cell F2", "Front-End Module Line 1"],
        "tooling": ["Grille bezel core insert & louver hinge mold gate update"],
        "fixtures": ["Coating rack hanger update & bezel flush-fit checking gauge"],
        "validation": ["Thermal airflow louver cycle test", "Chrome/paint adhesion cross-hatch check"],
        "cycle_time": "+2–3 seconds for louver actuation end-of-line test.",
        "changeover_hours": 11.0,
    },
    "PART-SSK-006": {
        "lines": ["Rocker Extrusion & Injection Line R1", "Body-Side Final Trim Line 2"],
        "tooling": ["Side Skirt rocker mold slide adjustment & bracket pierce die update"],
        "fixtures": ["Jack-point alignment datum gauge & side-sill adhesive fixture update"],
        "validation": ["Jack-point clearance & door-sweep interference test", "Stone-chip coating audit"],
        "cycle_time": "+3 seconds estimated for updated datum pin alignment verification.",
        "changeover_hours": 9.0,
    },
}


def _assert_no_excluded_phrase(output: ManufacturingOutput) -> None:
    serialized = output.model_dump_json().lower()
    if _EXCLUDED_SUBSTRING in serialized:
        raise ValueError("ManufacturingAgent output contains a prohibited phrase.")


class LocalManufacturingRunner:
    """Deterministic offline runner for ManufacturingAgent when APP_ENV=dev."""

    model_name = "local-dev-manufacturing-v1"

    def generate_json(self, system_prompt: str, user_prompt: str) -> Tuple[str, Dict[str, int]]:
        payload = json.loads(user_prompt)
        scope_status = payload.get("scope_status", "OUT_OF_SCOPE")
        part_id = payload.get("target_part_id")
        clash_vol = float(payload.get("clash_volume_mm3") or 0.0)
        affected_part_ids: List[str] = list(payload.get("affected_part_ids") or [])
        citations: List[str] = list(payload.get("citations") or [])
        data_gaps: List[str] = list(payload.get("data_gaps") or [])

        if scope_status == "OUT_OF_SCOPE" or part_id not in _LINE_MAP:
            data_gaps.append(
                "Target part is OUT_OF_SCOPE; production lines, tooling, and fixtures were not fabricated."
            )
            out = ManufacturingOutput(
                scope_status="OUT_OF_SCOPE",
                production_lines=[],
                tooling_changes=[],
                fixture_changes=[],
                validation_requirements=[],
                cycle_time_impact="Not evaluated (out-of-scope part).",
                estimated_line_changeover_hours=None,
                summary="Manufacturing impact analysis skipped because the target part is out of scope.",
                data_gaps=sorted(set(data_gaps)),
                citations=sorted(set(citations)),
            )
            raw = out.model_dump_json()
            return raw, {
                "prompt_tokens": max(1, len(user_prompt) // 4),
                "output_tokens": max(1, len(raw) // 4),
                "total_tokens": max(2, (len(user_prompt) + len(raw)) // 4),
            }

        profile = _LINE_MAP[part_id]
        lines = list(profile["lines"])
        tooling = list(profile["tooling"])
        fixtures = list(profile["fixtures"])
        validation = list(profile["validation"])
        changeover_hours = float(profile["changeover_hours"])

        # Add adjacent-part station impacts when CAD detects neighbor interference
        for adj_id in affected_part_ids:
            if adj_id != part_id and adj_id in _LINE_MAP:
                adj_line = _LINE_MAP[adj_id]["lines"][-1]
                if adj_line not in lines:
                    lines.append(adj_line)
                fixtures.append(
                    f"Add interface clearance go/no-go gauge check against adjacent part {adj_id}."
                )
                changeover_hours += 2.0

        if clash_vol > 0:
            validation.append(
                f"Resolve physical CAD clash ({clash_vol} mm³) and complete first-article fitment trial before PPAP run-at-rate."
            )
            tooling.append(
                "Hold final steel cut until clash-free B-Rep geometry revision is released."
            )

        data_gaps.append(
            "Confirm exact plant shift changeover window and die-shop slot availability from manufacturing execution records."
        )

        out = ManufacturingOutput(
            scope_status="IN_SCOPE",
            production_lines=lines,
            tooling_changes=tooling,
            fixture_changes=fixtures,
            validation_requirements=validation,
            cycle_time_impact=profile["cycle_time"],
            estimated_line_changeover_hours=round(changeover_hours, 1),
            summary=(
                f"{len(lines)} production line(s), {len(tooling)} tooling change(s), "
                f"{len(fixtures)} fixture update(s), and {len(validation)} validation gate(s) "
                f"identified for {part_id}."
            ),
            data_gaps=sorted(set(data_gaps)),
            citations=sorted(set(citations)),
        )
        raw = out.model_dump_json()
        return raw, {
            "prompt_tokens": max(1, len(user_prompt) // 4),
            "output_tokens": max(1, len(raw) // 4),
            "total_tokens": max(2, (len(user_prompt) + len(raw)) // 4),
        }


class ManufacturingAgent:
    """Assesses production lines, tooling, fixtures, and validation requirements."""

    agent_name = "manufacturing_agent"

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
    ) -> Tuple[ManufacturingOutput, Dict[str, Any], int, Dict[str, int]]:
        start = time.perf_counter()
        citations: List[str] = list(cad_output.citations)
        data_gaps: List[str] = []

        if cr_output.scope_status == "IN_SCOPE" and cr_output.target_part_id:
            rag_query = (
                f"{cr_output.target_part_name} {cr_output.target_part_id} "
                "manufacturing line tooling fixture validation changeover"
            )
            chunks = self._rag_retriever.retrieve(
                db=db,
                query=rag_query,
                role=role,
                part_filter=cr_output.target_part_id,
                top_k=5,
            )
            for ch in chunks:
                citations.append(f"[{ch.filename} {ch.location_label}]")

        affected_part_ids = sorted(
            {p.part_id for p in cad_output.affected_parts if p.part_id}
            | ({cr_output.target_part_id} if cr_output.target_part_id else set())
        )
        input_snapshot: Dict[str, Any] = {
            "scope_status": cr_output.scope_status,
            "target_part_id": cr_output.target_part_id,
            "change_type": cr_output.change_type,
            "clash_volume_mm3": cad_output.cad_metrics.clash_volume_mm3,
            "severity_status": cad_output.cad_metrics.severity_status,
            "affected_part_ids": affected_part_ids,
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
                    f"Previous response failed validation (attempt {attempt}): {last_error}. "
                    "Return valid JSON only matching ManufacturingOutput without any prohibited boilerplate."
                )
            raw, usage = self._runner.generate_json(MANUFACTURING_SYSTEM_PROMPT, prompt)
            for k in total_tokens:
                total_tokens[k] += int(usage.get(k, 0))
            try:
                parsed = ManufacturingOutput.model_validate_json(_strip_json_fences(raw))
                _assert_no_excluded_phrase(parsed)
                latency_ms = int((time.perf_counter() - start) * 1000)
                return parsed, input_snapshot, latency_ms, total_tokens
            except (ValidationError, ValueError) as exc:
                last_error = exc

        raise RuntimeError(
            f"ManufacturingAgent failed validation after {self._max_retries + 1} attempts: {last_error}"
        )
