import io
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional
from xml.sax.saxutils import escape as xml_escape

from fastapi import HTTPException, status
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.schemas.ccb import ConsolidatedEcrPackage
from app.services.storage import StorageProvider

ReportFormat = Literal["pdf", "md"]

_EXCLUDED_PHRASE_RE = re.compile(
    r"coordinate\s+with\s+relevant\s+department\s+owners\.?",
    re.IGNORECASE,
)
_SAFE_KEY_PART_RE = re.compile(r"[^A-Za-z0-9_-]+")


@dataclass(frozen=True)
class ExportedReportArtifact:
    object_key: str
    format: ReportFormat
    content_type: str
    download_filename: str
    ecr_id: str
    revision: int
    generated_at: str
    requested_by: str
    data: bytes

    @property
    def byte_size(self) -> int:
        return len(self.data)


def validate_report_format(raw_format: str) -> ReportFormat:
    normalized = (raw_format or "").strip().lower()
    if normalized not in {"pdf", "md"}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported report format '{raw_format}'. Allowed values: 'pdf', 'md'.",
        )
    return normalized  # type: ignore[return-value]


def _safe_segment(raw: str, fallback: str = "ecr") -> str:
    cleaned = _SAFE_KEY_PART_RE.sub("_", (raw or "").strip()).strip("_-")
    return (cleaned or fallback)[:80]


def _scrub_excluded(text: Any) -> str:
    raw = str(text) if text is not None else ""
    cleaned = _EXCLUDED_PHRASE_RE.sub("", raw)
    return re.sub(r"[ \t]{2,}", " ", cleaned).strip()


def _md_cell(value: Any) -> str:
    s = _scrub_excluded(value)
    return s.replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def _pdf_text(value: Any) -> str:
    return xml_escape(_scrub_excluded(value)).replace("\n", "<br/>")


def _fmt_value(value: Any, fallback: str = "—") -> str:
    if value is None or value == "":
        return fallback
    return str(value)


def _fmt_cost(value: Any) -> str:
    if value is None:
        return "—"
    try:
        num = float(value)
        return f"${num:,.2f}"
    except (TypeError, ValueError):
        return str(value)


def _content_type_for(fmt: ReportFormat) -> str:
    return "application/pdf" if fmt == "pdf" else "text/markdown; charset=utf-8"


def _build_report_keys(
    ecr_id: str,
    ecr_number: str,
    revision: int,
    fmt: ReportFormat,
    generated_dt: datetime,
) -> tuple[str, str]:
    safe_id = _safe_segment(ecr_id, fallback="ecr")
    safe_num = _safe_segment(ecr_number, fallback=safe_id)
    ts = generated_dt.strftime("%Y%m%dT%H%M%S%fZ")
    filename = f"{safe_num}-v{revision}-{ts}.{fmt}"
    object_key = f"reports/{safe_id}/v{revision}-{ts}.{fmt}"
    return object_key, filename


def _extract_sections(pkg: ConsolidatedEcrPackage, generated_at: str, requested_by: str) -> Dict[str, Any]:
    data = pkg.model_dump(mode="json")
    ecr = data.get("ecr") or {}
    sec = data.get("sections") or {}
    return {
        "ecr": ecr,
        "exec": sec.get("executive_summary") or {},
        "cr": sec.get("change_request"),
        "cad": sec.get("cad_bom") or {},
        "supplier": sec.get("supplier"),
        "manufacturing": sec.get("manufacturing"),
        "cost_risk": sec.get("cost_risk"),
        "audit_timeline": sec.get("audit_timeline") or [],
        "requires_override": bool(data.get("requires_override")),
        "override_triggers": data.get("override_triggers") or [],
        # Q2: Never include edit_history in exported reports.
        "ccb_comments": [
            {
                "revision": c.get("revision"),
                "section_key": c.get("section_key"),
                "comment": c.get("comment"),
                "is_edited": bool(c.get("is_edited")),
                "author_username": c.get("author_username"),
                "updated_at": c.get("updated_at"),
                "created_at": c.get("created_at"),
            }
            for c in (data.get("ccb_comments") or [])
        ],
        "ccb_decisions": data.get("ccb_decisions") or [],
        "generated_at": generated_at,
        "requested_by": requested_by,
    }


