# Data Model: BL-005 (`cad_engine/src/cad_engine/schemas.py`)

## 1. `PartSpec` & `ParameterSpec`

| Field | Type | Notes |
| --- | --- | --- |
| `part_id` | `str` | One of `PART-AID-001`..`PART-SSK-006` |
| `part_name` | `str` | Canonical 6 part names |
| `revision` | `str` | Baseline revision (`Rev A`/`Rev B`/`Rev C`) |
| `nominal_clearance_mm` | `float` | Minimum required clearance (`3.5`–`6.0` mm) |
| `adjacent_part_ids` | `list[str]` | Neighbor parts checked for clash/distance |
| `parameters` | `list[ParameterSpec]` | `{ name, label, unit, default, min_value, max_value, step }` |

## 2. `ClashPairResult`

| Field | Type | Notes |
| --- | --- | --- |
| `neighbor_part_id` | `str` | Adjacent part ID |
| `neighbor_part_name` | `str` | Adjacent part display name |
| `status` | `enum` | `PASS` \| `WARNING` \| `CRITICAL` |
| `clash_volume_mm3` | `float` | `0.0` if disjoint |
| `min_distance_mm` | `float` | `0.0` if overlapping |
| `required_clearance_mm` | `float` | Threshold from modified part spec |
| `witness_point_a`, `witness_point_b` | `[float, float, float]` | Closest points in mm |
| `clash_bbox` | `tuple[Vec3, Vec3] \| None` | Populated when `clash_volume_mm3 > 0` |

## 3. `FixSuggestion`

| Field | Type | Notes |
| --- | --- | --- |
| `suggestion_id` | `str` | `FIX-<part_id>-<rank>` |
| `rank` | `int` | `1` = lowest design deviation |
| `target_part_id` | `str` | Modified part ID |
| `parameter_changes` | `dict` | `{ param_name: { before, after, delta, unit } }` |
| `projected_min_distance_mm` | `float` | Re-verified clearance |
| `projected_clash_volume_mm3` | `float` | Always `0.0` |
| `deviation_score` | `float` | Normalized change `[0..1]` |
| `rationale` | `str` | Human-readable explanation |
| `verified_by_occt` | `bool` | `True` only when OpenCASCADE (`OCP`) ran |

## 4. `ClashAnalysisResult`

Includes `analysis_id`, `modified_part_id`, `modified_part_name`, `parameters_applied`, `overall_status`, `clash_count`, `warning_count`, `max_clash_volume_mm3`, `worst_min_distance_mm`, `pairs[]`, `fix_suggestions[]`, `manual_redesign_required`, `engine_backend` (`opencascade` \| `analytical_dev_fallback`), `verified_by_occt`, `engine_version`, `compute_time_ms`, and `asset_urls` (`glb`, `heatmap`, `result`).

## 5. `heatmap.json`

`{ analysis_id, modified_part_id, required_clearance_mm, min_distance_mm, max_distance_mm, legend, parts: { <part_id>: [float...] }, witness_segments: [{ neighbor_part_id, status, point_a, point_b, min_distance_mm, clash_volume_mm3 }] }`
