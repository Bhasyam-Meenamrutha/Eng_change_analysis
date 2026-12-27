# Quickstart Validation Guide: BL-003

## 1. Local Mode (`APP_ENV=dev` — zero GCP/Terraform needed)
No extra setup required — `APP_ENV=dev` automatically creates `backend/local_dev.db` (SQLite), `backend/local_storage/`, and seeds the 6 parts + mock Tier 1/2 suppliers + BOM hierarchy + sample ECR document.

```powershell
backend\.venv\Scripts\pytest.exe backend\tests -v
```
Expected: All `BL-001`, `BL-002`, and `BL-003` tests pass.

## 2. Frontend Tests & Build
```powershell
Push-Location frontend
npm test
npm run build
Pop-Location
```

## 3. Manual End-to-End Check
1. Start backend (`APP_ENV=dev`) and frontend (`npm run dev`).
2. Sign in as `design_engineer` → confirm seeded mock BOM/ECR documents appear in the live Document Library table.
3. Upload `backend/seed/sample_bom.csv` into `bom/` → confirm `duplicate: true` or parsed BOM counts; upload a modified copy → confirm `version` increments to `2`.
4. Filter by part (`Front Splitter`) and folder (`bom`), download the file, and soft-delete a test upload.
5. Sign in as `engineering_manager` → verify upload folder dropdown only offers `reference` and `knowledge` (no `ecr`/`bom`/`cad`/`reports`).
6. Switch `APP_ENV=development` without `GCS_BUCKET` / `DB_*` → confirm backend fails startup cleanly (zero silent fallback).
