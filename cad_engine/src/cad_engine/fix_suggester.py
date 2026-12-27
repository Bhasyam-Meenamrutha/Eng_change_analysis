from typing import Dict, List, Tuple

from cad_engine.clash import check_pair, summarize_pairs
from cad_engine.models import PART_SPEC_MAP, build_assembly, build_part
from cad_engine.schemas import FixSuggestion


def suggest_fixes(
    part_id: str,
    current_params: Dict[str, float],
    use_occt: bool,
    max_suggestions: int = 3,
) -> Tuple[List[FixSuggestion], bool]:
    """Deterministic bounded parameter sweep re-verifying every candidate against clash engine."""
    spec = PART_SPEC_MAP[part_id]
    neighbors = [
        build_assembly(use_occt=use_occt)[nid] for nid in spec.adjacent_part_ids
    ]
    if not neighbors:
        return [], False

    candidates: List[Tuple[float, str, Dict[str, Dict[str, float | str]], float, float]] = []

    for pspec in spec.parameters:
        orig_val = float(current_params.get(pspec.name, pspec.default))
        span = max(pspec.max_value - pspec.min_value, 1e-6)
        # Sweep toward safer values within parameter bounds (coarse-to-fine 1mm-like steps)
        step = max(pspec.step, 1.0)
        best_for_param = None
        for direction in (-1.0, 1.0):
            val = orig_val + direction * step
            while pspec.min_value <= val <= pspec.max_value:
                trial_params = dict(current_params)
                trial_params[pspec.name] = round(val, 2)
                try:
                    built = build_part(part_id, trial_params, use_occt=use_occt)
                except ValueError:
                    val += direction * step
                    continue
                pairs = [
                    check_pair(built, nb, spec.nominal_clearance_mm, use_occt=use_occt)
                    for nb in neighbors
                ]
                overall, _cc, _wc, max_vol, worst_dist = summarize_pairs(pairs)
                if overall == "PASS":
                    dev = abs(val - orig_val) / span
                    best_for_param = (
                        round(dev, 4),
                        pspec.name,
                        {
                            pspec.name: {
                                "before": round(orig_val, 2),
                                "after": round(val, 2),
                                "delta": round(val - orig_val, 2),
                                "unit": pspec.unit,
                            }
                        },
                        round(worst_dist, 4),
                        round(max_vol, 4),
                    )
                    break
                val += direction * step
            if best_for_param is not None:
                candidates.append(best_for_param)

    if not candidates:
        return [], True

    candidates.sort(key=lambda item: item[0])
    suggestions: List[FixSuggestion] = []
    for rank, (dev, pname, changes, proj_dist, proj_vol) in enumerate(
        candidates[:max_suggestions], start=1
    ):
        ch = changes[pname]
        suggestions.append(
            FixSuggestion(
                suggestion_id=f"FIX-{part_id}-{rank}",
                rank=rank,
                target_part_id=part_id,
                parameter_changes=changes,
                projected_min_distance_mm=proj_dist,
                projected_clash_volume_mm3=proj_vol,
                deviation_score=dev,
                rationale=(
                    f"Adjust {pname} from {ch['before']} {ch['unit']} to {ch['after']} {ch['unit']} "
                    f"to achieve {proj_dist} mm clearance with 0.0 mm³ clash."
                ),
                verified_by_occt=bool(use_occt),
            )
        )
    return suggestions, False
