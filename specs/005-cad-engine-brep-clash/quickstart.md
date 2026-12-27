# Quickstart Validation Guide: BL-005

## 1. Run Reproducibility Probe & CAD Engine Unit Tests
```powershell
backend\.venv\Scripts\python.exe cad_engine\probes\verify_occt.py
backend\.venv\Scripts\pytest.exe cad_engine\tests -v
```
Expected: All 6 parts valid, baseline `PASS` (`min_distance_mm: 10.0`), 4/4 tests passing, deterministic SHA-256 checksum.

## 2. Run Backend CAD API Tests
```powershell
backend\.venv\Scripts\pytest.exe backend\tests\test_cad_api.py -v
```
Expected: `401`/`403`/`404`/`422`, path-traversal block, GLB `model/gltf-binary` streaming, and `apply-fix` returning `PASS` (`0.0 mm³`).

## 3. Cloud Build Verification (Real OpenCASCADE on Linux AMD64)
Trigger manual GitLab CI job **`verify-cad-engine`** (executes `cad_engine/cloudbuild.yaml` with `_RUN_REPRO_CHECK=true`, 3x `--no-cache` determinism check, no push/deploy).
