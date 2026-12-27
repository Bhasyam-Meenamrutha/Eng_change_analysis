# Feature Specification: CadQuery / OpenCASCADE 3D CAD Engine, B-Rep Clash & Fix Suggestions (BL-005)

**Feature Branch**: `005-cad-engine-brep-clash`

**Created**: 2026-12-27

**Status**: Draft

**Input**: User description: "Implement BL-005: CadQuery / OpenCASCADE 3D CAD Engine, B-Rep Clash & Fix Suggestions"

## Clarifications

### Session 2026-12-27

- Q: How should `cad_engine` behave on local Windows machines where native OpenCASCADE (`OCP`) binaries may not be installed vs Linux Docker / Cloud Build (`verify-cad-engine`)? → A: Ship a complete, real CadQuery + OpenCASCADE (`OCP`) B-Rep kernel (`BRepAlgoAPI_Common`, `BRepExtrema_DistShapeShape`, `GProp_GProps`, `Bnd_Box`, STEP & GLB export) as the primary engine used in Linux Docker / Cloud Build and whenever `OCP` is installed, plus an explicit, clearly labeled deterministic analytical geometry fallback (`engine_backend: "analytical_dev_fallback"`, `verified_by_occt: false`) exclusively when `OCP` is absent in `APP_ENV=dev` — never silently pretending OpenCASCADE ran.
- Q: What exact build context does `cad_engine/cloudbuild.yaml` use? → A: `.` (= `cad_engine/`), matching `.gitlab-ci.yml`'s `gcloud builds submit cad_engine --config=cad_engine/cloudbuild.yaml --substitutions=_RUN_REPRO_CHECK=...`, with zero image push or Cloud Run deploy.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Parametric 6-Part Assembly & Reproducible `cad_engine/` Build (Priority: P1)

As a platform engineer or CAD developer, I want an isolated `cad_engine/` module with parametric solid models for all 6 in-scope automotive parts and a reproducible Linux container build verified by `verify-cad-engine` so that geometry results are deterministic across builds.

**Why this priority**: Deterministic 3D geometry is the foundation for clash detection, heatmaps, fix suggestions, and the Babylon.js viewer.

**Independent Test**: Validate all 6 parts compile with valid bounds/positive volume, baseline assembly reports zero clashes, and `cad_engine/Dockerfile` + `cad_engine/cloudbuild.yaml` implement probes, pytest, and 3x `--no-cache` determinism checks within `1e-6`.

**Acceptance Scenarios**:

1. **Given** `cad_engine/Dockerfile` and `cad_engine/cloudbuild.yaml`, **When** run via `.gitlab-ci.yml` (`_RUN_REPRO_CHECK=true`), **Then** builds succeed, import/geometry probes pass, pytest passes, and 3x `--no-cache` runs produce identical canonical metrics within `1e-6`.
2. **Given** the 6 in-scope parts (*Air Intake Duct, Rear Spoiler, Front Splitter, Splash Shield, Front Grille, Side Skirt*), **When** baseline assembly loads, **Then** every part has valid closed geometry (positive volume, valid bbox) aligned by `part_id` (`PART-AID-001`–`PART-SSK-006`) with zero baseline clashes.

---

### User Story 2 - True B-Rep Clash Detection & Minimum-Distance Heatmap (Priority: P1)

As a Design Engineer, I want exact interference volume, minimum surface distance, witness points, severity classification, and per-vertex heatmap data whenever I modify a part parameter so that I immediately catch physical clashes before releasing an ECR.

**Why this priority**: Core pain point #3 — replaces manual interference checking with deterministic math (never guessed by an LLM).

**Independent Test**: Run baseline (expects `PASS`, `0.0 mm³` clash) and 3 scripted clash/clearance mutations (Front Splitter extension into Splash Shield, Air Intake Duct radius toward Front Grille, Side Skirt drop toward Splash Shield), verifying exact clash volumes, min distances, witness points, and 1:1 heatmap arrays matching GLB vertices.

**Acceptance Scenarios**:

1. **Given** a modified part overlaps a neighbor, **When** analyzed, **Then** status is `CRITICAL`, `clash_volume_mm3 > 0`, exact clash bounding box & witness points `(p1, p2)` are returned, and penetrating heatmap vertices hold negative/zero distances.
2. **Given** a part stays disjoint but closer than `required_clearance_mm`, **When** analyzed, **Then** status is `WARNING`, `clash_volume_mm3 == 0`, and `0 < min_distance_mm < required_clearance_mm`.
3. **Given** a part meets nominal clearance against all neighbors, **When** analyzed, **Then** status is `PASS`.

