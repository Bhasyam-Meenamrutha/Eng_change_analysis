import importlib.util
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from cad_engine.schemas import ParameterSpec, PartSpec


def has_opencascade() -> bool:
    return (
        importlib.util.find_spec("OCP") is not None
        and importlib.util.find_spec("cadquery") is not None
    )


@dataclass(frozen=True)
class AxisBox:
    """Exact axis-aligned solid bounds (mm) used both by CadQuery builders and analytical fallback."""

    xmin: float
    xmax: float
    ymin: float
    ymax: float
    zmin: float
    zmax: float

    @property
    def size(self) -> Tuple[float, float, float]:
        return (self.xmax - self.xmin, self.ymax - self.ymin, self.zmax - self.zmin)

    @property
    def center(self) -> Tuple[float, float, float]:
        return (
            (self.xmin + self.xmax) / 2.0,
            (self.ymin + self.ymax) / 2.0,
            (self.zmin + self.zmax) / 2.0,
        )

    @property
    def volume_mm3(self) -> float:
        sx, sy, sz = self.size
        return max(0.0, sx) * max(0.0, sy) * max(0.0, sz)

    def is_valid(self) -> bool:
        sx, sy, sz = self.size
        return sx > 0 and sy > 0 and sz > 0


@dataclass(frozen=True)
class BuiltPart:
    part_id: str
    part_name: str
    box: AxisBox
    occt_shape: Optional[Any] = None


PART_SPECS: List[PartSpec] = [
    PartSpec(
        part_id="PART-AID-001",
        part_name="Air Intake Duct",
        revision="Rev B",
        nominal_clearance_mm=4.0,
        adjacent_part_ids=["PART-FGR-005", "PART-SSH-004"],
        parameters=[
            ParameterSpec("forward_offset_mm", "Forward Offset", "mm", 0.0, -30.0, 50.0, 1.0),
            ParameterSpec("duct_radius_delta_mm", "Duct Radius Delta", "mm", 0.0, -20.0, 65.0, 1.0),
            ParameterSpec("width_delta_mm", "Width Delta", "mm", 0.0, -40.0, 60.0, 1.0),
        ],
    ),
    PartSpec(
        part_id="PART-RSP-002",
        part_name="Rear Spoiler",
        revision="Rev A",
        nominal_clearance_mm=5.0,
        adjacent_part_ids=[],
        parameters=[
            ParameterSpec("stanchion_height_mm", "Stanchion Height Delta", "mm", 0.0, -40.0, 80.0, 1.0),
            ParameterSpec("wing_chord_delta_mm", "Wing Chord Delta", "mm", 0.0, -30.0, 60.0, 1.0),
            ParameterSpec("wing_span_delta_mm", "Wing Span Delta", "mm", 0.0, -80.0, 80.0, 2.0),
        ],
    ),
    PartSpec(
        part_id="PART-FSP-003",
        part_name="Front Splitter",
        revision="Rev C",
        nominal_clearance_mm=4.5,
        adjacent_part_ids=["PART-SSH-004", "PART-FGR-005"],
        parameters=[
            ParameterSpec("front_extension_mm", "Front Extension", "mm", 45.0, 20.0, 120.0, 1.0),
            ParameterSpec("rear_extension_mm", "Rear Extension", "mm", 0.0, -20.0, 50.0, 1.0),
            ParameterSpec("height_offset_mm", "Vertical Offset", "mm", 0.0, -20.0, 70.0, 1.0),
        ],
    ),
    PartSpec(
        part_id="PART-SSH-004",
        part_name="Splash Shield",
        revision="Rev B",
        nominal_clearance_mm=6.0,
        adjacent_part_ids=["PART-FSP-003", "PART-AID-001", "PART-SSK-006"],
        parameters=[
            ParameterSpec("forward_extension_mm", "Forward Extension", "mm", 0.0, -25.0, 40.0, 1.0),
            ParameterSpec("thickness_delta_mm", "Thickness Delta", "mm", 0.0, -10.0, 65.0, 1.0),
        ],
    ),
    PartSpec(
        part_id="PART-FGR-005",
        part_name="Front Grille",
        revision="Rev B",
        nominal_clearance_mm=3.5,
        adjacent_part_ids=["PART-AID-001", "PART-FSP-003"],
        parameters=[
            ParameterSpec("depth_rear_mm", "Rearward Depth Delta", "mm", 0.0, -20.0, 45.0, 1.0),
            ParameterSpec("lower_drop_mm", "Lower Lip Drop", "mm", 0.0, -20.0, 65.0, 1.0),
        ],
    ),
    PartSpec(
        part_id="PART-SSK-006",
        part_name="Side Skirt",
        revision="Rev A",
        nominal_clearance_mm=5.0,
        adjacent_part_ids=["PART-SSH-004"],
        parameters=[
            ParameterSpec("forward_extension_mm", "Forward Extension", "mm", 0.0, -30.0, 55.0, 1.0),
            ParameterSpec("rocker_drop_mm", "Rocker Drop Delta", "mm", 0.0, -20.0, 40.0, 1.0),
        ],
    ),
]

