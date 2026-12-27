import json
import re
import time
from typing import Any, Dict, List, Optional, Protocol, Tuple

from pydantic import ValidationError

from app.agents.schemas import (
    ChangeRequestOutput,
    ParameterDelta,
    RecommendedEcrUpdate,
)

IN_SCOPE_PARTS: Dict[str, str] = {
    "PART-AID-001": "Air Intake Duct",
    "PART-RSP-002": "Rear Spoiler",
    "PART-FSP-003": "Front Splitter",
    "PART-SSH-004": "Splash Shield",
    "PART-FGR-005": "Front Grille",
    "PART-SSK-006": "Side Skirt",
}

PART_NAME_TO_ID: Dict[str, str] = {name.lower(): pid for pid, name in IN_SCOPE_PARTS.items()}
KNOWN_VARIANTS = ["Base", "GT", "Track", "Performance", "Eco", "Touring"]
DEFAULT_PARAM_BY_PART: Dict[str, Tuple[str, float, str]] = {
    "PART-AID-001": ("forward_offset_mm", 0.0, "mm"),
    "PART-RSP-002": ("stanchion_height_mm", 0.0, "mm"),
    "PART-FSP-003": ("front_extension_mm", 45.0, "mm"),
    "PART-SSH-004": ("forward_extension_mm", 0.0, "mm"),
    "PART-FGR-005": ("depth_rear_mm", 0.0, "mm"),
    "PART-SSK-006": ("forward_extension_mm", 0.0, "mm"),
}

_FROM_TO_MM_RE = re.compile(
    r"from\s+(-?\d+(?:\.\d+)?)\s*mm\s+to\s+(-?\d+(?:\.\d+)?)\s*mm",
    re.IGNORECASE,
)
_PLUS_MM_RE = re.compile(r"\+(\d+(?:\.\d+)?)\s*mm", re.IGNORECASE)
_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)

CHANGE_REQUEST_SYSTEM_PROMPT = (
    "You are the Change Request Agent for an automotive Engineering Change Impact Analyzer. "
    "Analyze the provided ECR document and metadata and return STRICT JSON matching ChangeRequestOutput. "
    "In-scope parts ONLY: Air Intake Duct (PART-AID-001), Rear Spoiler (PART-RSP-002), "
    "Front Splitter (PART-FSP-003), Splash Shield (PART-SSH-004), Front Grille (PART-FGR-005), "
    "and Side Skirt (PART-SSK-006). If the ECR targets any other part, set scope_status='OUT_OF_SCOPE' "
    "and target_part_id=null without inventing part numbers or BOM links. "
    "List every missing dimension, tolerance, clearance, or variant specification in missing_information_flags, "
    "and produce concrete recommended_ecr_updates explaining exactly what the Design Engineer should edit."
)


class StructuredModelRunner(Protocol):
    model_name: str

    def generate_json(self, system_prompt: str, user_prompt: str) -> Tuple[str, Dict[str, int]]: ...


def _strip_json_fences(raw: str) -> str:
    return _FENCE_RE.sub("", (raw or "").strip()).strip()


def _detect_part(
    part_id: Optional[str],
    requested_part_name: Optional[str],
    text: str,
) -> Tuple[str, Optional[str], Optional[str]]:
    if part_id:
        pid = part_id.strip().upper()
        if pid in IN_SCOPE_PARTS:
            return "IN_SCOPE", pid, IN_SCOPE_PARTS[pid]
        return "OUT_OF_SCOPE", None, requested_part_name or part_id

    if requested_part_name:
        low_req = requested_part_name.strip().lower()
        for name_low, pid in PART_NAME_TO_ID.items():
            if name_low in low_req:
                return "IN_SCOPE", pid, IN_SCOPE_PARTS[pid]
        # Explicit part requested that does not match any of the 6 parts
        return "OUT_OF_SCOPE", None, requested_part_name.strip()

    low_text = text.lower()
    for pid, name in IN_SCOPE_PARTS.items():
        if pid.lower() in low_text or name.lower() in low_text:
            return "IN_SCOPE", pid, name

    return "OUT_OF_SCOPE", None, requested_part_name or None


def _detect_change_type(text: str) -> str:
    low = text.lower()
    if any(k in low for k in ("extend", "dimension", "mm", "diameter", "cutout", "offset", "height")):
        return "DIMENSIONAL_MODIFICATION"
    if any(k in low for k in ("reinforce", "thickness", "stiff", "torque", "boss")):
        return "STRUCTURAL_REINFORCEMENT"
    if any(k in low for k in ("material", "pa66", "tpo", "cfrp", "abs", "pp-epdm")):
        return "MATERIAL_CHANGE"
    if any(k in low for k in ("fastener", "bracket", "mount", "clip")):
        return "FASTENER_MOUNTING_CHANGE"
    return "ENGINEERING_CHANGE_REQUEST"


