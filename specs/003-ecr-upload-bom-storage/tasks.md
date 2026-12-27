---

description: "Task list for BL-003: ECR, BOM & Reference Upload with Managed Storage"
---

# Tasks: ECR, BOM & Reference Upload with Managed Storage (BL-003)

**Input**: Design documents from `/specs/003-ecr-upload-bom-storage/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/openapi.yaml`, `quickstart.md`

**Tests**: Included per Constitution Principle V (mandatory automated tests for storage adapters, folder RBAC, path traversal, deduplication/versioning, atomic CSV/XLSX parsing, and live UI).

**Organization**: Tasks grouped by user story (`US1`–`US4`) plus setup, foundational DB/models, and final verification.

## Phase 1: Setup & Dependencies

- [X] T001 [P] Update `backend/requirements.txt` adding `python-multipart>=0.0.12,<1.0.0`, `google-cloud-storage>=2.18.0,<3.0.0`, `pypdf>=5.0.0,<6.0.0`, `python-docx>=1.1.2,<2.0.0`, and `openpyxl>=3.1.5,<4.0.0`
- [X] T002 [P] Update `.gitignore` and `.dockerignore` to exclude `backend/local_dev.db`, `backend/local_storage/`, and `*.db`
- [X] T003 [P] Update `backend/app/core/config.py` adding `GCS_BUCKET`, `LOCAL_STORAGE_DIR`, `MAX_UPLOAD_MB` (default `25`), `MAX_CAD_UPLOAD_MB` (default `50`), and fail-closed validation requiring `GCS_BUCKET` + DB settings when `APP_ENV=development`
- [X] T004 [P] Update `.env.example` with optional `LOCAL_STORAGE_DIR`, `MAX_UPLOAD_MB`, `MAX_CAD_UPLOAD_MB` placeholders

---

## Phase 2: Foundational (Portable DB, Models, Migration & Folder RBAC)

- [X] T005 Create `backend/app/db/base.py` (`DeclarativeBase`) and update `backend/app/db/session.py` to switch cleanly via `APP_ENV` (`dev` → SQLite `backend/local_dev.db` unless `DATABASE_URL`/`DB_*` set; `development` → strictly Cloud SQL PostgreSQL 16 `ford_forge`), exposing `get_db()` and `init_dev_db()`
- [X] T006 Create ORM models in `backend/app/models/__init__.py`, `part.py`, `document.py`, `bom.py`, and `supplier.py` matching `data-model.md` (`parts.part_id`, `part_name`, `category`, `baseline_revision`, `cad_metadata`; `documents.id`, `filename`, `sanitized_filename`, `folder_prefix`, `part_tags`, `content_type`, `size_bytes`, `sha256`, `storage_uri`, `object_key`, `uploaded_by`, `allowed_roles`, `ingestion_status`, `error_message`, `version`, `is_deleted`, `extracted_text`, `created_at`, `updated_at`; `bom_items.*`; `suppliers.*`)
- [X] T007 Create Alembic migration `backend/alembic/versions/0002_documents_bom_suppliers.py` (`down_revision = "0001_enable_pgvector"`) and update `backend/alembic/env.py` `target_metadata = Base.metadata`
- [X] T008 [P] Implement `backend/app/services/folder_rbac.py` encoding the exact 6-folder upload/read/archive permission matrix (`ecr/`, `bom/`, `cad/`, `reference/`, `knowledge/`, `reports/` — `reports/` non-writable/non-deletable manually)
- [X] T009 [P] Create `backend/app/services/document_hooks.py` exposing `on_document_uploaded(document_id)` no-op hook for `BL-004` RAG indexing
- [X] T010 [P] Create `backend/app/schemas/documents.py` matching `contracts/openapi.yaml`

---

## Phase 3: User Story 1 & 2 - Storage Adapters, Validation & Folder-RBAC API (Priority: P1)