def render_markdown_report(
    pkg: ConsolidatedEcrPackage,
    generated_at: str,
    requested_by: str,
) -> str:
    ctx = _extract_sections(pkg, generated_at, requested_by)
    ecr = ctx["ecr"]
    ex = ctx["exec"]
    cr = ctx["cr"]
    cad = ctx["cad"]
    cad_out = cad.get("agent_output") or None
    cad_metrics = (cad_out or {}).get("cad_metrics") or {}
    sup = ctx["supplier"]
    mfg = ctx["manufacturing"]
    cost = ctx["cost_risk"]

    lines: List[str] = []
    lines.append(f"# Consolidated Engineering Change Impact Report — {_scrub_excluded(ex.get('ecr_number') or ecr.get('ecr_number'))}")
    lines.append("")
    lines.append("## Cover Metadata")
    lines.append("")
    lines.append("| Field | Value |")
    lines.append("|---|---|")
    for label, val in [
        ("ECR Number", ex.get("ecr_number") or ecr.get("ecr_number")),
        ("Title", ex.get("title") or ecr.get("title")),
        ("Target Part", ex.get("part_name") or ex.get("requested_part_name") or ex.get("part_id")),
        ("Scope Status", ex.get("scope_status") or ecr.get("scope_status")),
        ("Revision", f"v{ex.get('revision') or ecr.get('revision') or 1}"),
        ("Workflow Status", ex.get("status") or ecr.get("status")),
        ("Assigned Role", ex.get("assigned_role") or ecr.get("assigned_role")),
        ("Generated At (UTC)", generated_at),
        ("Requested By", requested_by),
    ]:
        lines.append(f"| {label} | {_md_cell(_fmt_value(val))} |")

    lines.append("")
    lines.append("## 1. Executive Summary")
    lines.append("")
    rec = ex.get("role2_recommendation") or "Pending Role 2"
    risk_score = ex.get("role2_risk_score") if ex.get("role2_risk_score") is not None else ex.get("preliminary_risk_score")
    lines.append(f"- **Recommendation:** `{_scrub_excluded(rec)}`")
    lines.append(f"- **Risk Score:** `{_fmt_value(risk_score)}` / 100")
    lines.append(f"- **Total One-Time Cost (USD):** `{_fmt_cost(ex.get('total_one_time_cost_usd'))}`")
    if ctx["requires_override"]:
        lines.append(f"- **Override Triggers:** {', '.join(ctx['override_triggers'])}")
    if ex.get("description"):
        lines.append(f"- **Description:** {_scrub_excluded(ex.get('description'))}")

    lines.append("")
    lines.append("## 2. Change Request Analysis")
    lines.append("")
    if not cr:
        lines.append("_Data unavailable / not yet generated for this section._")
    else:
        lines.append(f"- **Scope:** `{_scrub_excluded(cr.get('scope_status'))}` | **Type:** `{_scrub_excluded(cr.get('change_type'))}`")
        lines.append(f"- **Summary:** {_scrub_excluded(cr.get('summary'))}")
        if cr.get("missing_information_flags"):
            lines.append("- **Missing Information Flags:**")
            for flag in cr["missing_information_flags"]:
                lines.append(f"  - {_scrub_excluded(flag)}")
        if cr.get("recommended_ecr_updates"):
            lines.append("- **Recommended ECR Updates:**")
            for u in cr["recommended_ecr_updates"]:
                lines.append(
                    f"  - [{_scrub_excluded(u.get('priority'))}] **{_scrub_excluded(u.get('field'))}**: {_scrub_excluded(u.get('action'))}"
                )
        if cr.get("citations"):
            lines.append(f"- **Citations:** {', '.join(_scrub_excluded(c) for c in cr['citations'])}")

    lines.append("")
    lines.append("## 3. CAD/BOM & 3D Interference Summary")
    lines.append("")
    if not cad_out:
        lines.append("_Data unavailable / not yet generated for this section._")
    else:
        lines.append("| Metric | Value |")
        lines.append("|---|---|")
        lines.append(f"| Analysis ID | {_md_cell(_fmt_value(cad.get('active_analysis_id') or cad_metrics.get('analysis_id')))} |")
        lines.append(f"| Clash Volume (mm³) | {_md_cell(_fmt_value(cad_metrics.get('clash_volume_mm3', 0.0)))} |")
        lines.append(f"| Min Distance (mm) | {_md_cell(_fmt_value(cad_metrics.get('min_distance_mm')))} |")
        lines.append(f"| Required Clearance (mm) | {_md_cell(_fmt_value(cad_metrics.get('required_clearance_mm')))} |")
        lines.append(f"| Severity Status | {_md_cell(_fmt_value(cad_metrics.get('severity_status')))} |")
        lines.append("")
        lines.append(_scrub_excluded(cad_out.get("synthesis")))
        if cad_out.get("affected_parts"):
            lines.append("")
            lines.append("| Part Number | Part Name | Level | Material | Tier 1 | Reason |")
            lines.append("|---|---|---|---|---|---|")
            for p in cad_out["affected_parts"]:
                lines.append(
                    f"| {_md_cell(p.get('part_number'))} | {_md_cell(p.get('part_name'))} | {_md_cell(p.get('level'))} | "
                    f"{_md_cell(p.get('material'))} | {_md_cell(p.get('tier1_supplier'))} | {_md_cell(p.get('impact_reason'))} |"
                )
        if cad_out.get("data_gaps"):
            lines.append("")
            lines.append(f"- **Data Gaps:** {'; '.join(_scrub_excluded(g) for g in cad_out['data_gaps'])}")
        if cad_out.get("citations"):
            lines.append(f"- **Citations:** {', '.join(_scrub_excluded(c) for c in cad_out['citations'])}")

    fix_decisions = cad.get("fix_decisions") or []
    if fix_decisions:
        lines.append("")
        lines.append("### Automated Fix Suggestions (HITL Decisions)")
        lines.append("")
        for fd in fix_decisions:
            lines.append(
                f"- **{_scrub_excluded(fd.get('suggestion_id'))}** — `{_scrub_excluded(fd.get('decision'))}` "
                f"(by {_scrub_excluded(fd.get('actor_username'))}, v{fd.get('revision')})"
                + (f": {_scrub_excluded(fd.get('comment'))}" if fd.get("comment") else "")
            )

    lines.append("")
    lines.append("## 4. Supplier Impact (Tier 1 & Tier 2)")
    lines.append("")
    if not sup:
        lines.append("_Data unavailable / not yet generated for this section._")
    else:
        lines.append(_scrub_excluded(sup.get("summary")))
        if sup.get("single_source_alerts"):
            lines.append("")
            lines.append("### Single-Source Alerts")
            for a in sup["single_source_alerts"]:
                lines.append(
                    f"- **{_scrub_excluded(a.get('supplier_name'))}** (Tier {a.get('tier')}, {a.get('lead_time_days')} days): {_scrub_excluded(a.get('mitigation_note'))}"
                )
        for tier_label, key in [("Tier 1 Suppliers", "tier1_suppliers"), ("Tier 2 Suppliers", "tier2_suppliers")]:
            rows = sup.get(key) or []
            lines.append("")
            lines.append(f"### {tier_label}")
            if not rows:
                lines.append("_None listed._")
            else:
                lines.append("| Supplier | Single Source | Lead Time (days) | PPAP | Notes |")
                lines.append("|---|---|---|---|---|")
                for s in rows:
                    ppap = f"{s.get('ppap_level') or 'N/A'} / {s.get('ppap_status') or 'UNKNOWN'}"
                    notes = f"{s.get('ppap_timeline_note') or ''} {s.get('risk_notes') or ''}".strip()
                    lines.append(
                        f"| {_md_cell(s.get('name'))} | {'Yes' if s.get('is_single_source') else 'No'} | "
                        f"{_md_cell(s.get('lead_time_days', 0))} | {_md_cell(ppap)} | {_md_cell(notes)} |"
                    )
        if sup.get("data_gaps"):
            lines.append(f"\n- **Data Gaps:** {'; '.join(_scrub_excluded(g) for g in sup['data_gaps'])}")
        if sup.get("citations"):
            lines.append(f"- **Citations:** {', '.join(_scrub_excluded(c) for c in sup['citations'])}")

    lines.append("")
    lines.append("## 5. Manufacturing Impact")
    lines.append("")
    if not mfg:
        lines.append("_Data unavailable / not yet generated for this section._")
    else:
        lines.append(_scrub_excluded(mfg.get("summary")))
        lines.append("")
        lines.append(f"- **Production Lines:** {', '.join(_scrub_excluded(x) for x in (mfg.get('production_lines') or [])) or '—'}")
        lines.append(f"- **Cycle Time Impact:** {_scrub_excluded(mfg.get('cycle_time_impact') or '—')}")
        lines.append(f"- **Estimated Changeover (hrs):** {_fmt_value(mfg.get('estimated_line_changeover_hours'))}")
        for label, key in [
            ("Tooling Changes", "tooling_changes"),
            ("Fixture Changes", "fixture_changes"),
            ("Validation Requirements", "validation_requirements"),
        ]:
            items = mfg.get(key) or []
            lines.append(f"- **{label}:**")
            if items:
                for it in items:
                    lines.append(f"  - {_scrub_excluded(it)}")
            else:
                lines.append("  - —")
        if mfg.get("data_gaps"):
            lines.append(f"- **Data Gaps:** {'; '.join(_scrub_excluded(g) for g in mfg['data_gaps'])}")
        if mfg.get("citations"):
            lines.append(f"- **Citations:** {', '.join(_scrub_excluded(c) for c in mfg['citations'])}")

    lines.append("")
    lines.append("## 6. Cost & Risk Recommendation")
    lines.append("")
    if not cost:
        lines.append("_Data unavailable / not yet generated for this section._")
    else:
        lines.append(f"- **Recommendation:** `{_scrub_excluded(cost.get('recommendation'))}`")
        lines.append(f"- **Risk Score:** `{_fmt_value(cost.get('risk_score'))}` / 100 (`{_scrub_excluded(cost.get('risk_level'))}`)")
        lines.append(f"- **Total One-Time Cost (USD):** `{_fmt_cost(cost.get('total_one_time_cost_usd'))}`")
        lines.append(f"- **Unit Piece Price Delta (USD):** `{_fmt_cost(cost.get('unit_piece_price_delta_usd'))}`")
        if cost.get("forced_hold"):
            lines.append(f"- **Forced HOLD Reasons:** {'; '.join(_scrub_excluded(r) for r in (cost.get('forced_hold_reasons') or []))}")
        lines.append("")
        lines.append(_scrub_excluded(cost.get("summary")))
        if cost.get("one_time_cost_lines"):
            lines.append("")
            lines.append("| Category | Description | Amount (USD) | Basis |")
            lines.append("|---|---|---|---|")
            for cl in cost["one_time_cost_lines"]:
                lines.append(
                    f"| {_md_cell(cl.get('category'))} | {_md_cell(cl.get('description'))} | "
                    f"{_fmt_cost(cl.get('amount_usd'))} | {_md_cell(cl.get('basis'))} |"
                )
        if cost.get("data_gaps"):
            lines.append(f"\n- **Data Gaps:** {'; '.join(_scrub_excluded(g) for g in cost['data_gaps'])}")
        if cost.get("citations"):
            lines.append(f"- **Citations:** {', '.join(_scrub_excluded(c) for c in cost['citations'])}")

    lines.append("")
    lines.append("## 7. Updated CCB Review Comments")
    lines.append("")
    if not ctx["ccb_comments"]:
        lines.append("_No CCB review comments recorded._")
    else:
        lines.append("_Showing latest wording only (prior-wording edit history remains restricted to Chief Engineer UI/API)._")
        lines.append("")
        for c in ctx["ccb_comments"]:
            edited_tag = f" [Edited · {c.get('updated_at')}]" if c.get("is_edited") else f" [{c.get('created_at')}]"
            lines.append(
                f"- **{_scrub_excluded(c.get('author_username'))}** (`{_scrub_excluded(c.get('section_key'))}`, v{c.get('revision')}){edited_tag}: {_scrub_excluded(c.get('comment'))}"
            )

    lines.append("")
    lines.append("## 8. Decision & Revision Audit Trail")
    lines.append("")
    if not ctx["audit_timeline"]:
        lines.append("_No audit events recorded._")
    else:
        lines.append("| Timestamp | Rev | Event | Actor | Role | Detail |")
        lines.append("|---|---|---|---|---|---|")
        for ev in ctx["audit_timeline"]:
            detail = _md_cell(ev.get("detail") or "")
            if ev.get("override_acknowledged"):
                detail = f"[OVERRIDE] {detail}"
            if ev.get("target_role"):
                detail = f"[→ {ev.get('target_role')}] {detail}"
            lines.append(
                f"| {_md_cell(ev.get('timestamp'))} | v{_md_cell(ev.get('revision'))} | "
                f"{_md_cell(ev.get('label'))} | {_md_cell(ev.get('actor'))} | "
                f"{_md_cell(ev.get('role'))} | {detail} |"
            )

    rendered = "\n".join(lines) + "\n"
    return _scrub_excluded(rendered) + "\n"


