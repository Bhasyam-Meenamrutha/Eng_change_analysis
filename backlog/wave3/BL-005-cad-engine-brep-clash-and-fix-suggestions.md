# BL-005: CadQuery / OpenCASCADE 3D CAD Engine, B-Rep Clash & Fix Suggestions

| Field | Value |
|---|---|
| **Number** | BL-005 |
| **Title** | CadQuery / OpenCASCADE 3D CAD Engine, B-Rep Clash & Fix Suggestions |
| **Type** | feature |
| **Domain** | 3D CAD Engine |
| **Wave** | 3 |
| **Depends On** | BL-002 |

## Description

Builds the isolated, reproducible **CadQuery / OpenCASCADE** geometry engine (`cad_engine/`) matching `.gitlab-ci.yml`'s manual `verify-cad-engine` job (`cad_engine/Dockerfile`, `cad_engine/cloudbuild.yaml`, `_RUN_REPRO_CHECK`), parametric B-Rep models for all **6 in-scope automotive parts**, **true B-Rep clash detection & minimum-distance heatmap generation**, **geometry-verified automated fix suggestions**, web-optimized GLB export, and FastAPI CAD endpoints so Wave 3 is complete and callable by both Babylon.js (`BL-006`) and the CAD/BOM Agent (`BL-007`).

## User Story

As a Design Engineer, I want deterministic OpenCASCADE B-Rep clash detection, minimum-distance heatmaps, and verified fix suggestions for any of the 6 supported vehicle parts, so that I catch interference issues immediately without manual CAD inspection.

## Acceptance Criteria

- Given `cad_engine/Dockerfile` and `cad_engine/cloudbuild.yaml`, when run via `.gitlab-ci.yml`'s `verify-cad-engine` job with `_RUN_REPRO_CHECK=true`, then Linux container builds succeed, geometry probes & pytest pass, and 3x `--no-cache` builds produce deterministic geometry metrics (volume, bbox, min distance) within `1e-6`.
- Given the 6 in-scope parts (*Air Intake Duct, Rear Spoiler, Front Splitter, Splash Shield, Front Grille, Side Skirt*), when baseline assembly loads, then all 6 produce valid closed B-Rep solids (`isValid() == True`) with zero clashes across adjacent pairs.
- Given a modified part parameter set that causes overlap or clearance violation (e.g., Front Splitter extended into Splash Shield, Air Intake Duct enlarged toward Front Grille), when analyzed via OpenCASCADE (`BRepAlgoAPI_Common` + `BRepExtrema_DistShapeShape`), then output returns exact `clash_volume_mm3`, `min_distance_mm`, closest witness points `(p1, p2)`, `status` (`CRITICAL|WARNING|PASS`), and per-vertex heatmap scalar distances matching exported GLB vertices 1:1.
- Given a detected clash or clearance violation, when `include_fix_suggestions=true`, then the automated fix suggester searches bounded parameter adjustments, **re-verifies each candidate in OpenCASCADE** (`clash_volume_mm3 == 0` and `min_distance_mm >= required_clearance_mm`), and returns ranked `FixSuggestion[]` (or explicit `manual_redesign_required: true` if unsolvable).
- Given the FastAPI CAD API, when invalid parameters (`422`), out-of-scope parts (`400`/`404`), or path-traversal asset filenames (`400`/`404`) are requested, then errors return cleanly; valid runs stream `.glb` (`model/gltf-binary`), `.step`, and `heatmap.json` safely.

## Definition of Done

- [ ] `cad_engine/Dockerfile`, `cad_engine/cloudbuild.yaml` (matches `.gitlab-ci.yml` `_RUN_REPRO_CHECK`, does not push/deploy; **note:** CI submits `cad_engine` as the source directory, so Docker build context inside `cad_engine/cloudbuild.yaml` is `.` = `cad_engine/`), probes & pytest suite.
- [ ] Parametric CadQuery models & assembly envelope fixtures for all 6 in-scope parts + 3 scripted clash scenarios.
- [ ] True B-Rep clash engine (`BRepAlgoAPI_Common`), exact min-distance (`BRepExtrema_DistShapeShape`), vertex heatmap generator, and OCCT-verified automated fix suggester.
- [ ] GLB/glTF 2.0 + `heatmap.json` + `analysis_result.json` exporter (local disk in `dev`, `cad/` GCS prefix via `BL-003` storage adapter in `development`).
- [ ] FastAPI routes: `GET /api/cad/parts`, `POST /api/cad/analyze`, `GET /api/cad/analyses/{id}`, `GET /api/cad/analyses/{id}/assets/{filename}`, `POST /api/cad/analyses/{id}/apply-fix`.
- [ ] Tests: Analytical overlap/gap accuracy tests, 6-part solid validity tests, verified fix re-check tests, GLB integrity check, and API path-traversal tests.

## Out of Scope

- Detailed internal CAD sub-assemblies beyond the 6 exterior/aerodynamic parts (Future Scope).
- Babylon.js web viewer UI — `BL-006` (Wave 3).

## Open Questions / Assumptions

- Keep total exported GLB payload for all 6 fixture parts under 10 MB for snappy WebGL loading in Cloud Run.
- Verify backend container memory/CPU limits in `infra/cloud_run.tf` if OpenCASCADE runs in-process inside the backend service, or confirm whether a separate CAD runner endpoint is needed later.

## Additional Notes

- Aligns directly with `.gitlab-ci.yml`'s `verify-cad-engine` job (referred to as `BL-003` in the CI file comment).
- Exposes `CadAnalysisPort` consumed by `BL-007` (CAD/BOM Agent).

## Technical Requirements

**CAD Engine:** `cad_engine/Dockerfile`, `cad_engine/cloudbuild.yaml`, `cad_engine/src/cad_engine/{models,clash,heatmap,fix_suggester,exporter,schemas}.py`, `cad_engine/tests/`.

**Backend:** `backend/app/routes/cad.py`, `backend/app/services/cad_service.py`.

**CI / Infra:** `.gitlab-ci.yml` (`verify-cad-engine`), `infra/product_storage.tf` (`cad/`).

## Isolation Notes

Owns `cad_engine/` and `/api/cad/*` endpoints. Self-contained with fixture geometry for all 6 parts and requires zero LLM calls.