- [X] T011 [US1] Implement `backend/app/services/storage.py` (`StorageProvider`, `LocalDiskStorage`, `GCSStorage` with lazy `google.cloud.storage` import, filename sanitizer rejecting `\x00`/`..`/`/`/`\`, key builder `<folder_prefix>/<doc_id>/<sanitized_filename>`, extension allowlist `415`, size limits `413`, zero-byte rejection `400`)
- [X] T012 [US1] Implement `backend/app/services/doc_extractor.py` extracting readable text from PDF, DOCX, TXT, MD, CSV, XLSX, and JSON files
- [X] T013 [US1] [US2] Implement `backend/app/routes/documents.py` (`POST /api/documents/upload` with SHA-256 dedup `duplicate: true` & `version` increment, `GET /api/documents` search/filter, `GET /api/documents/{id}/download`, `DELETE /api/documents/{id}` soft-delete, `GET /api/data/parts`, `GET /api/data/bom`, `GET /api/data/suppliers`) enforcing auth (`401`), `Origin` CSRF (`403`), and `folder_rbac` (`403`)
- [X] T014 [P] [US1] [US2] Write `backend/tests/test_storage_and_rbac.py` covering all 3 roles × 6 managed folders matrix, `Origin` `403`, path traversal, zero-byte, `415`/`413`, SHA-256 dedup vs `v2` increment, download streaming, soft-delete, `APP_ENV=development` fail-closed config, and mocked `GCSStorage`

---

## Phase 4: User Story 3 - BOM/Supplier Parser & Cohesive Mock POC Dataset (Priority: P1)

- [X] T015 [US3] Implement `backend/app/services/bom_parser.py` parsing BOM and Tier 1/Tier 2 supplier CSV/XLSX files atomically into `bom_items` and `suppliers` (no partial corrupt writes; clear `error_message` and `FAILED` status on invalid input) and wire into `POST /api/documents/upload`
- [X] T016 [P] [US3] Create cohesive mock POC seed pack under `backend/seed/`: `parts_catalog.json` (6 parts + CAD metadata aligned by `part_id`), `sample_bom.csv` (multi-level hierarchy for all 6 parts), `sample_suppliers.csv` (Tier 1 & Tier 2 with single-source & PPAP fields), and `sample_ecr_front_splitter.md`
- [X] T017 [US3] Implement `backend/app/services/seed_service.py` (idempotent startup seeding of 6 parts + mock dataset into local storage/DB in `APP_ENV=dev`, and callable helper for cloud seeding) and wire router + lifespan setup into `backend/app/main.py`
- [X] T018 [P] [US3] Write `backend/tests/test_bom_parser_and_api.py` covering valid CSV & XLSX parsing, malformed file rollback atomicity, seed pack integrity across all 6 parts, `/api/data/{parts,bom,suppliers}`, and `on_document_uploaded` hook invocation

---

## Phase 5: User Story 4 - Live Upload & Document Library UI (Priority: P2)

- [X] T019 [US4] Create `frontend/src/services/documentsApi.js` and update `frontend/src/services/uploadService.js` to call real `/api/documents/*` endpoints
- [X] T020 [US4] Create `frontend/src/components/DocumentLibraryTable.jsx` (searchable, filterable by folder/part/status, `.custom-table-style`, `.compact-row`, download stream, role-gated archive popconfirm)
- [X] T021 [US4] Update `frontend/src/components/EcrUploadPanel.jsx` (live multipart upload, role-scoped `folder_prefix` selector from backend `allowed_upload_folders`, multi-part/6-part selector, exact server error notifications)
- [X] T022 [US4] Update `DesignEngineerDashboard.jsx`, `EngineeringManagerDashboard.jsx`, and `ChiefEngineerDashboard.jsx` to display live `DocumentLibraryTable` (plus permitted upload panel on Role 2/3 for `reference/`/`knowledge/` only) and live KPI counts
- [X] T023 [P] [US4] Write `frontend/tests/DocumentLibraryTable.test.jsx` covering filtering, folder/part/status badges, and role-gated archive buttons (and update `frontend/tests/EcrUploadPanel.test.jsx` if needed)

---

## Phase 6: Verification & Polish

- [X] T024 Install new backend deps into `backend\.venv` via `uv`, run `pytest backend/tests -v` (confirm all `BL-001`, `BL-002`, `BL-003` tests pass including single Alembic head `0002_documents_bom_suppliers` offline SQL), `npm test`, and `npm run build`
- [X] T025 Restart backend & verify live `/api/documents`, `/api/data/parts`, `/api/data/bom`, and `/api/data/suppliers` locally in `APP_ENV=dev`; mark all tasks `[X]` in `tasks.md`
