import json
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.change_request_agent import StructuredModelRunner, _strip_json_fences
from app.agents.schemas import (
    CadBomOutput,
    ChangeRequestOutput,
    SingleSourceAlert,
    SupplierItem,
    SupplierOutput,
)
from app.models.bom import BomItem
from app.models.supplier import Supplier
from app.services.rag_retriever import RagContextPort

SUPPLIER_SYSTEM_PROMPT = (
    "You are the Supplier Agent for an automotive Engineering Change Impact Analyzer. "
    "Return STRICT JSON matching SupplierOutput. "
    "Explicitly separate tier1_suppliers and tier2_suppliers using ONLY the retrieved database "
    "and document records provided in the prompt. NEVER invent supplier names, lead times, or PPAP dates. "
    "Highlight every impacted single-source supplier in single_source_alerts. "
    "Record any missing supplier tiers, PPAP schedules, or alternate-source information in data_gaps."
)


def _ppap_timeline_note(supplier: Supplier) -> str:
    level = supplier.ppap_level or "Unspecified"
    status = supplier.ppap_status or "UNKNOWN"
    if status.upper() == "IN_REVIEW":
        est_weeks = max(4, round((supplier.lead_time_days or 28) / 7))
        return f"{level} currently IN_REVIEW; plan ~{est_weeks}+ weeks for renewal completion based on {supplier.lead_time_days}d lead time."
    if status.upper() == "APPROVED":
        return f"{level} APPROVED; delta submission required before ramp (standard lead {supplier.lead_time_days}d)."
    return f"{level} status={status}; confirm PPAP schedule against {supplier.lead_time_days}d lead time."


def _match_suppliers_for_parts(
    db: Session,
    affected_part_ids: Set[str],
    affected_part_numbers: Set[str],
    named_suppliers: Set[str],
) -> List[Supplier]:
    all_suppliers = list(db.scalars(select(Supplier).order_by(Supplier.tier.asc(), Supplier.name.asc())).all())
    matched: List[Supplier] = []
    tokens = {x.upper() for x in (affected_part_ids | affected_part_numbers) if x}
    names_low = {n.strip().lower() for n in named_suppliers if n and n.strip()}
    for sup in all_suppliers:
        sup_parts = {str(p).strip().upper() for p in (sup.parts_supplied or [])}
        if sup.name.strip().lower() in names_low or (sup_parts & tokens):
            matched.append(sup)
    return matched