def _make_pdf_table(rows: List[List[str]], col_widths: List[float], body_style: ParagraphStyle, header_style: ParagraphStyle) -> Table:
    formatted = []
    for idx, row in enumerate(rows):
        style = header_style if idx == 0 else body_style
        formatted.append([Paragraph(_pdf_text(cell), style) for cell in row])
    tbl = Table(formatted, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F2942")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return tbl


def render_pdf_report(
    pkg: ConsolidatedEcrPackage,
    generated_at: str,
    requested_by: str,
) -> bytes:
    ctx = _extract_sections(pkg, generated_at, requested_by)
    ecr = ctx["ecr"]
    ex = ctx["exec"]
    cr = ctx["cr"]
    cad = ctx["cad"]
    cad_out = cad.get("agent_output") or None
    cad_metrics = (cad_out or {}).get("cad_metrics") or {}
    sup = ctx["supplier"]
    mfg = ctx["manufacturing"]
    cost = ctx["cost_risk"]

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=LETTER,
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.55 * inch,
        title=f"ECR Report {ex.get('ecr_number') or ecr.get('ecr_number')}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "EcrTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.HexColor("#0F2942"),
        spaceAfter=6,
    )
    h2_style = ParagraphStyle(
        "EcrH2",
        parent=styles["Heading2"],
        fontSize=11.5,
        textColor=colors.HexColor("#0F2942"),
        spaceBefore=12,
        spaceAfter=4,
    )
    body_style = ParagraphStyle("EcrBody", parent=styles["Normal"], fontSize=8.5, leading=11)
    header_style = ParagraphStyle(
        "EcrTh", parent=styles["Normal"], fontSize=8.2, leading=10, textColor=colors.white
    )

    story: List[Any] = []
    ecr_num = _fmt_value(ex.get("ecr_number") or ecr.get("ecr_number"))
    story.append(Paragraph(_pdf_text(f"Consolidated Engineering Change Impact Report — {ecr_num}"), title_style))
    story.append(Paragraph(_pdf_text(f"Generated: {generated_at} | Requested by: {requested_by}"), body_style))
    story.append(Spacer(1, 8))

    cover_rows = [
        ["Field", "Value"],
        ["ECR Number", ecr_num],
        ["Title", _fmt_value(ex.get("title") or ecr.get("title"))],
        ["Target Part", _fmt_value(ex.get("part_name") or ex.get("requested_part_name") or ex.get("part_id"))],
        ["Scope Status", _fmt_value(ex.get("scope_status") or ecr.get("scope_status"))],
        ["Revision", f"v{ex.get('revision') or ecr.get('revision') or 1}"],
        ["Workflow Status", _fmt_value(ex.get("status") or ecr.get("status"))],
        ["Assigned Role", _fmt_value(ex.get("assigned_role") or ecr.get("assigned_role"))],
    ]
    story.append(_make_pdf_table(cover_rows, [2.1 * inch, 5.2 * inch], body_style, header_style))

    # 1. Executive Summary
    story.append(Paragraph("1. Executive Summary", h2_style))
    rec = ex.get("role2_recommendation") or "Pending Role 2"
    risk_score = ex.get("role2_risk_score") if ex.get("role2_risk_score") is not None else ex.get("preliminary_risk_score")
    exec_rows = [
        ["Recommendation", "Risk Score", "Total One-Time Cost (USD)", "Override Triggers"],
        [
            str(rec),
            f"{_fmt_value(risk_score)} / 100",
            _fmt_cost(ex.get("total_one_time_cost_usd")),
            ", ".join(ctx["override_triggers"]) or "None",
        ],
    ]
    story.append(_make_pdf_table(exec_rows, [1.5 * inch, 1.4 * inch, 1.9 * inch, 2.5 * inch], body_style, header_style))
    if ex.get("description"):
        story.append(Spacer(1, 4))
        story.append(Paragraph(_pdf_text(ex["description"]), body_style))

    # 2. Change Request
    story.append(Paragraph("2. Change Request Analysis", h2_style))
    if not cr:
        story.append(Paragraph("Data unavailable / not yet generated for this section.", body_style))
    else:
        story.append(Paragraph(_pdf_text(f"Scope: {cr.get('scope_status')} | Type: {cr.get('change_type')}"), body_style))
        story.append(Paragraph(_pdf_text(cr.get("summary") or ""), body_style))
        if cr.get("missing_information_flags"):
            story.append(Paragraph(_pdf_text("Missing Info: " + "; ".join(cr["missing_information_flags"])), body_style))
        if cr.get("citations"):
            story.append(Paragraph(_pdf_text("Citations: " + ", ".join(cr["citations"])), body_style))

    # 3. CAD/BOM & 3D Metrics
    story.append(Paragraph("3. CAD/BOM & 3D Interference Summary", h2_style))
    if not cad_out:
        story.append(Paragraph("Data unavailable / not yet generated for this section.", body_style))
    else:
        cad_rows = [
            ["Analysis ID", "Clash Vol (mm3)", "Min Dist (mm)", "Req Clear (mm)", "Severity"],
            [
                _fmt_value(cad.get("active_analysis_id") or cad_metrics.get("analysis_id")),
                _fmt_value(cad_metrics.get("clash_volume_mm3", 0.0)),
                _fmt_value(cad_metrics.get("min_distance_mm")),
                _fmt_value(cad_metrics.get("required_clearance_mm")),
                _fmt_value(cad_metrics.get("severity_status")),
            ],
        ]
        story.append(_make_pdf_table(cad_rows, [1.8 * inch, 1.3 * inch, 1.3 * inch, 1.4 * inch, 1.5 * inch], body_style, header_style))
        story.append(Spacer(1, 4))
        story.append(Paragraph(_pdf_text(cad_out.get("synthesis") or ""), body_style))
        if cad_out.get("data_gaps"):
            story.append(Paragraph(_pdf_text("Data Gaps: " + "; ".join(cad_out["data_gaps"])), body_style))
    for fd in cad.get("fix_decisions") or []:
        story.append(
            Paragraph(
                _pdf_text(
                    f"HITL Fix {fd.get('suggestion_id')}: {fd.get('decision')} by {fd.get('actor_username')} (v{fd.get('revision')})"
                ),
                body_style,
            )
        )

    # 4. Supplier Tier 1/2
    story.append(Paragraph("4. Supplier Impact (Tier 1 & Tier 2)", h2_style))
    if not sup:
        story.append(Paragraph("Data unavailable / not yet generated for this section.", body_style))
    else:
        story.append(Paragraph(_pdf_text(sup.get("summary") or ""), body_style))
        sup_rows = [["Tier", "Supplier", "Single Source", "Lead Time (d)", "PPAP Status"]]
        for tnum, key in [("1", "tier1_suppliers"), ("2", "tier2_suppliers")]:
            for s in sup.get(key) or []:
                sup_rows.append(
                    [
                        f"Tier {tnum}",
                        _fmt_value(s.get("name")),
                        "Yes" if s.get("is_single_source") else "No",
                        _fmt_value(s.get("lead_time_days", 0)),
                        f"{s.get('ppap_level') or 'N/A'} / {s.get('ppap_status') or 'UNKNOWN'}",
                    ]
                )
        if len(sup_rows) > 1:
            story.append(Spacer(1, 4))
            story.append(_make_pdf_table(sup_rows, [0.7 * inch, 2.3 * inch, 1.0 * inch, 1.1 * inch, 2.2 * inch], body_style, header_style))
        if sup.get("single_source_alerts"):
            story.append(Spacer(1, 3))
            story.append(
                Paragraph(
                    _pdf_text(
                        "Single-Source Alerts: "
                        + "; ".join(f"{a.get('supplier_name')} ({a.get('lead_time_days')}d)" for a in sup["single_source_alerts"])
                    ),
                    body_style,
                )
            )
        if sup.get("data_gaps"):
            story.append(Paragraph(_pdf_text("Data Gaps: " + "; ".join(sup["data_gaps"])), body_style))

    # 5. Manufacturing
    story.append(Paragraph("5. Manufacturing Impact", h2_style))
    if not mfg:
        story.append(Paragraph("Data unavailable / not yet generated for this section.", body_style))
    else:
        story.append(Paragraph(_pdf_text(mfg.get("summary") or ""), body_style))
        mfg_rows = [
            ["Category", "Details"],
            ["Production Lines", ", ".join(mfg.get("production_lines") or []) or "—"],
            ["Tooling Changes", "; ".join(mfg.get("tooling_changes") or []) or "—"],
            ["Fixture Changes", "; ".join(mfg.get("fixture_changes") or []) or "—"],
            ["Validation Requirements", "; ".join(mfg.get("validation_requirements") or []) or "—"],
            ["Cycle / Changeover", f"{_fmt_value(mfg.get('cycle_time_impact'))} (Changeover: {_fmt_value(mfg.get('estimated_line_changeover_hours'))} hrs)"],
        ]
        story.append(Spacer(1, 4))
        story.append(_make_pdf_table(mfg_rows, [1.8 * inch, 5.5 * inch], body_style, header_style))
        if mfg.get("data_gaps"):
            story.append(Paragraph(_pdf_text("Data Gaps: " + "; ".join(mfg["data_gaps"])), body_style))

    # 6. Cost & Risk
    story.append(Paragraph("6. Cost & Risk Recommendation", h2_style))
    if not cost:
        story.append(Paragraph("Data unavailable / not yet generated for this section.", body_style))
    else:
        story.append(
            Paragraph(
                _pdf_text(
                    f"Recommendation: {cost.get('recommendation')} | Risk: {cost.get('risk_score')}/100 ({cost.get('risk_level')}) | "
                    f"Total One-Time: {_fmt_cost(cost.get('total_one_time_cost_usd'))}"
                ),
                body_style,
            )
        )
        if cost.get("forced_hold_reasons"):
            story.append(Paragraph(_pdf_text("Forced HOLD: " + "; ".join(cost["forced_hold_reasons"])), body_style))
        cost_rows = [["Category", "Description", "Amount (USD)", "Basis"]]
        for cl in cost.get("one_time_cost_lines") or []:
            cost_rows.append(
                [
                    _fmt_value(cl.get("category")),
                    _fmt_value(cl.get("description")),
                    _fmt_cost(cl.get("amount_usd")),
                    _fmt_value(cl.get("basis")),
                ]
            )
        if len(cost_rows) > 1:
            story.append(Spacer(1, 4))
            story.append(_make_pdf_table(cost_rows, [1.2 * inch, 2.5 * inch, 1.3 * inch, 2.3 * inch], body_style, header_style))

    # 7. Updated CCB Comments (latest wording only per Q2)
    story.append(Paragraph("7. Updated CCB Review Comments", h2_style))
    if not ctx["ccb_comments"]:
        story.append(Paragraph("No CCB review comments recorded.", body_style))
    else:
        c_rows = [["Author", "Section", "Rev", "Status / Timestamp", "Comment"]]
        for c in ctx["ccb_comments"]:
            tag = f"Edited ({c.get('updated_at')})" if c.get("is_edited") else _fmt_value(c.get("created_at"))
            c_rows.append(
                [
                    _fmt_value(c.get("author_username")),
                    _fmt_value(c.get("section_key")),
                    f"v{c.get('revision')}",
                    tag,
                    _fmt_value(c.get("comment")),
                ]
            )
        story.append(_make_pdf_table(c_rows, [1.0 * inch, 1.1 * inch, 0.45 * inch, 1.65 * inch, 3.1 * inch], body_style, header_style))

    # 8. Decision & Revision Audit Trail
    story.append(Paragraph("8. Decision & Revision Audit Trail", h2_style))
    if not ctx["audit_timeline"]:
        story.append(Paragraph("No audit events recorded.", body_style))
    else:
        t_rows = [["Timestamp", "Rev", "Event", "Actor / Role", "Detail"]]
        for ev in ctx["audit_timeline"]:
            detail = _fmt_value(ev.get("detail"), "")
            if ev.get("override_acknowledged"):
                detail = f"[OVERRIDE] {detail}"
            if ev.get("target_role"):
                detail = f"[-> {ev.get('target_role')}] {detail}"
            t_rows.append(
                [
                    _fmt_value(ev.get("timestamp")),
                    f"v{ev.get('revision')}",
                    _fmt_value(ev.get("label")),
                    f"{ev.get('actor')} ({ev.get('role')})",
                    detail,
                ]
            )
        story.append(_make_pdf_table(t_rows, [1.5 * inch, 0.45 * inch, 1.45 * inch, 1.4 * inch, 2.5 * inch], body_style, header_style))

    doc.build(story)
    return buf.getvalue()


