from dataclasses import asdict, dataclass, field
from typing import Dict, List, Literal, Optional, Tuple

AnalysisStatus = Literal["PASS", "WARNING", "CRITICAL"]
EngineBackend = Literal["opencascade", "analytical_dev_fallback"]
Vec3 = Tuple[float, float, float]


@dataclass(frozen=True)
class ParameterSpec:
    name: str
    label: str
    unit: str
    default: float
    min_value: float
    max_value: float
    step: float = 1.0

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass(frozen=True)
class PartSpec:
    part_id: str
    part_name: str
    revision: str
    nominal_clearance_mm: float
    adjacent_part_ids: List[str]
    parameters: List[ParameterSpec]

    def default_parameters(self) -> Dict[str, float]:
        return {p.name: p.default for p in self.parameters}

    def to_dict(self) -> Dict:
        return {
            "part_id": self.part_id,
            "part_name": self.part_name,
            "revision": self.revision,
            "nominal_clearance_mm": self.nominal_clearance_mm,
            "adjacent_part_ids": list(self.adjacent_part_ids),
            "parameters": [p.to_dict() for p in self.parameters],
        }


@dataclass(frozen=True)
class ClashPairResult:
    neighbor_part_id: str
    neighbor_part_name: str
    status: AnalysisStatus
    clash_volume_mm3: float
    min_distance_mm: float
    required_clearance_mm: float
    witness_point_a: Vec3
    witness_point_b: Vec3
    clash_bbox: Optional[Tuple[Vec3, Vec3]] = None

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass(frozen=True)
class FixSuggestion:
    suggestion_id: str
    rank: int
    target_part_id: str
    parameter_changes: Dict[str, Dict[str, float | str]]
    projected_min_distance_mm: float
    projected_clash_volume_mm3: float
    deviation_score: float
    rationale: str
    verified_by_occt: bool

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass(frozen=True)
class ClashAnalysisResult:
    analysis_id: str
    modified_part_id: str
    modified_part_name: str
    parameters_applied: Dict[str, float]
    overall_status: AnalysisStatus
    clash_count: int
    warning_count: int
    max_clash_volume_mm3: float
    worst_min_distance_mm: float
    pairs: List[ClashPairResult]
    fix_suggestions: List[FixSuggestion] = field(default_factory=list)
    manual_redesign_required: bool = False
    engine_backend: EngineBackend = "analytical_dev_fallback"
    verified_by_occt: bool = False
    engine_version: str = "0.1.0"
    compute_time_ms: float = 0.0
    asset_urls: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return {
            "analysis_id": self.analysis_id,
            "modified_part_id": self.modified_part_id,
            "modified_part_name": self.modified_part_name,
            "parameters_applied": dict(self.parameters_applied),
            "overall_status": self.overall_status,
            "clash_count": self.clash_count,
            "warning_count": self.warning_count,
            "max_clash_volume_mm3": self.max_clash_volume_mm3,
            "worst_min_distance_mm": self.worst_min_distance_mm,
            "pairs": [p.to_dict() for p in self.pairs],
            "fix_suggestions": [s.to_dict() for s in self.fix_suggestions],
            "manual_redesign_required": self.manual_redesign_required,
            "engine_backend": self.engine_backend,
            "verified_by_occt": self.verified_by_occt,
            "engine_version": self.engine_version,
            "compute_time_ms": self.compute_time_ms,
            "asset_urls": dict(self.asset_urls),
        }