class LocalSupplierRunner:
    """Deterministic offline runner for SupplierAgent when APP_ENV=dev."""

    model_name = "local-dev-supplier-v1"

    def generate_json(self, system_prompt: str, user_prompt: str) -> Tuple[str, Dict[str, int]]:
        payload = json.loads(user_prompt)
        scope_status = payload.get("scope_status", "OUT_OF_SCOPE")
        records: List[Dict[str, Any]] = list(payload.get("supplier_records") or [])
        citations: List[str] = list(payload.get("citations") or [])
        data_gaps: List[str] = list(payload.get("data_gaps") or [])

        if scope_status == "OUT_OF_SCOPE":
            if not data_gaps:
                data_gaps.append(
                    "Target part is OUT_OF_SCOPE; no supplier records queried or fabricated."
                )
            out = SupplierOutput(
                scope_status="OUT_OF_SCOPE",
                tier1_suppliers=[],
                tier2_suppliers=[],
                single_source_alerts=[],
                max_lead_time_days=0,
                ppap_summary="Out-of-scope request; PPAP timeline not applicable.",
                summary=(
                    "No Tier 1 or Tier 2 suppliers were evaluated because the requested part is "
                    "outside the 6 supported in-scope parts."
                ),
                data_gaps=data_gaps,
                citations=sorted(set(citations)),
            )
            raw = out.model_dump_json()
            return raw, {
                "prompt_tokens": max(1, len(user_prompt) // 4),
                "output_tokens": max(1, len(raw) // 4),
                "total_tokens": max(2, (len(user_prompt) + len(raw)) // 4),
            }

        tier1: List[SupplierItem] = []
        tier2: List[SupplierItem] = []
        alerts: List[SingleSourceAlert] = []
        max_lead = 0
        pending_ppap = 0

        for rec in records:
            tier_val = 1 if int(rec.get("tier", 1)) == 1 else 2
            lead_days = int(rec.get("lead_time_days") or 0)
            max_lead = max(max_lead, lead_days)
            ppap_status = str(rec.get("ppap_status") or "UNKNOWN")
            if ppap_status.upper() != "APPROVED":
                pending_ppap += 1
            item = SupplierItem(
                name=str(rec["name"]),
                tier=tier_val,  # type: ignore[arg-type]
                is_single_source=bool(rec.get("is_single_source", False)),
                lead_time_days=lead_days,
                ppap_level=rec.get("ppap_level"),
                ppap_status=ppap_status,
                ppap_timeline_note=str(rec.get("ppap_timeline_note") or ""),
                parts_supplied=[str(p) for p in (rec.get("parts_supplied") or [])],
                location=rec.get("location"),
                risk_notes=str(rec.get("risk_notes") or ""),
            )
            if tier_val == 1:
                tier1.append(item)
            else:
                tier2.append(item)
            if item.is_single_source:
                alerts.append(
                    SingleSourceAlert(
                        supplier_name=item.name,
                        tier=tier_val,  # type: ignore[arg-type]
                        lead_time_days=item.lead_time_days,
                        ppap_status=item.ppap_status,
                        parts_supplied=item.parts_supplied,
                        mitigation_note=(
                            f"Single-source Tier {tier_val} dependency ({item.lead_time_days}d lead). "
                            "Evaluate safety stock buffer and backup qualification timing before freeze."
                        ),
                    )
                )

        if not tier1:
            data_gaps.append("No Tier 1 supplier records matched the impacted BOM parts.")
        if not tier2:
            data_gaps.append("No Tier 2 sub-tier supplier records matched the impacted BOM parts.")
        if not records:
            data_gaps.append("No supplier database rows matched; upload supplier matrix under reference/.")

        ppap_summary = (
            f"{len(tier1)} Tier 1 and {len(tier2)} Tier 2 supplier(s) evaluated; "
            f"{len(alerts)} single-source alert(s); "
            f"{pending_ppap} supplier(s) with non-APPROVED PPAP status; "
            f"longest lead time {max_lead} days."
        )
        summary = (
            f"Identified {len(tier1)} Tier 1 and {len(tier2)} Tier 2 supplier(s) across impacted BOM items. "
            f"{len(alerts)} single-source supplier(s) require proactive lead-time and continuity tracking."
            if records
            else "No matching supplier records found in database; see data_gaps."
        )

        out = SupplierOutput(
            scope_status="IN_SCOPE",
            tier1_suppliers=tier1,
            tier2_suppliers=tier2,
            single_source_alerts=alerts,
            max_lead_time_days=max_lead,
            ppap_summary=ppap_summary,
            summary=summary,
            data_gaps=sorted(set(data_gaps)),
            citations=sorted(set(citations)),
        )
        raw = out.model_dump_json()
        return raw, {
            "prompt_tokens": max(1, len(user_prompt) // 4),
            "output_tokens": max(1, len(raw) // 4),
            "total_tokens": max(2, (len(user_prompt) + len(raw)) // 4),
        }


class SupplierAgent:
    """Identifies Tier 1 & Tier 2 suppliers, single-source risks, lead times, and PPAP timelines."""

    agent_name = "supplier_agent"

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
    ) -> Tuple[SupplierOutput, Dict[str, Any], int, Dict[str, int]]:
        start = time.perf_counter()
        citations: List[str] = list(cad_output.citations)
        data_gaps: List[str] = []

        affected_part_ids: Set[str] = set()
        affected_part_numbers: Set[str] = set()
        named_suppliers: Set[str] = set()

        if cr_output.target_part_id:
            affected_part_ids.add(cr_output.target_part_id)
        for p in cad_output.affected_parts:
            affected_part_ids.add(p.part_id)
            affected_part_numbers.add(p.part_number)
            if p.tier1_supplier:
                named_suppliers.add(p.tier1_supplier)
            if p.tier2_supplier:
                named_suppliers.add(p.tier2_supplier)

        # Pull BOM supplier names for any adjacent clashing part too
        if affected_part_ids:
            bom_rows = db.scalars(
                select(BomItem).where(BomItem.part_id.in_(sorted(affected_part_ids)))
            ).all()
            for row in bom_rows:
                affected_part_numbers.add(row.part_number)
                if row.tier1_supplier:
                    named_suppliers.add(row.tier1_supplier)
                if row.tier2_supplier:
                    named_suppliers.add(row.tier2_supplier)

        supplier_records: List[Dict[str, Any]] = []
        if cr_output.scope_status == "IN_SCOPE" and affected_part_ids:
            rag_query = (
                f"{cr_output.target_part_name} {' '.join(sorted(affected_part_ids))} "
                "supplier tier 1 tier 2 single source lead time PPAP"
            )
            chunks = self._rag_retriever.retrieve(
                db=db,
                query=rag_query,
                role=role,
                part_filter=cr_output.target_part_id,
                top_k=6,
            )
            for ch in chunks:
                citations.append(f"[{ch.filename} {ch.location_label}]")
            if not chunks:
                data_gaps.append(
                    "No indexed supplier reference chunks matched this part; relying on structured DB supplier rows."
                )

            matched = _match_suppliers_for_parts(
                db, affected_part_ids, affected_part_numbers, named_suppliers
            )
            for sup in matched:
                supplier_records.append(
                    {
                        "name": sup.name,
                        "tier": sup.tier,
                        "is_single_source": sup.is_single_source,
                        "lead_time_days": sup.lead_time_days,
                        "ppap_level": sup.ppap_level,
                        "ppap_status": sup.ppap_status,
                        "ppap_timeline_note": _ppap_timeline_note(sup),
                        "parts_supplied": list(sup.parts_supplied or []),
                        "location": sup.location,
                        "risk_notes": sup.risk_notes or "",
                    }
                )
        else:
            data_gaps.append(
                "Target part is OUT_OF_SCOPE; supplier matrix lookup skipped without fabricating supplier names."
            )

        input_snapshot: Dict[str, Any] = {
            "scope_status": cr_output.scope_status,
            "target_part_id": cr_output.target_part_id,
            "affected_part_ids": sorted(affected_part_ids),
            "affected_part_numbers": sorted(affected_part_numbers),
            "supplier_records": supplier_records,
            "data_gaps": data_gaps,
            "citations": sorted(set(citations)),
        }

        user_prompt = json.dumps(input_snapshot)
        total_tokens = {"prompt_tokens": 0, "output_tokens": 0, "total_tokens": 0}
        last_error: Optional[Exception] = None
        allowed_names = {r["name"] for r in supplier_records}

        for attempt in range(self._max_retries + 1):
            prompt = user_prompt
            if last_error is not None:
                prompt = (
                    f"{user_prompt}\n\n"
                    f"Previous response failed schema validation (attempt {attempt}): {last_error}. "
                    "Return valid JSON only matching SupplierOutput."
                )
            raw, usage = self._runner.generate_json(SUPPLIER_SYSTEM_PROMPT, prompt)
            for k in total_tokens:
                total_tokens[k] += int(usage.get(k, 0))
            try:
                parsed = SupplierOutput.model_validate_json(_strip_json_fences(raw))
                # Hard anti-hallucination filter: keep only suppliers present in DB snapshot.
                t1 = [s for s in parsed.tier1_suppliers if s.name in allowed_names]
                t2 = [s for s in parsed.tier2_suppliers if s.name in allowed_names]
                alerts = [a for a in parsed.single_source_alerts if a.supplier_name in allowed_names]
                if len(t1) != len(parsed.tier1_suppliers) or len(t2) != len(parsed.tier2_suppliers):
                    parsed.data_gaps.append(
                        "Filtered unverified supplier name(s) not present in retrieved supplier records."
                    )
                parsed.tier1_suppliers = t1
                parsed.tier2_suppliers = t2
                parsed.single_source_alerts = alerts
                parsed.max_lead_time_days = max(
                    [s.lead_time_days for s in (*t1, *t2)] or [0]
                )
                latency_ms = int((time.perf_counter() - start) * 1000)
                return parsed, input_snapshot, latency_ms, total_tokens
            except (ValidationError, ValueError) as exc:
                last_error = exc

        raise RuntimeError(
            f"SupplierAgent failed schema validation after {self._max_retries + 1} attempts: {last_error}"
        )
