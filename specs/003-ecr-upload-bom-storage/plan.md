# Implementation Plan: ECR, BOM & Reference Upload with Managed Storage (BL-003)

**Branch**: `003-ecr-upload-bom-storage` | **Date**: 2026-12-27 | **Spec**: [spec.md](./spec.md)

## Summary

Connect the Wave 1 upload panel to real persistent storage, structured BOM & Tier 1/2 supplier ingestion, and a searchable Document Library across all 3 role dashboards. A single `APP_ENV` variable cleanly switches the entire data and storage layer:
- `APP_ENV=dev` → **100% local**: SQLite (`backend/local_dev.db`, unless `DATABASE_URL` overrides) + local disk storage (`backend/local_storage/`), zero GCP/Terraform/CI required.
- `APP_ENV=development` → **100% Terraform/CI GCP**: Cloud SQL PostgreSQL 16 (`ford_forge`) + GCS (`GCS_BUCKET`, managed folders `ecr/`, `bom/`, `cad/`, `reference/`, `knowledge/`, `reports/`), failing closed if required config is missing.

Includes Alembic migration `0002_documents_bom_suppliers` (portable SQLAlchemy types working on both SQLite and PostgreSQL 16), folder-level RBAC enforcement, SHA-256 deduplication (`duplicate: true`) and filename versioning (`v2`, `v3`...), atomic CSV/XLSX parsing, multi-format text extraction, cohesive mock POC seed dataset covering all 6 in-scope parts aligned by `part_id`, and the `on_document_uploaded(document_id)` hook for `BL-004`.

## Technical Context

**Language/Version**: Python 3.12 (`backend/.venv` via `uv`), React 18 + Vite + Ant Design v5 + Tailwind v3 (`frontend/`).

**Primary Dependencies** (additions to `backend/requirements.txt`):
- `python-multipart>=0.0.12,<1.0.0` (FastAPI multipart file uploads)
- `google-cloud-storage>=2.18.0,<3.0.0` (lazily imported only when `APP_ENV=development`)
- `pypdf>=5.0.0,<6.0.0` (PDF text extraction)
- `python-docx>=1.1.2,<2.0.0` (DOCX text extraction)
- `openpyxl>=3.1.5,<4.0.0` (XLSX BOM/supplier parsing)

**Storage**:
- Relational DB: Portable SQLAlchemy 2.x ORM (`JSON`, `String`, `Integer`, `Boolean`, `Float`, `Text`, `DateTime(timezone=True)`) → SQLite locally in `APP_ENV=dev` / Cloud SQL PostgreSQL 16 `ford_forge` in `APP_ENV=development`.
- Object Store: `StorageProvider` (`LocalDiskStorage` in `APP_ENV=dev` / `GCSStorage` in `APP_ENV=development`).

**Testing**: `pytest` + `httpx` covering upload/download/archive, folder RBAC across all 3 roles & 6 folders, SHA-256 deduplication vs versioning, path traversal & MIME/size guards, atomic BOM/supplier CSV/XLSX parsing, `APP_ENV=development` fail-closed behavior, and mocked GCS adapter; frontend `vitest` tests for `DocumentLibraryTable` and live `EcrUploadPanel`.

**Target Platform**: Local Windows/Linux dev (`APP_ENV=dev`, zero GCP required) and GCP Cloud Run (`APP_ENV=development`, unchanged `infra/` and `.gitlab-ci.yml`).

**Constraints**:
- Zero changes to `infra/` or `.gitlab-ci.yml` required.
- Strict 6-part scope (`PART-AID-001` through `PART-SSK-006`).
- Zero password/DSN leakage; `Origin` check on mutating routes (`POST`, `DELETE`).
- Exposes clean `on_document_uploaded(document_id)` hook for `BL-004` without pulling embedding libraries into `BL-003`.

## Constitution Check