def _detect_variants(text: str) -> List[str]:
    low = text.lower()
    found = [v for v in KNOWN_VARIANTS if re.search(rf"\b{re.escape(v.lower())}\b", low)]
    return found


def _extract_compliance_triggers(text: str, part_id: Optional[str]) -> List[str]:
    low = text.lower()
    triggers: List[str] = []
    if part_id in {"PART-FSP-003", "PART-FGR-005"} or "front" in low or "bumper" in low:
        triggers.append("Pedestrian lower-leg impact & front overhang regulation check")
    if any(k in low for k in ("aero", "downforce", "spoiler", "splitter", "skirt")):
        triggers.append("High-speed aerodynamic load & fastener retention validation")
    if any(k in low for k in ("clearance", "clash", "underbody", "splash")):
        triggers.append("Dynamic thermal/deflection clearance envelope verification")
    if any(k in low for k in ("material", "flammab")):
        triggers.append("Exterior polymer flammability & UV durability compliance")
    return triggers


class GoogleAdkRunner:
    """Google ADK runner backed by Vertex AI (gemini-3-flash-preview) for APP_ENV=development."""

    def __init__(self, model_name: str, project: str, location: str) -> None:
        self.model_name = model_name
        self._project = project
        self._location = location

    def generate_json(self, system_prompt: str, user_prompt: str) -> Tuple[str, Dict[str, int]]:
        import asyncio
        import os

        if self._project:
            os.environ.setdefault("GOOGLE_CLOUD_PROJECT", self._project)
        os.environ.setdefault("GOOGLE_CLOUD_LOCATION", self._location)
        os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "TRUE")

        from google.adk.agents import LlmAgent  # lazy import
        from google.adk.runners import InMemoryRunner  # lazy import
        from google.genai import types as genai_types  # lazy import

        agent = LlmAgent(
            name="change_request_agent",
            model=self.model_name,
            instruction=system_prompt,
        )
        runner = InMemoryRunner(agent=agent, app_name="engineering_change_analysis")

        async def _invoke() -> str:
            session = await runner.session_service.create_session(
                app_name="engineering_change_analysis",
                user_id="system",
            )
            content = genai_types.Content(
                role="user",
                parts=[genai_types.Part(text=user_prompt)],
            )
            chunks: List[str] = []
            async for event in runner.run_async(
                user_id="system",
                session_id=session.id,
                new_message=content,
            ):
                if getattr(event, "content", None) and event.content.parts:
                    for part in event.content.parts:
                        txt = getattr(part, "text", None)
                        if txt:
                            chunks.append(txt)
            return "".join(chunks)

        raw = asyncio.run(_invoke())
        prompt_tok = max(1, len(user_prompt) // 4)
        out_tok = max(1, len(raw) // 4)
        return raw, {
            "prompt_tokens": prompt_tok,
            "output_tokens": out_tok,
            "total_tokens": prompt_tok + out_tok,
        }


class LocalChangeRequestRunner:
    """Deterministic offline structured runner used when APP_ENV=dev."""

    model_name = "local-dev-deterministic"

    def generate_json(self, system_prompt: str, user_prompt: str) -> Tuple[str, Dict[str, int]]:
        payload = json.loads(user_prompt)
        title = str(payload.get("title") or "")
        description = str(payload.get("description") or "")
        doc_text = str(payload.get("document_text") or "")
        doc_filename = payload.get("document_filename")
        requested_part_id = payload.get("part_id")
        requested_part_name = payload.get("requested_part_name")
        proposed_params: Dict[str, float] = dict(payload.get("proposed_parameters") or {})
        combined = "\n".join(x for x in (title, description, doc_text) if x)

        scope_status, resolved_part_id, resolved_part_name = _detect_part(
            requested_part_id, requested_part_name, combined
        )
        change_type = _detect_change_type(combined)
        variants = _detect_variants(combined)
        missing_flags: List[str] = []
        recommendations: List[RecommendedEcrUpdate] = []
        deltas: List[ParameterDelta] = []
        citations: List[str] = []
        if doc_filename:
            citations.append(f"[{doc_filename} p.1]")

        if scope_status == "OUT_OF_SCOPE":
            target_label = requested_part_name or requested_part_id or "unspecified part"
            missing_flags.append(
                f"Target part '{target_label}' is outside the 6 supported in-scope automotive parts."
            )
            recommendations.append(
                RecommendedEcrUpdate(
                    field="part_id",
                    priority="HIGH",
                    action=(
                        "Confirm whether this change maps to one of the 6 supported parts "
                        "(Air Intake Duct, Rear Spoiler, Front Splitter, Splash Shield, Front Grille, Side Skirt) "
                        "or log it as a future-scope request."
                    ),
                    rationale=(
                        "CAD B-Rep clash checking, BOM hierarchy lookups, and supplier impact modeling "
                        "are scoped exclusively to the 6 supported parts."
                    ),
                )
            )
            output = ChangeRequestOutput(
                scope_status="OUT_OF_SCOPE",
                target_part_id=None,
                target_part_name=target_label,
                change_type=change_type,
                summary=(
                    f"ECR '{title}' targets '{target_label}', which is OUT_OF_SCOPE for the current "
                    "6-part analyzer. No part numbers, BOM links, or clash metrics were fabricated."
                ),
                design_engineer_guidance=(
                    "Review the requested part against the 6 in-scope parts. If this ECR truly targets "
                    "an out-of-scope subsystem, close or defer it from this pipeline. If it affects one "
                    "of the 6 supported exterior/aero parts, update the ECR target part and upload a new revision."
                ),
                parameter_deltas=[],
                affected_variants=variants,
                missing_information_flags=missing_flags,
                compliance_triggers=[],
                recommended_ecr_updates=recommendations,
                citations=citations,
            )
        else:
            # Extract dimensional deltas deterministically from text or explicit proposed_parameters
            from_to = _FROM_TO_MM_RE.search(combined)
            default_param, default_before, default_unit = DEFAULT_PARAM_BY_PART.get(
                resolved_part_id or "", ("primary_offset_mm", 0.0, "mm")
            )
            if proposed_params:
                for pname, pval in proposed_params.items():
                    base_val = default_before if pname == default_param else 0.0
                    deltas.append(
                        ParameterDelta(
                            parameter_name=pname,
                            before_value=base_val,
                            after_value=float(pval),
                            unit="mm",
                            notes=f"Extracted from ECR revision parameters ({pval} mm).",
                        )
                    )
            elif from_to:
                deltas.append(
                    ParameterDelta(
                        parameter_name=default_param,
                        before_value=float(from_to.group(1)),
                        after_value=float(from_to.group(2)),
                        unit=default_unit,
                        notes="Parsed explicit before/after dimension from ECR text.",
                    )
                )
            elif (plus := _PLUS_MM_RE.search(combined)) is not None:
                delta_mm = float(plus.group(1))
                deltas.append(
                    ParameterDelta(
                        parameter_name=default_param,
                        before_value=default_before,
                        after_value=round(default_before + delta_mm, 2),
                        unit=default_unit,
                        notes=f"Parsed +{delta_mm}mm relative delta against baseline.",
                    )
                )

            if not doc_text.strip():
                missing_flags.append("Supporting ECR document text is empty or not yet uploaded.")
                recommendations.append(
                    RecommendedEcrUpdate(
                        field="active_document_id",
                        priority="HIGH",
                        action="Upload a complete ECR document (.md, .pdf, .docx, or .txt) describing geometry, variants, and validation targets.",
                        rationale="Traceable document evidence is required for downstream Manager and CCB review.",
                    )
                )
            if not deltas:
                missing_flags.append("No explicit target dimension or numeric parameter delta specified.")
                recommendations.append(
                    RecommendedEcrUpdate(
                        field="proposed_parameters",
                        priority="HIGH",
                        action="Specify exact before/after dimensions (in mm) and fastener/clearance deltas in the ECR revision.",
                        rationale="OpenCASCADE clash verification and risk scoring require explicit numeric parameters.",
                    )
                )
            if not variants:
                missing_flags.append("Affected vehicle variants (e.g., Base, GT, Track) are not explicitly listed.")
                recommendations.append(
                    RecommendedEcrUpdate(
                        field="affected_variants",
                        priority="MEDIUM",
                        action="List all impacted vehicle trim/package variants (e.g., GT, Track) in the ECR header.",
                        rationale="Determines BOM buildability and downstream tooling/supplier scope.",
                    )
                )
            if not any(k in combined.lower() for k in ("clearance", "tolerance", "gap")):
                missing_flags.append("Minimum required clearance or tolerance requirement is not stated.")
                recommendations.append(
                    RecommendedEcrUpdate(
                        field="clearance_spec",
                        priority="MEDIUM",
                        action="Add minimum static/dynamic clearance targets (mm) against adjacent parts.",
                        rationale="Clarifies pass/fail criteria prior to Engineering Manager handoff.",
                    )
                )
            if not any(k in combined.lower() for k in ("torque", "load", "test", "validation", "wind-tunnel")):
                recommendations.append(
                    RecommendedEcrUpdate(
                        field="validation_plan",
                        priority="LOW",
                        action="Document expected validation tests (e.g., aero load, vibration, fastener torque).",
                        rationale="Helps reviewers confirm readiness before escalating to CCB.",
                    )
                )

            compliance = _extract_compliance_triggers(combined, resolved_part_id)
            recommendations.append(
                RecommendedEcrUpdate(
                    field="cad_clearance_check",
                    priority="HIGH" if deltas else "MEDIUM",
                    action=(
                        f"Inspect the CAD/BOM clash metrics and 3D heatmap for {resolved_part_name} "
                        f"({resolved_part_id}); apply or revise any flagged interference before submitting."
                    ),
                    rationale="Resolving physical clashes in Role 1 prevents Manager/CCB rework loops.",
                )
            )
            guidance = (
                f"Review the classified {change_type.replace('_', ' ').lower()} on {resolved_part_name} "
                f"({resolved_part_id}). Address {len(missing_flags)} missing specification flag(s) and "
                "verify adjacent-part clearance in the embedded 3D model. If any clash or high-risk item "
                "is detected, use a HITL fix suggestion or upload a revised ECR (v+1) and re-run Role 1 "
                "before submitting to the Engineering Manager."
            )
            output = ChangeRequestOutput(
                scope_status="IN_SCOPE",
                target_part_id=resolved_part_id,
                target_part_name=resolved_part_name,
                change_type=change_type,
                summary=(
                    f"{resolved_part_name} ({resolved_part_id}) — {change_type.replace('_', ' ').title()}. "
                    f"Variants: {', '.join(variants) if variants else 'Unspecified'}. "
                    f"Missing flags: {len(missing_flags)}."
                ),
                design_engineer_guidance=guidance,
                parameter_deltas=deltas,
                affected_variants=variants,
                missing_information_flags=missing_flags,
                compliance_triggers=compliance,
                recommended_ecr_updates=recommendations,
                citations=citations,
            )

        raw = output.model_dump_json()
        prompt_tok = max(1, len(user_prompt) // 4)
        out_tok = max(1, len(raw) // 4)
        return raw, {
            "prompt_tokens": prompt_tok,
            "output_tokens": out_tok,
            "total_tokens": prompt_tok + out_tok,
        }


class ChangeRequestAgent:
    """Validates ChangeRequestOutput with bounded retry loop."""

    agent_name = "change_request_agent"

    def __init__(self, runner: StructuredModelRunner, max_retries: int = 2) -> None:
        self._runner = runner
        self._max_retries = max_retries

    @property
    def model_name(self) -> str:
        return self._runner.model_name

    def run(
        self,
        input_snapshot: Dict[str, Any],
    ) -> Tuple[ChangeRequestOutput, int, Dict[str, int]]:
        start = time.perf_counter()
        user_prompt = json.dumps(input_snapshot)
        total_tokens = {"prompt_tokens": 0, "output_tokens": 0, "total_tokens": 0}
        last_error: Optional[Exception] = None

        for attempt in range(self._max_retries + 1):
            prompt = user_prompt
            if last_error is not None:
                prompt = (
                    f"{user_prompt}\n\n"
                    f"Previous response failed schema validation (attempt {attempt}): {last_error}. "
                    "Return valid JSON only matching ChangeRequestOutput."
                )
            raw, usage = self._runner.generate_json(CHANGE_REQUEST_SYSTEM_PROMPT, prompt)
            for k in total_tokens:
                total_tokens[k] += int(usage.get(k, 0))
            try:
                cleaned = _strip_json_fences(raw)
                parsed = ChangeRequestOutput.model_validate_json(cleaned)
                latency_ms = int((time.perf_counter() - start) * 1000)
                return parsed, latency_ms, total_tokens
            except (ValidationError, ValueError) as exc:
                last_error = exc

        raise RuntimeError(
            f"ChangeRequestAgent failed schema validation after {self._max_retries + 1} attempts: {last_error}"
        )
