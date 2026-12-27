import time
import uuid
from typing import Dict, List, Optional, Protocol, Tuple

from cad_engine.clash import check_pair, summarize_pairs
from cad_engine.exporter import export_assembly_glb
from cad_engine.fix_suggester import suggest_fixes
from cad_engine.heatmap import build_heatmap_payload
from cad_engine.models import (
    PART_SPEC_MAP,
    PART_SPECS,
    build_assembly,
    has_opencascade,
)
from cad_engine.schemas import ClashAnalysisResult, EngineBackend, PartSpec


class CadAnalysisPort(Protocol):
    """Port consumed by FastAPI CAD API and BL-007 (CAD/BOM Agent)."""

    def list_parts(self) -> List[PartSpec]: ...
    def analyze(
        self,
        part_id: str,
        parameters: Optional[Dict[str, float]] = None,
        include_fix_suggestions: bool = True,
        analysis_id: Optional[str] = None,
    ) -> Tuple[ClashAnalysisResult, bytes, Dict]: ...


class CadEngine:
    """Deterministic B-Rep clash, heatmap & fix suggestion engine."""

    def __init__(self, prefer_occt: bool = True) -> None:
        self._use_occt = bool(prefer_occt and has_opencascade())

    @property
    def backend_name(self) -> EngineBackend:
        return "opencascade" if self._use_occt else "analytical_dev_fallback"

    def list_parts(self) -> List[PartSpec]:
        return list(PART_SPECS)

    def validate_parameters(
        self, part_id: str, parameters: Optional[Dict[str, float]]
    ) -> Dict[str, float]:
        spec = PART_SPEC_MAP.get(part_id)
        if not spec:
            raise KeyError(f"Unknown part_id '{part_id}'.")
        merged = spec.default_parameters()
        if not parameters:
            return merged
        spec_by_name = {p.name: p for p in spec.parameters}
        for name, raw_val in parameters.items():
            if name not in spec_by_name:
                raise ValueError(f"Unknown parameter '{name}' for part '{part_id}'.")
            pspec = spec_by_name[name]
            val = float(raw_val)
            if not (pspec.min_value <= val <= pspec.max_value):
                raise ValueError(
                    f"Parameter '{name}'={val} out of bounds [{pspec.min_value}, {pspec.max_value}] {pspec.unit}."
                )
            merged[name] = round(val, 4)
        return merged

    def analyze(
        self,
        part_id: str,
        parameters: Optional[Dict[str, float]] = None,
        include_fix_suggestions: bool = True,
        analysis_id: Optional[str] = None,
    ) -> Tuple[ClashAnalysisResult, bytes, Dict]:
        t0 = time.perf_counter()
        validated_params = self.validate_parameters(part_id, parameters)
        spec = PART_SPEC_MAP[part_id]
        run_id = analysis_id or f"ANL-{uuid.uuid4().hex[:10].upper()}"

        assembly = build_assembly(
            modified_part_id=part_id,
            modified_params=validated_params,
            use_occt=self._use_occt,
        )
        modified = assembly[part_id]
        pairs = [
            check_pair(
                modified,
                assembly[nid],
                spec.nominal_clearance_mm,
                use_occt=self._use_occt,
            )
            for nid in spec.adjacent_part_ids
        ]
        overall, clash_count, warning_count, max_vol, worst_dist = summarize_pairs(pairs)

        fix_suggestions = []
        manual_redesign = False
        if include_fix_suggestions and overall != "PASS":
            fix_suggestions, manual_redesign = suggest_fixes(
                part_id=part_id,
                current_params=validated_params,
                use_occt=self._use_occt,
            )

        glb_bytes, vertex_distances = export_assembly_glb(
            assembly=assembly,
            modified_part_id=part_id,
            required_clearance_mm=spec.nominal_clearance_mm,
            heatmap_enabled=True,
        )
        heatmap_payload = build_heatmap_payload(
            analysis_id=run_id,
            modified_part_id=part_id,
            required_clearance_mm=spec.nominal_clearance_mm,
            vertex_distances=vertex_distances,
            pairs=pairs,
        )

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        result = ClashAnalysisResult(
            analysis_id=run_id,
            modified_part_id=part_id,
            modified_part_name=spec.part_name,
            parameters_applied=validated_params,
            overall_status=overall,
            clash_count=clash_count,
            warning_count=warning_count,
            max_clash_volume_mm3=max_vol,
            worst_min_distance_mm=worst_dist,
            pairs=pairs,
            fix_suggestions=fix_suggestions,
            manual_redesign_required=manual_redesign,
            engine_backend=self.backend_name,
            verified_by_occt=self._use_occt,
            compute_time_ms=elapsed_ms,
            asset_urls={
                "glb": f"/api/cad/analyses/{run_id}/assets/assembly.glb",
                "heatmap": f"/api/cad/analyses/{run_id}/assets/heatmap.json",
                "result": f"/api/cad/analyses/{run_id}/assets/analysis_result.json",
            },
        )
        return result, glb_bytes, heatmap_payload

    def run_baseline_summary(self) -> Dict:
        assembly = build_assembly(use_occt=self._use_occt)
        parts = {}
        for pid, built in assembly.items():
            b = built.box
            parts[pid] = {
                "volume_mm3": round(b.volume_mm3, 3),
                "bbox": [
                    round(b.xmin, 3),
                    round(b.ymin, 3),
                    round(b.zmin, 3),
                    round(b.xmax, 3),
                    round(b.ymax, 3),
                    round(b.zmax, 3),
                ],
            }
        splitter_res, _glb, _hm = self.analyze(
            "PART-FSP-003", include_fix_suggestions=False, analysis_id="PROBE-BASELINE"
        )
        return {
            "parts": parts,
            "baseline_status": splitter_res.overall_status,
            "baseline_min_distance_mm": splitter_res.worst_min_distance_mm,
        }