| Principle / Rule | Status | How This Plan Complies |
| --- | --- | --- |
| I. Product Scope (6 parts + cohesive mock data) | PASS | `parts` table seeded with exact 6 parts; `backend/seed/` contains aligned Tier 1/2 suppliers, BOM hierarchy, CAD detail metadata, and sample ECRs. |
| II. `APP_ENV` Auth, Folder RBAC & Security | PASS | Single `APP_ENV` switches DB & storage cleanly; backend enforces folder upload/archive RBAC (`403`), `Origin` check (`403`), auth (`401`), path-traversal sanitization, zero-byte rejection, extension allowlist (`415`), and size limit (`413`). |
| III. Role Hierarchy & Dedicated Dashboards | PASS | `design_engineer` sees full upload + library; `engineering_manager` can upload to `reference/`/`knowledge/`; `chief_engineer` can upload to `knowledge/`; all 3 roles can search, filter, and download. |
| IV. Deterministic Accuracy | PASS | BOM/supplier numeric fields parsed deterministically with strict validation; malformed files roll back atomically. |
| V. Spec-Driven Delivery & Testing | PASS | Clean `StorageProvider` adapter port, atomic Alembic migration `0002`, comprehensive pytest + Vitest coverage. |
| Existing Infra Compatibility | PASS | Targets exact 6 managed folders from `infra/product_storage.tf` and `GCS_BUCKET` / `DB_*` env vars from `infra/cloud_run.tf`. |

## Project Structure

### Documentation (this feature)

```text
specs/003-ecr-upload-bom-storage/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── openapi.yaml
├── checklists/
│   └── requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
backend/
├── requirements.txt                         # + python-multipart, google-cloud-storage, pypdf, python-docx, openpyxl
├── seed/
│   ├── parts_catalog.json                   # 6 parts + CAD design & detail metadata (aligned with BL-005 part_ids)
│   ├── sample_bom.csv                       # Cohesive BOM hierarchy covering all 6 parts
│   ├── sample_suppliers.csv                 # Tier 1 & Tier 2 suppliers (single-source + PPAP fields)
│   └── sample_ecr_front_splitter.md         # Sample ECR document for immediate testing
├── alembic/versions/
│   └── 0002_documents_bom_suppliers.py      # Creates parts, documents, bom_items, suppliers
├── app/
│   ├── core/config.py                       # + GCS_BUCKET, LOCAL_STORAGE_DIR, MAX_UPLOAD_MB, MAX_CAD_UPLOAD_MB
│   ├── db/
│   │   ├── base.py                          # DeclarativeBase for ORM models
│   │   └── session.py                       # APP_ENV-switched URL (SQLite dev vs Postgres development) + get_db()
│   ├── models/
│   │   ├── __init__.py
│   │   ├── part.py
│   │   ├── document.py
│   │   ├── bom.py
│   │   └── supplier.py
│   ├── schemas/
│   │   └── documents.py
│   ├── services/
│   │   ├── storage.py                       # StorageProvider, LocalDiskStorage, GCSStorage, key sanitizer
│   │   ├── folder_rbac.py                   # Canonical folder upload/read/delete permission matrix
│   │   ├── doc_extractor.py                 # PDF/DOCX/TXT/MD/CSV/XLSX/JSON text extraction
│   │   ├── bom_parser.py                    # Atomic BOM & Tier 1/2 supplier CSV/XLSX parser
│   │   ├── document_hooks.py                # on_document_uploaded(document_id) hook for BL-004
│   │   └── seed_service.py                  # Idempotent startup/CLI seeding of 6 parts + POC mock dataset
│   ├── routes/
│   │   └── documents.py                     # /api/documents/* + /api/data/{parts,bom,suppliers}
│   └── main.py                              # Mounts documents router + initializes DB/storage per APP_ENV

backend/tests/
├── test_storage_and_rbac.py                 # Local/mocked-GCS, path traversal, 401/403 matrix, dedup vs v2
└── test_bom_parser_and_api.py               # Upload/list/filter/download/delete, CSV/XLSX atomicity, seed pack

frontend/src/
├── services/documentsApi.js                 # Live multipart upload, list, download, archive, parts/bom/suppliers
├── services/uploadService.js                # Thin wrapper delegating to documentsApi
├── components/EcrUploadPanel.jsx            # Role-filtered folder selector, live upload progress, error banners
├── components/DocumentLibraryTable.jsx      # Searchable, filterable table (.custom-table-style, download, archive)
├── pages/DesignEngineerDashboard.jsx        # Live upload + Document Library + live KPIs
├── pages/EngineeringManagerDashboard.jsx    # Read + allowed upload (reference/knowledge) Document Library
└── pages/ChiefEngineerDashboard.jsx         # Read + allowed upload (knowledge) Document Library

frontend/tests/
└── DocumentLibraryTable.test.jsx            # Filtering, badges, download/archive role controls
```

## Complexity Tracking

No constitution violations — section intentionally empty.
