# Implementation Plan: Consolidated Impact Report Export (`reports/`)

**Branch**: `010-consolidated-impact-report-export` | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/010-consolidated-impact-report-export/spec.md`

## Summary

Implement deterministic, versioned **PDF** and **Markdown** consolidated impact report export (`BL-010`) consuming `BL-009`'s `build_consolidated_package()` and persisting immutable artifacts solely inside the existing Terraform-managed `reports/` storage prefix (`LocalDiskStorage` in `APP_ENV=dev`, `GCSStorage` in `APP_ENV=development`).

1. **Deterministic Report Generator (`backend/app/services/report_generator.py`)**:
   - Pure-Python **Markdown** renderer producing structured, escaped executive report with all required sections (Cover metadata, Executive Summary, `HOLD`/`PROCEED`, Change Request, CAD/BOM & exact clash/fix metrics, Supplier Tier 1/2 & single-source alerts, Manufacturing, Cost & Risk breakdown & total, updated CCB comments — **latest wording only**, `Edited` badge + timestamp, omitting `edit_history` per Q2 — citations, data gaps, and full decision/routing audit trail).
   - Pure-Python **PDF** renderer using `reportlab` (`>=4.2.0,<5.0.0`, zero OS/browser binaries, clean pagination & repeating styles, safe XML escaping).
   - Hard defensive exclusion check guaranteeing `"Coordinate with relevant department owners."` never appears in generated output.
   - Versioned immutable storage key: `reports/<safe_ecr_id>/v<rev>-<YYYYMMDDTHHMMSSffffffZ>.<ext>` (microsecond UTC timestamp ensures rapid same-second exports never overwrite).
2. **Storage Adapter Extension (`backend/app/services/storage.py`)**:
   - Add `list_keys(prefix: str) -> List[str]` to `StorageProvider`, `LocalDiskStorage`, and `GCSStorage` so `GET .../report/latest` finds the newest stored artifact cleanly without DB migrations or polluting the Document Library / RAG index.
3. **API Endpoints (`backend/app/routes/ccb.py`)**:
   - `POST /api/ccb/ecrs/{ecr_id}/report?format=pdf|md` — authorized for `chief_engineer` **and** `engineering_manager` (per Q1; `design_engineer` receives `403`), Origin-validated (`403`), returns streamed report bytes with `Content-Type`, safe `Content-Disposition: attachment; filename="..."`, and `X-Report-Object-Key` / `X-Report-Version` headers (or `download=false` JSON metadata option when UI needs metadata? Simpler: always return streamed binary with custom metadata headers `X-Report-Object-Key`, `X-Report-Revision`, `X-Report-Generated-At`, `X-Content-Type-Options: nosniff` — clean, standard, 1-click download!).
   - `GET /api/ccb/ecrs/{ecr_id}/report/latest?format=pdf|md` — authorized for `chief_engineer` **and** `engineering_manager` (`403` for `design_engineer`), returns newest stored artifact under `reports/<safe_ecr_id>/` matching extension, or `404` if none exists yet.
   - Unsupported `format` returns `422`.
4. **Frontend Export Controls**:
   - Add `exportReport(ecrId, format)` and `downloadLatestReport(ecrId, format)` (blob fetch with `credentials: "include"`, browser download trigger, filename parsed safely from `Content-Disposition` or fallback) in `frontend/src/services/ccbApi.js`.
   - Wire **Export PDF** and **Export Markdown** buttons cleanly into `Role3EcrDetailPage.jsx` (CCB view), `ChiefEngineerDashboard.jsx` (compact row download action / latest export), and `Role2EcrDetailPage.jsx` (Engineering Manager view per Q1).

## Technical Context

**Language/Version**: Python 3.12 (FastAPI, ReportLab 4.x); JavaScript / React 18 (Vite, Ant Design v5)
**Primary Dependencies**: Add `reportlab>=4.2.0,<5.0.0` to `backend/requirements.txt` (pure-Python, zero OS/Chromium deps). Zero new frontend dependencies.
**Storage**: Existing `StorageProvider` (`LocalDiskStorage` in `APP_ENV=dev`, `GCSStorage` targeting `GCS_BUCKET` managed folder `reports/` in `APP_ENV=development`). Zero Alembic migrations required.
**Testing**: Backend `pytest` (`backend/tests/test_report_export.py`); Frontend `vitest` (`frontend/tests/ReportExport.test.jsx`).
**Target Platform**: Local `APP_ENV=dev` (Windows/macOS/Linux) and GCP Cloud Run `APP_ENV=development` (Linux AMD64 `backend/Dockerfile`).
**Project Type**: Full-stack web application (`backend/` + `frontend/`).
**Performance Goals**: Deterministic rendering `<500ms` for typical ECR reports; zero LLM calls during export.
**Constraints**:
- Single `APP_ENV` variable switch; zero edits to `infra/` or `.gitlab-ci.yml`.
- Zero DB schema changes (`0005_ccb_comments_and_decisions` stays single Alembic head).
- Strict `chief_engineer` + `engineering_manager` access (Q1), `design_engineer` denied `403`.
- CCB comments in reports show latest wording only, no `edit_history` (Q2).
- Hard exclusion of `"Coordinate with relevant department owners."` in both Markdown and PDF outputs.
**Scale/Scope**: POC covering 6 automotive parts, multi-revision ECR packages, archival `reports/<ecr_id>/` history.

## Constitution Check

| Principle / Rule | Status | Notes |
|---|---|---|
| I. Product Scope (6 parts only) | PASS | Renders whatever package `BL-009` provides; out-of-scope flag shown verbatim. |
| II. Auth, Origin & RBAC Security | PASS | Both routes require auth (`401`), `POST` validates `Origin` (`403`), `chief_engineer` & `engineering_manager` allowed, `design_engineer` denied (`403`), sanitized attachment filename & safe object key prefix (`reports/`). |
| III. Role Hierarchy & Hard Exclusion | PASS | CCB & Manager export controls; excluded phrase banned defensively in generator and verified via tests (both MD & extracted PDF text). |
| IV. Deterministic Accuracy | PASS | Zero LLM calls; clash, clearance, risk scores, cost lines, and total copied verbatim from `ConsolidatedEcrPackage`. |
| V. Spec-Driven & Testing Discipline | PASS | Focused strictly on `BL-010`; tests verify PDF header/text, MD sections, `reports/` path, non-overwrite, latest download, `404`, `422`, `401`/`403`, Origin `403`, Q2 edit-history omission, and excluded-phrase ban. |
| Infra & CI/CD Preservation | PASS | Zero changes to `infra/` or `.gitlab-ci.yml`; `reportlab` installs cleanly in existing `backend/Dockerfile` (`pip install -r requirements.txt`). |

**Post-Design Re-Check**: PASS — no violations.

## Project Structure

### Documentation (this feature)

```text
specs/010-consolidated-impact-report-export/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── checklists/
│   └── requirements.md
└── contracts/
    └── openapi.yaml
