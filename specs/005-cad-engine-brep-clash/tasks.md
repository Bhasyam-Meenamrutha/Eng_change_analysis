# Tasks: BL-005 (`005-cad-engine-brep-clash`)

- [X] T001 Create `cad_engine/pyproject.toml`, `cad_engine/requirements.txt`, `cad_engine/Dockerfile`, `cad_engine/cloudbuild.yaml` (`_RUN_REPRO_CHECK`, build context `.`), and `cad_engine/probes/verify_occt.py`
- [X] T002 Create `cad_engine/src/cad_engine/__init__.py` and `schemas.py` (`PartSpec`, `ParameterSpec`, `ClashPairResult`, `FixSuggestion`, `ClashAnalysisResult`)
- [X] T003 Create `cad_engine/src/cad_engine/models.py` (6 parametric automotive parts aligned by `PART-AID-001`–`PART-SSK-006`, baseline zero-clash assembly + 3 clash scenarios; real CadQuery/OCP + local analytical box fallback)
- [X] T004 Create `cad_engine/src/cad_engine/clash.py` (`BRepAlgoAPI_Common`, `BRepExtrema_DistShapeShape`, `GProp_GProps`, `Bnd_Box` + analytical fallback) and `heatmap.py` (per-vertex signed distance + RGB ramp)
- [X] T005 Create `cad_engine/src/cad_engine/fix_suggester.py` (deterministic bounded search + full re-verification + `manual_redesign_required` fallback)
- [X] T006 Create `cad_engine/src/cad_engine/exporter.py` (valid binary glTF 2.0 `.glb` with `POSITION`, `NORMAL`, `COLOR_0`, `heatmap.json`, `analysis_result.json`, STEP export under OCP) and `engine.py` (`CadAnalysisPort`)
- [X] T007 Create `cad_engine/tests/test_cad_engine.py` (6-part validity, baseline zero-clash, analytical overlap/gap accuracy, 3 scripted clash scenarios, verified fix re-check, unsolvable fallback, GLB header/chunk & vertex count match)
- [X] T008 Create `backend/app/services/cad_service.py` and `backend/app/routes/cad.py` (`GET /api/cad/parts`, `POST /api/cad/analyze`, `GET /api/cad/analyses/{id}`, `GET /api/cad/analyses/{id}/assets/{filename}`, `POST /api/cad/analyses/{id}/apply-fix`), mount in `backend/app/main.py`
- [X] T009 Create `backend/tests/test_cad_api.py` (auth `401`, CSRF `403`, out-of-scope `400`/`404`, bounds `422`, path-traversal `400`/`404`, GLB streaming MIME `model/gltf-binary`, apply-fix roundtrip)
- [X] T010 Run `pytest cad_engine/tests` + full `pytest backend/tests`, validate `cad_engine/cloudbuild.yaml` YAML syntax, and mark all tasks `[X]`
