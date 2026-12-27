from typing import Dict, List, Tuple

from cad_engine.models import AxisBox, BuiltPart
from cad_engine.schemas import ClashPairResult, Vec3


def signed_distance_point_to_box(pt: Vec3, box: AxisBox) -> float:
    """Exact signed Euclidean distance from 3D point to solid box (<0 inside)."""
    x, y, z = pt
    dx = max(box.xmin - x, 0.0, x - box.xmax)
    dy = max(box.ymin - y, 0.0, y - box.ymax)
    dz = max(box.zmin - z, 0.0, z - box.zmax)
    outside = (dx * dx + dy * dy + dz * dz) ** 0.5
    if outside > 0.0:
        return outside
    # Inside box: negative distance to nearest face
    inside_dist = min(
        x - box.xmin,
        box.xmax - x,
        y - box.ymin,
        box.ymax - y,
        z - box.zmin,
        box.zmax - z,
    )
    return -inside_dist


def distance_to_rgb(dist_mm: float, required_clearance_mm: float) -> Tuple[float, float, float]:
    """Heatmap ramp: Red (<=0mm clash) -> Amber (< required clearance) -> Teal/Blue (safe)."""
    if dist_mm <= 0.0:
        return (0.90, 0.14, 0.14)  # Critical red
    if dist_mm < required_clearance_mm:
        t = max(0.0, min(1.0, dist_mm / max(required_clearance_mm, 1e-6)))
        # Amber -> Yellow-Green
        return (round(0.95 - 0.55 * t, 3), round(0.45 + 0.45 * t, 3), round(0.10 + 0.20 * t, 3))
    safe_span = max(required_clearance_mm * 4.0, 20.0)
    t = max(0.0, min(1.0, (dist_mm - required_clearance_mm) / safe_span))
    # Green -> Steel Blue
    return (round(0.12 - 0.04 * t, 3), round(0.72 - 0.25 * t, 3), round(0.38 + 0.52 * t, 3))


def compute_vertex_heatmap(
    vertices: List[Vec3],
    neighbors: List[BuiltPart],
    required_clearance_mm: float,
) -> Tuple[List[float], List[Tuple[float, float, float]]]:
    if not neighbors:
        dist = required_clearance_mm * 5.0
        color = distance_to_rgb(dist, required_clearance_mm)
        return [round(dist, 3) for _ in vertices], [color for _ in vertices]

    distances: List[float] = []
    colors: List[Tuple[float, float, float]] = []
    for pt in vertices:
        d = min(signed_distance_point_to_box(pt, n.box) for n in neighbors)
        distances.append(round(d, 3))
        colors.append(distance_to_rgb(d, required_clearance_mm))
    return distances, colors


def build_heatmap_payload(
    analysis_id: str,
    modified_part_id: str,
    required_clearance_mm: float,
    vertex_distances: Dict[str, List[float]],
    pairs: List[ClashPairResult],
) -> Dict:
    all_vals = [d for arr in vertex_distances.values() for d in arr]
    return {
        "analysis_id": analysis_id,
        "modified_part_id": modified_part_id,
        "required_clearance_mm": required_clearance_mm,
        "min_distance_mm": min(all_vals, default=0.0),
        "max_distance_mm": max(all_vals, default=0.0),
        "legend": {
            "critical_lte_mm": 0.0,
            "warning_lt_mm": required_clearance_mm,
            "safe_gte_mm": required_clearance_mm,
        },
        "parts": vertex_distances,
        "witness_segments": [
            {
                "neighbor_part_id": p.neighbor_part_id,
                "status": p.status,
                "point_a": list(p.witness_point_a),
                "point_b": list(p.witness_point_b),
                "min_distance_mm": p.min_distance_mm,
                "clash_volume_mm3": p.clash_volume_mm3,
            }
            for p in pairs
        ],
    }
