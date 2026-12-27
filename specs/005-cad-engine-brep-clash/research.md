# Phase 0 Research & Decisions: BL-005 (`005-cad-engine-brep-clash`)

## 1. Dual Geometry Kernel (`opencascade` vs `analytical_dev_fallback`)
- **Decision**: Implement real CadQuery 2.4 / OpenCASCADE (`OCP`) B-Rep builders (`BRepAlgoAPI_Common`, `BRepExtrema_DistShapeShape`, `GProp_GProps`, `Bnd_Box`) used automatically in Linux AMD64 containers (`cad_engine/Dockerfile` / Cloud Build `verify-cad-engine`), plus an exact analytical box-primitive counterpart when `OCP` is absent locally on Windows (`APP_ENV=dev`).
- **Rationale**: Keeps local development fast and testable without breaking Constitution Principle IV — provenance fields `engine_backend` and `verified_by_occt` ALWAYS truthfully report which kernel executed.
- **Alternatives considered**: Mocking CAD numbers (rejected — violates deterministic accuracy); forcing Linux VM for every unit test (rejected — slows local API/viewer iteration).

## 2. Cloud Build Context Alignment (`.gitlab-ci.yml` `verify-cad-engine`)
- **Decision**: Inside `cad_engine/cloudbuild.yaml`, Docker build context is `.` (`= cad_engine/`).
- **Rationale**: `.gitlab-ci.yml` executes `gcloud builds submit cad_engine --config=cad_engine/cloudbuild.yaml --substitutions=_RUN_REPRO_CHECK=...`, uploading `cad_engine/` as the root build archive.

## 3. Pure-Python Binary glTF 2.0 (`.glb`) Exporter
- **Decision**: Pack subdivided box meshes directly into valid glTF 2.0 binary chunks (`glTF` magic, `JSON`, `BIN\0`) with `POSITION`, `NORMAL`, `COLOR_0` (heatmap RGB), and `SCALAR` indices using stdlib `struct`.
- **Rationale**: Zero heavy native mesh-export dependencies; guarantees 1:1 vertex count alignment between GLB `POSITION` accessors and `heatmap.json`; converts mm → meters and Z-up → Babylon Y-up `(x, z, y) * 0.001`.

## 4. Deterministic Bounded Fix Suggestion Search
- **Decision**: Sweep each parameter within `[min_value, max_value]` in both directions, re-running exact pair checks (`clash_volume_mm3 == 0` and `min_distance_mm >= required_clearance_mm`), ranking by lowest normalized deviation from the engineer's requested value, or flagging `manual_redesign_required: true`.
