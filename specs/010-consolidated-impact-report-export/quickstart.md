# Quickstart Validation Guide: BL-010 (Consolidated Impact Report Export)

## Prerequisites
- Install updated backend dependency (`reportlab>=4.2.0,<5.0.0`):
  ```powershell
  c:\users\asus\.local\bin\uv.exe pip install --python backend\.venv\Scripts\python.exe reportlab
  ```
- Local `APP_ENV=dev` with `LocalDiskStorage` (`backend/local_storage/reports/`).

## Automated Verification Commands

### 1. Backend report export tests + full regression suite
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_report_export.py -v
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```
Expected: PDF starts with `%PDF-`, parses cleanly via `pypdf`, matches exact clash/cost numbers, Markdown contains all required sections, `X-Report-Object-Key` starts with `reports/`, back-to-back exports create distinct keys (zero overwrites), `edit_history` wording is omitted, excluded phrase absent in both MD & PDF, `design_engineer` receives `403`, invalid `Origin` receives `403`, missing latest returns `404`, bad format returns `422`.

### 2. Frontend tests & production build
```powershell
cd frontend; npm test -- --run; npm run build
```
Expected: `ReportExport.test.jsx` and all prior suites pass; `vite build` succeeds cleanly.

## Manual End-to-End Scenarios
1. Sign in as `chief_engineer`, open a reviewed ECR at `/ccb/ecrs/:id`, click **Export PDF** and **Export Markdown**, and verify valid files download with safe filenames and matching figures (including updated CCB comments and `Edited` timestamp).
2. Click **Export PDF** a second time and verify a second distinct file appears under `backend/local_storage/reports/<ecr_id>/` (prior file untouched).
3. Sign in as `engineering_manager`, open `/manager/ecrs/:id`, and confirm **Export PDF** / **Export Markdown** and **Latest** downloads work seamlessly.
4. Confirm `design_engineer` receives `403` when calling `POST /api/ccb/ecrs/{id}/report` or `GET /api/ccb/ecrs/{id}/report/latest`.