---

### User Story 3 - Geometry-Verified Automated Fix Suggestions & Preview (Priority: P1)

As a Design Engineer, I want ranked automated fix suggestions that are re-verified by the geometry engine before being returned, plus the ability to preview any suggestion so I can make safe human-in-the-loop (HITL) decisions.

**Why this priority**: Directly enables HITL automated fix suggestions (`BL-006`, `BL-007`) with zero hallucinated geometry.

**Independent Test**: On a clashing analysis, verify ranked `FixSuggestion[]` return exact `before`/`after`/`delta` parameter edits that achieve `0.0 mm³` clash and `>= required_clearance_mm`; on an intentionally unsolvable extreme constraint, verify `manual_redesign_required: true`.

---

### User Story 4 - GLB/Heatmap Export & Authenticated FastAPI CAD API (Priority: P1)

As a frontend viewer (`BL-006`) or AI agent (`BL-007`), I want REST endpoints to list the 6 parts, run analyses, stream `.glb` / `.step` / `heatmap.json` assets safely, and apply a fix preview.

**Independent Test**: Hit `GET /api/cad/parts`, `POST /api/cad/analyze`, `GET /api/cad/analyses/{id}`, `GET /api/cad/analyses/{id}/assets/{filename}`, and `POST /api/cad/analyses/{id}/apply-fix`; confirm `401` unauthenticated, `403` bad `Origin`, `400`/`404` path traversal & out-of-scope parts, `422` out-of-bounds parameters, and valid glTF 2.0 GLB binary header (`glTF`).

## Requirements *(mandatory)*

- **FR-001**: System MUST isolate CadQuery/OpenCASCADE code inside `cad_engine/` with `cad_engine/Dockerfile`, `cad_engine/cloudbuild.yaml` (`_RUN_REPRO_CHECK`, context `.` = `cad_engine/`, no push/deploy), probes, and pytest suite.
- **FR-002**: System MUST model all 6 canonical parts (`PART-AID-001`–`PART-SSK-006`) with validated parameter bounds, baseline transforms, nominal clearances, and neighbor adjacency lists.
- **FR-003**: Clash & min-distance engine MUST use real OpenCASCADE (`BRepAlgoAPI_Common`, `BRepExtrema_DistShapeShape`, `GProp_GProps`, `Bnd_Box`) whenever `OCP` is installed, explicitly setting `engine_backend` and `verified_by_occt` truthfully.
- **FR-004**: Heatmap generator MUST output per-vertex signed/unsigned distance arrays aligned 1:1 with exported GLB vertices plus witness-point line segments and min/max scale.
- **FR-005**: Fix suggester MUST search bounded parameter adjustments deterministically, re-verify each candidate with the clash engine, rank by lowest design deviation, and set `manual_redesign_required: true` when no feasible fix exists.
- **FR-006**: Exporter MUST generate valid binary glTF 2.0 (`.glb`), `heatmap.json`, and `analysis_result.json` (total baseline payload `< 10 MB`), writing via local disk (`APP_ENV=dev`) or `cad/` GCS prefix (`APP_ENV=development`).
- **FR-007**: FastAPI MUST expose `/api/cad/parts`, `/api/cad/analyze`, `/api/cad/analyses/{id}`, `/api/cad/analyses/{id}/assets/{filename}`, and `/api/cad/analyses/{id}/apply-fix` with auth (`401`), `Origin` CSRF (`403`), bounds validation (`422`), and path-traversal protection (`400`/`404`).
- **FR-008**: System MUST expose `CadAnalysisPort` cleanly for direct reuse by `BL-007` (CAD/BOM Agent).

## Success Criteria *(mandatory)*

- **SC-001**: All 6 parts generate valid baseline geometry with zero clashes (`PASS`).
- **SC-002**: All 3 scripted mutation scenarios trigger accurate clash/clearance violations and produce verified zero-clash fix suggestions.
- **SC-003**: Exported `.glb` binaries pass glTF 2.0 header/JSON-chunk validation with matching `heatmap.json` vertex counts and total size `< 10 MB`.
- **SC-004**: All CAD API security/validation tests (`401`, `403`, `400`/`404`, `422`) pass 100%.
- **SC-005**: `cad_engine/cloudbuild.yaml` matches `.gitlab-ci.yml` `verify-cad-engine` verbatim (context `.`, `_RUN_REPRO_CHECK`, zero push/deploy).