```

### Source Code (repository root)

```text
backend/
├── requirements.txt                         # Add reportlab>=4.2.0,<5.0.0
├── app/
│   ├── services/
│   │   ├── storage.py                       # Add list_keys(prefix) to StorageProvider, LocalDiskStorage, GCSStorage
│   │   └── report_generator.py              # New deterministic MD + ReportLab PDF generator & archival service
│   └── routes/
│       └── ccb.py                           # Add POST .../report & GET .../report/latest (chief_engineer + engineering_manager)
└── tests/
    └── test_report_export.py                # New comprehensive BL-010 backend test suite

frontend/src/
├── services/
│   └── ccbApi.js                            # Add exportReport & downloadLatestReport blob helpers
├── components/
│   └── ReportExportButtons.jsx              # Reusable Export PDF / Export Markdown + Download Latest control
└── pages/
    ├── Role3EcrDetailPage.jsx               # Mount ReportExportButtons
    ├── ChiefEngineerDashboard.jsx           # Add quick PDF/MD export actions per row
    └── Role2EcrDetailPage.jsx               # Mount ReportExportButtons (per Q1)
frontend/tests/
└── ReportExport.test.jsx                    # New Vitest component test suite
```

## Complexity Tracking

No constitution violations; minimal footprint reusing `build_consolidated_package()` and existing `StorageProvider`.
