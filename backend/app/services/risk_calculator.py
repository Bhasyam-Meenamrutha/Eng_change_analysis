from typing import Dict, List, Optional, Tuple


FORCED_HOLD_RISK_THRESHOLD = 70


def sum_one_time_costs(cost_lines: List[Dict[str, object]]) -> float:
    """Return exact rounded sum of one-time cost lines in USD."""
    total = 0.0
    for line in cost_lines:
        raw_amount = line.get("amount_usd", 0.0)
        total += float(raw_amount)  # type: ignore[arg-type]
    return round(total, 2)


def compute_cost_and_risk(
    *,
    scope_status: str,
    clash_volume_mm3: float,
    min_distance_mm: Optional[float],
    required_clearance_mm: Optional[float],
    severity_status: str,
    single_source_count: int,
    max_lead_time_days: int,
    ppap_pending_count: int,
    tooling_change_count: int,
    fixture_change_count: int,
    validation_req_count: int,
    one_time_cost_lines: List[Dict[str, object]],
    unit_piece_price_delta_usd: float,
) -> Dict[str, object]:
    """Deterministic Python calculator for Role 2 total cost, risk score (0-100), and forced HOLD."""
    total_one_time_cost_usd = sum_one_time_costs(one_time_cost_lines)
    rounded_piece_delta = round(float(unit_piece_price_delta_usd), 2)

    # 1. Technical / CAD clash component (0-35 pts)
    if scope_status == "OUT_OF_SCOPE":
        technical_points = 15
    elif clash_volume_mm3 > 0:
        scaled = min(13, int(round((clash_volume_mm3 / 2500.0) * 13)))
        technical_points = min(35, 22 + scaled)
    elif (
        min_distance_mm is not None
        and required_clearance_mm is not None
        and min_distance_mm < required_clearance_mm
    ):
        denom = max(required_clearance_mm, 1.0)
        ratio = min(1.0, (required_clearance_mm - min_distance_mm) / denom)
        technical_points = 10 + int(round(ratio * 10))
    else:
        technical_points = 0

    # 2. Supply chain component (0-25 pts)
    single_source_pts = min(12, max(0, single_source_count) * 6)
    lead_time_pts = 0
    if max_lead_time_days >= 60:
        lead_time_pts = 8
    elif max_lead_time_days >= 42:
        lead_time_pts = 5
    elif max_lead_time_days >= 28:
        lead_time_pts = 3
    ppap_pts = min(5, max(0, ppap_pending_count) * 5)
    supply_chain_points = min(25, single_source_pts + lead_time_pts + ppap_pts)

    # 3. Manufacturing component (0-20 pts)
    mfg_raw = (
        max(0, tooling_change_count) * 5
        + max(0, fixture_change_count) * 3
        + max(0, validation_req_count) * 2
    )
    manufacturing_points = min(20, mfg_raw)

    # 4. Financial component (0-20 pts)
    if total_one_time_cost_usd >= 150000:
        cost_pts = 15
    elif total_one_time_cost_usd >= 75000:
        cost_pts = 11
    elif total_one_time_cost_usd >= 30000:
        cost_pts = 7
    elif total_one_time_cost_usd > 0:
        cost_pts = 3
    else:
        cost_pts = 0

    piece_pts = 0
    if rounded_piece_delta >= 15.0:
        piece_pts = 5
    elif rounded_piece_delta >= 5.0:
        piece_pts = 3
    elif rounded_piece_delta > 0:
        piece_pts = 1
    financial_points = min(20, cost_pts + piece_pts)

    risk_score = min(
        100,
        technical_points + supply_chain_points + manufacturing_points + financial_points,
    )

    if risk_score >= 70:
        risk_level = "CRITICAL"
    elif risk_score >= 50:
        risk_level = "HIGH"
    elif risk_score >= 25:
        risk_level = "MEDIUM"
    else:
        risk_level = "LOW"

    forced_hold_reasons: List[str] = []
    if clash_volume_mm3 > 0:
        label = f"{severity_status} " if severity_status else ""
        forced_hold_reasons.append(
            f"Unresolved {label}CAD clash detected (clash_volume_mm3={clash_volume_mm3} > 0)."
        )
    if risk_score >= FORCED_HOLD_RISK_THRESHOLD:
        forced_hold_reasons.append(
            f"Weighted risk_score ({risk_score}) meets or exceeds forced-HOLD threshold ({FORCED_HOLD_RISK_THRESHOLD})."
        )

    forced_hold = len(forced_hold_reasons) > 0
    recommendation = "HOLD" if forced_hold else "PROCEED"

    rationale = (
        f"Technical={technical_points}/35, Supply Chain={supply_chain_points}/25, "
        f"Manufacturing={manufacturing_points}/20, Financial={financial_points}/20 -> "
        f"Total={risk_score}/100 ({risk_level}). "
        f"One-time cost=${total_one_time_cost_usd:,.2f}, Piece delta=${rounded_piece_delta:,.2f}/unit. "
        f"Recommendation={recommendation}"
        + (f" (forced: {'; '.join(forced_hold_reasons)})" if forced_hold else ".")
    )

    return {
        "total_one_time_cost_usd": total_one_time_cost_usd,
        "unit_piece_price_delta_usd": rounded_piece_delta,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "recommendation": recommendation,
        "forced_hold": forced_hold,
        "forced_hold_reasons": forced_hold_reasons,
        "risk_breakdown": {
            "technical_points": technical_points,
            "supply_chain_points": supply_chain_points,
            "manufacturing_points": manufacturing_points,
            "financial_points": financial_points,
            "total_score": risk_score,
            "risk_level": risk_level,
            "rationale": rationale,
        },
    }
