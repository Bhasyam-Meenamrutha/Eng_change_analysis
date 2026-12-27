# Implementation Plan: BL-005 (`005-cad-engine-brep-clash`)

**Branch**: `005-cad-engine-brep-clash` | **Date**: 2026-12-27 | **Spec**: [spec.md](./spec.md)

## Architecture
- **Isolated `cad_engine/` package** (zero dependency on `backend/` or LLMs):
  - `cad_engine/Dockerfile`: deterministic `python:3.11-slim` (best CadQuery/OCP Linux AMD64 wheel compatibility) with `libgl1`, `libglu1-mesa`, `libxrender1`, `libxi6`, `libsm6`, `libxext6`, pinned `cadquery` / `OCP` / `numpy`, non-root `caduser`.
  - `cad_engine/cloudbuild.yaml`: build context `.` (`= cad_engine/`), `_RUN_REPRO_CHECK` substitution, runs `probes/verify_occt.py`, `pytest tests/`, and when `"true"` executes 3x `--no-cache` builds comparing SHA-256 checksums of canonical geometry metrics (tolerance `<= 1e-6`); **never pushes or deploys**.
  - `cad_engine/src/cad_engine/schemas.py`: Pydantic/dataclass schemas (`PartSpec`, `ParameterSpec`, `ClashPairResult`, `FixSuggestion`, `ClashAnalysisResult`).
  - `cad_engine/src/cad_engine/models.py`: Exact 6-part parametric vehicle envelope assembly (`PART-AID-001`–`PART-SSK-006`) with dual backend builders: real CadQuery/OpenCASCADE (`OCP`) solids when installed, plus exact coordinate-aligned analytical box-primitive solids when `OCP` is absent locally in `APP_ENV=dev` (truthfully reported via `engine_backend`).
  - `cad_engine/src/cad_engine/clash.py`: Exact OpenCASCADE B-Rep clash (`BRepAlgoAPI_Common` + `GProp_GProps` volume + `Bnd_Box` broad-phase) and minimum distance (`BRepExtrema_DistShapeShape` returning witness points `p1, p2`), plus exact analytical primitive counterpart when `OCP` is absent locally.
  - `cad_engine/src/cad_engine/heatmap.py`: Computes per-vertex signed distance (`< 0` penetrating, `0..required` warning, `> required` safe) aligned 1:1 with GLB vertices + RGB color ramp (`red → amber → green/blue`).
  - `cad_engine/src/cad_engine/fix_suggester.py`: Deterministic bounded parameter sweep/bisection re-running `clash.py` on every candidate; ranks zero-clash fixes by lowest normalized deviation, sets `verified_by_occt = (engine_backend == "opencascade")`, or `manual_redesign_required = True`.
  - `cad_engine/src/cad_engine/exporter.py`: Pure-Python valid binary glTF 2.0 (`.glb`) writer (with `POSITION`, `NORMAL`, `COLOR_0` vertex heatmap attributes and indices — zero heavy external asset libs needed!), `heatmap.json`, `analysis_result.json`, and STEP export when `OCP` is active.
  - `cad_engine/src/cad_engine/engine.py`: Clean orchestration façade & `CadAnalysisPort`.
  - `cad_engine/probes/verify_occt.py`: Reproducibility probe printing canonical JSON metrics & SHA-256 digest.
- **FastAPI Backend Integration (`backend/app/`)**:
  - `backend/app/services/cad_service.py`: Loads `cad_engine` cleanly (adds `cad_engine/src` to `sys.path`), runs analyses, stores artifacts via `BL-003` `StorageProvider` under `cad/analyses/<analysis_id>/...`, enforces `part_id` enum & parameter bounds (`422`), blocks path traversal (`400`/`404`).
  - `backend/app/routes/cad.py`: `GET /api/cad/parts`, `POST /api/cad/analyze`, `GET /api/cad/analyses/{id}`, `GET /api/cad/analyses/{id}/assets/{filename}`, `POST /api/cad/analyses/{id}/apply-fix`.
  - Mounts `cad.router` in `backend/app/main.py`.

## Constitution Check
- PASS: Strictly 6 parts (`PART-AID-001`–`PART-SSK-006`).
- PASS: Real OpenCASCADE/CadQuery in Linux Docker/Cloud Build (`verify-cad-engine`); honest `engine_backend` & `verified_by_occt` flags when OCP is absent locally.
- PASS: Zero LLM calls in CAD engine; deterministic math only.
- PASS: All `/api/cad/*` endpoints enforce auth (`401`), `Origin` CSRF (`403`), bounds (`422`), and path-traversal safety (`400`/`404`).
- PASS: `cad_engine/cloudbuild.yaml` uses build context `.` (`= cad_engine/`) with `_RUN_REPRO_CHECK`, zero push/deploy.