PART_SPEC_MAP: Dict[str, PartSpec] = {spec.part_id: spec for spec in PART_SPECS}

# 3 scripted clash/warning scenarios for deterministic verification & demos
SCRIPTED_CLASH_SCENARIOS: Dict[str, Dict] = {
    "splitter_into_splash_shield": {
        "part_id": "PART-FSP-003",
        "parameters": {"front_extension_mm": 60.0, "rear_extension_mm": 25.0, "height_offset_mm": 0.0},
    },
    "intake_duct_into_grille": {
        "part_id": "PART-AID-001",
        "parameters": {"forward_offset_mm": 25.0, "duct_radius_delta_mm": 0.0, "width_delta_mm": 0.0},
    },
    "side_skirt_into_splash_shield": {
        "part_id": "PART-SSK-006",
        "parameters": {"forward_extension_mm": 35.0, "rocker_drop_mm": 0.0},
    },
}


def compute_part_box(part_id: str, params: Dict[str, float]) -> AxisBox:
    if part_id == "PART-AID-001":
        fwd = float(params.get("forward_offset_mm", 0.0))
        rdelta = float(params.get("duct_radius_delta_mm", 0.0))
        wdelta = float(params.get("width_delta_mm", 0.0))
        return AxisBox(
            xmin=1500.0 + fwd,
            xmax=1965.0 + fwd,
            ymin=-240.0 - wdelta,
            ymax=240.0 + wdelta,
            zmin=210.0 - rdelta,
            zmax=390.0 + rdelta,
        )
    if part_id == "PART-RSP-002":
        sh = float(params.get("stanchion_height_mm", 0.0))
        cd = float(params.get("wing_chord_delta_mm", 0.0))
        sd = float(params.get("wing_span_delta_mm", 0.0))
        return AxisBox(
            xmin=-2050.0 - cd,
            xmax=-1760.0,
            ymin=-730.0 - sd,
            ymax=730.0 + sd,
            zmin=890.0 + sh,
            zmax=980.0 + sh,
        )
    if part_id == "PART-FSP-003":
        fext = float(params.get("front_extension_mm", 45.0))
        rext = float(params.get("rear_extension_mm", 0.0))
        hoff = float(params.get("height_offset_mm", 0.0))
        return AxisBox(
            xmin=1860.0 - rext,
            xmax=2095.0 + fext,
            ymin=-760.0,
            ymax=760.0,
            zmin=120.0 + hoff,
            zmax=155.0 + hoff,
        )
    if part_id == "PART-SSH-004":
        fext = float(params.get("forward_extension_mm", 0.0))
        tdelta = float(params.get("thickness_delta_mm", 0.0))
        return AxisBox(
            xmin=1320.0,
            xmax=1850.0 + fext,
            ymin=-710.0,
            ymax=710.0,
            zmin=115.0,
            zmax=165.0 + tdelta,
        )
    if part_id == "PART-FGR-005":
        depth = float(params.get("depth_rear_mm", 0.0))
        drop = float(params.get("lower_drop_mm", 0.0))
        return AxisBox(
            xmin=1980.0 - depth,
            xmax=2110.0,
            ymin=-560.0,
            ymax=560.0,
            zmin=195.0 - drop,
            zmax=465.0,
        )
    if part_id == "PART-SSK-006":
        fext = float(params.get("forward_extension_mm", 0.0))
        drop = float(params.get("rocker_drop_mm", 0.0))
        return AxisBox(
            xmin=-720.0,
            xmax=1300.0 + fext,
            ymin=-820.0,
            ymax=-680.0,
            zmin=135.0 - drop,
            zmax=245.0,
        )
    raise ValueError(f"Unsupported part_id: {part_id}")


def build_part(
    part_id: str,
    params: Optional[Dict[str, float]] = None,
    use_occt: bool = False,
) -> BuiltPart:
    spec = PART_SPEC_MAP.get(part_id)
    if not spec:
        raise ValueError(f"Unsupported part_id: {part_id}")
    merged = spec.default_parameters()
    if params:
        merged.update(params)
    box = compute_part_box(part_id, merged)
    if not box.is_valid():
        raise ValueError(f"Invalid degenerate solid bounds for {part_id}: {box}")

    occt_shape = None
    if use_occt:
        import cadquery as cq

        sx, sy, sz = box.size
        cx, cy, cz = box.center
        # Real closed B-Rep solid generated via CadQuery / OpenCASCADE
        occt_shape = (
            cq.Workplane("XY")
            .box(sx, sy, sz, centered=True)
            .translate((cx, cy, cz))
            .val()
            .wrapped
        )

    return BuiltPart(
        part_id=spec.part_id,
        part_name=spec.part_name,
        box=box,
        occt_shape=occt_shape,
    )


def build_assembly(
    modified_part_id: Optional[str] = None,
    modified_params: Optional[Dict[str, float]] = None,
    use_occt: bool = False,
) -> Dict[str, BuiltPart]:
    assembly: Dict[str, BuiltPart] = {}
    for spec in PART_SPECS:
        p = modified_params if spec.part_id == modified_part_id else None
        assembly[spec.part_id] = build_part(spec.part_id, p, use_occt=use_occt)
    return assembly