def generate_and_store_report(
    package: ConsolidatedEcrPackage,
    storage: StorageProvider,
    requested_by: str,
    report_format: str,
) -> ExportedReportArtifact:
    fmt = validate_report_format(report_format)
    ecr = package.ecr
    ecr_id = str(ecr.get("id") or "")
    ecr_number = str(ecr.get("ecr_number") or ecr_id)
    revision = int(ecr.get("revision") or 1)
    generated_dt = datetime.now(timezone.utc)
    generated_at = generated_dt.isoformat()

    if fmt == "md":
        payload = render_markdown_report(package, generated_at, requested_by).encode("utf-8")
    else:
        payload = render_pdf_report(package, generated_at, requested_by)

    object_key, download_filename = _build_report_keys(
        ecr_id=ecr_id,
        ecr_number=ecr_number,
        revision=revision,
        fmt=fmt,
        generated_dt=generated_dt,
    )
    content_type = _content_type_for(fmt)
    storage.put_bytes(object_key, payload, content_type=content_type)

    return ExportedReportArtifact(
        object_key=object_key,
        format=fmt,
        content_type=content_type,
        download_filename=download_filename,
        ecr_id=ecr_id,
        revision=revision,
        generated_at=generated_at,
        requested_by=requested_by,
        data=payload,
    )


def get_latest_report(
    storage: StorageProvider,
    ecr_id: str,
    ecr_number: str,
    report_format: str,
) -> ExportedReportArtifact:
    fmt = validate_report_format(report_format)
    safe_id = _safe_segment(ecr_id, fallback="ecr")
    safe_num = _safe_segment(ecr_number, fallback=safe_id)
    prefix = f"reports/{safe_id}/"
    matching = [
        key
        for key in storage.list_keys(prefix)
        if key.startswith(prefix) and key.endswith(f".{fmt}")
    ]
    if not matching:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No exported '{fmt}' report exists yet for ECR '{ecr_number}'.",
        )
    latest_key = sorted(matching)[-1]
    data = storage.get_bytes(latest_key)
    basename = latest_key.rsplit("/", 1)[-1]
    rev_match = re.match(r"v(\d+)-", basename)
    revision = int(rev_match.group(1)) if rev_match else 1
    download_filename = f"{safe_num}-{basename}"
    return ExportedReportArtifact(
        object_key=latest_key,
        format=fmt,
        content_type=_content_type_for(fmt),
        download_filename=download_filename,
        ecr_id=ecr_id,
        revision=revision,
        generated_at="",
        requested_by="",
        data=data,
    )
