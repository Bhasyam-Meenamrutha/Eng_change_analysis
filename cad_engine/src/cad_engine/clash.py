from typing import List, Optional, Tuple

from cad_engine.models import AxisBox, BuiltPart
from cad_engine.schemas import AnalysisStatus, ClashPairResult, Vec3


def _interval_gap_and_points(a0: float, a1: float, b0: float, b1: float) -> Tuple[float, float, float]:
    """Return (gap, point_on_a, point_on_b) along one axis. Negative gap means overlap."""
    if a1 < b0:
        return (b0 - a1, a1, b0)
    if b1 < a0:
        return (a0 - b1, a0, b1)
    overlap_mid = (max(a0, b0) + min(a1, b1)) / 2.0
    return (0.0, overlap_mid, overlap_mid)


def _analytical_pair_metrics(
    a: AxisBox,
    b: AxisBox,
) -> Tuple[float, float, Vec3, Vec3, Optional[Tuple[Vec3, Vec3]]]:
    """Exact Boolean intersection volume & closest points for axis-aligned solids."""
    ox = min(a.xmax, b.xmax) - max(a.xmin, b.xmin)
    oy = min(a.ymax, b.ymax) - max(a.ymin, b.ymin)
    oz = min(a.zmax, b.zmax) - max(a.zmin, b.zmin)

    if ox > 0 and oy > 0 and oz > 0:
        clash_vol = ox * oy * oz
        cmin = (max(a.xmin, b.xmin), max(a.ymin, b.ymin), max(a.zmin, b.zmin))
        cmax = (min(a.xmax, b.xmax), min(a.ymax, b.ymax), min(a.zmax, b.zmax))
        mid = (
            (cmin[0] + cmax[0]) / 2.0,
            (cmin[1] + cmax[1]) / 2.0,
            (cmin[2] + cmax[2]) / 2.0,
        )
        return (round(clash_vol, 4), 0.0, mid, mid, (cmin, cmax))

    gx, pax, pbx = _interval_gap_and_points(a.xmin, a.xmax, b.xmin, b.xmax)
    gy, pay, pby = _interval_gap_and_points(a.ymin, a.ymax, b.ymin, b.ymax)
    gz, paz, pbz = _interval_gap_and_points(a.zmin, a.zmax, b.zmin, b.zmax)
    min_dist = (gx * gx + gy * gy + gz * gz) ** 0.5
    return (
        0.0,
        round(min_dist, 4),
        (round(pax, 3), round(pay, 3), round(paz, 3)),
        (round(pbx, 3), round(pby, 3), round(pbz, 3)),
        None,
    )


def _occt_pair_metrics(
    part_a: BuiltPart,
    part_b: BuiltPart,
) -> Tuple[float, float, Vec3, Vec3, Optional[Tuple[Vec3, Vec3]]]:
    """True OpenCASCADE B-Rep clash (BRepAlgoAPI_Common) & exact minimum distance."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp

    shape_a = part_a.occt_shape
    shape_b = part_b.occt_shape

    # Boolean common volume
    common = BRepAlgoAPI_Common(shape_a, shape_b)
    common.Build()
    clash_vol = 0.0
    clash_bbox: Optional[Tuple[Vec3, Vec3]] = None
    if common.IsDone():
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(common.Shape(), props)
        clash_vol = max(0.0, float(props.Mass()))
        if clash_vol > 1e-6:
            bbox = Bnd_Box()
            BRepBndLib.Add_s(common.Shape(), bbox)
            xmin, ymin, zmin, xmax, ymax, zmax = bbox.Get()
            clash_bbox = (
                (round(xmin, 3), round(ymin, 3), round(zmin, 3)),
                (round(xmax, 3), round(ymax, 3), round(zmax, 3)),
            )

    # Exact minimum distance and witness points
    dist_tool = BRepExtrema_DistShapeShape(shape_a, shape_b)
    dist_tool.Perform()
    if clash_vol > 1e-6:
        min_dist = 0.0
        if clash_bbox:
            mid = tuple((clash_bbox[0][i] + clash_bbox[1][i]) / 2.0 for i in range(3))
        else:
            mid = part_a.box.center
        p1, p2 = mid, mid
    elif dist_tool.IsDone() and dist_tool.NbSolution() > 0:
        min_dist = float(dist_tool.Value())
        pt1 = dist_tool.PointOnShape1(1)
        pt2 = dist_tool.PointOnShape2(1)
        p1 = (round(pt1.X(), 3), round(pt1.Y(), 3), round(pt1.Z(), 3))
        p2 = (round(pt2.X(), 3), round(pt2.Y(), 3), round(pt2.Z(), 3))
    else:
        return _analytical_pair_metrics(part_a.box, part_b.box)

    return (round(clash_vol, 4), round(min_dist, 4), p1, p2, clash_bbox)


def classify_pair(clash_vol: float, min_dist: float, required_clearance: float) -> AnalysisStatus:
    if clash_vol > 1e-6:
        return "CRITICAL"
    if min_dist < required_clearance:
        return "WARNING"
    return "PASS"


def check_pair(
    part_a: BuiltPart,
    part_b: BuiltPart,
    required_clearance_mm: float,
    use_occt: bool,
) -> ClashPairResult:
    if use_occt and part_a.occt_shape is not None and part_b.occt_shape is not None:
        vol, dist, p1, p2, bbox = _occt_pair_metrics(part_a, part_b)
    else:
        vol, dist, p1, p2, bbox = _analytical_pair_metrics(part_a.box, part_b.box)

    return ClashPairResult(
        neighbor_part_id=part_b.part_id,
        neighbor_part_name=part_b.part_name,
        status=classify_pair(vol, dist, required_clearance_mm),
        clash_volume_mm3=vol,
        min_distance_mm=dist,
        required_clearance_mm=required_clearance_mm,
        witness_point_a=p1,
        witness_point_b=p2,
        clash_bbox=bbox,
    )


def summarize_pairs(pairs: List[ClashPairResult]) -> Tuple[AnalysisStatus, int, int, float, float]:
    clash_count = sum(1 for p in pairs if p.status == "CRITICAL")
    warning_count = sum(1 for p in pairs if p.status == "WARNING")
    max_vol = max((p.clash_volume_mm3 for p in pairs), default=0.0)
    worst_dist = min((p.min_distance_mm for p in pairs), default=999.0)
    if clash_count > 0:
        overall: AnalysisStatus = "CRITICAL"
    elif warning_count > 0:
        overall = "WARNING"
    else:
        overall = "PASS"
    return overall, clash_count, warning_count, round(max_vol, 4), round(worst_dist, 4)
