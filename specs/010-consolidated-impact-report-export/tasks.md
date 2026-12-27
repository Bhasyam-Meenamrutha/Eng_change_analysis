# Tasks: Consolidated Impact Report Export (`reports/`)

**Input**: Design documents from `specs/010-consolidated-impact-report-export/`
**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/openapi.yaml](contracts/openapi.yaml), [quickstart.md](quickstart.md)

**Tests**: Required by Constitution Principle V and `BL-010` Definition of Done (PDF binary/header/`pypdf` text extraction, Markdown section completeness, `reports/` path prefix, non-overwrite check, latest download + `404`, bad format `422`, RBAC `401`/`403`, Origin `403`, Q2 `edit_history` omission, excluded-phrase negative assertion, and frontend export button tests).

**Organization**: Grouped by user story (`US1`–`US3`) with explicit `data-model.md` citations for constrained fields.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Maps to user stories in `spec.md` (`US1`, `US2`, `US3`)

---

## Phase 1: Setup (Dependency Installation)

**Purpose**: Install pure-Python PDF library with zero OS/browser binaries.

- [X] T001 Add `reportlab>=4.2.0,<5.0.0` to `backend/requirements.txt` and install it into `backend\.venv` using `uv`

---

## Phase 2: Foundational (Storage Adapter Extension)

**Purpose**: Enable safe prefix listing under `reports/` without DB migrations or polluting the Document Library / RAG index.

- [X] T002 Add `list_keys(prefix: str) -> List[str]` to `StorageProvider`, `LocalDiskStorage`, and `GCSStorage` in `backend/app/services/storage.py` (rejecting traversal segments and staying strictly under storage root)

**Checkpoint**: Storage adapter supports listing immutable versioned `reports/<ecr_id>/` artifacts in both local and GCS modes.

---

## Phase 3: User Story 1 - Generate Versioned Consolidated Impact Reports (Priority: P1) 🎯 MVP

**Goal**: Deterministically render complete PDF and Markdown impact reports from `BL-009`'s `ConsolidatedEcrPackage` and store unique versioned artifacts under `reports/`.

**Independent Test**: Generate PDF and Markdown twice for a reviewed ECR and confirm 4 distinct non-overwritten files under `reports/<safe_ecr_id>/` containing verbatim clash/cost numbers, updated CCB comments (without `edit_history`), and zero occurrences of `"Coordinate with relevant department owners."`.

### Implementation for User Story 1

- [X] T003 [US1] Create `backend/app/services/report_generator.py` implementing `generate_and_store_report(package, storage, requested_by, report_format)` with deterministic Markdown (`render_markdown_report`) and ReportLab PDF (`render_pdf_report`) renderers, covering every section cited in `data-model.md` (`ExportedReportArtifact.object_key`, `ExportedReportArtifact.format`, `ExportedReportArtifact.content_type`, `ExportedReportArtifact.download_filename`, `ExportedReportArtifact.revision`, `ExportedReportArtifact.generated_at`, `ExportedReportArtifact.requested_by`, `ExportedReportArtifact.byte_size`), verbatim numeric fidelity, Q2 `edit_history` omission, graceful missing-section notices, defensive excluded-phrase guard, and microsecond UTC non-overwrite keys under `reports/`
- [X] T004 [US1] Add `POST /api/ccb/ecrs/{ecr_id}/report` endpoint (`format=pdf|md` query validation returning `422` otherwise, `validate_request_origin`, `require_roles(Role.CHIEF_ENGINEER, Role.ENGINEERING_MANAGER)` per Q1) to `backend/app/routes/ccb.py`, returning streamed bytes with `Content-Type`, sanitized `Content-Disposition`, `X-Report-Object-Key`, `X-Report-Revision`, `X-Report-Generated-At`, and `X-Content-Type-Options: nosniff`

**Checkpoint**: Generating PDF/MD reports persists immutable artifacts under `reports/` matching `BL-009` verbatim.

---

## Phase 4: User Story 2 - Download Latest Exported Report Safely (Priority: P1)

**Goal**: Retrieve the newest archived report for an ECR & format, and provide one-click **Export PDF** / **Export Markdown** (and Download Latest) buttons across CCB and Engineering Manager views.

**Independent Test**: Call `GET /api/ccb/ecrs/{id}/report/latest?format=pdf|md` before export (`404`) and after two exports (returns newest stored key); click Export PDF / Export Markdown in the UI and verify blob download triggers cleanly.

### Implementation for User Story 2

- [X] T005 [US2] Add `get_latest_report(storage, ecr_id, ecr_number, report_format)` to `backend/app/services/report_generator.py` using `storage.list_keys(f"reports/{safe_ecr_id}/")` sorted lexicographically to pick the newest matching `.pdf` / `.md` artifact (`404` when absent)
- [X] T006 [US2] Add `GET /api/ccb/ecrs/{ecr_id}/report/latest` endpoint (`format=pdf|md`, `require_roles(Role.CHIEF_ENGINEER, Role.ENGINEERING_MANAGER)`, safe `Content-Disposition` & `X-Report-Object-Key`) to `backend/app/routes/ccb.py`
- [X] T007 [P] [US2] Add `exportReport(ecrId, format)` and `downloadLatestReport(ecrId, format)` (authenticated blob fetch + safe filename extraction + browser download helper) to `frontend/src/services/ccbApi.js`
- [X] T008 [P] [US2] Create reusable `frontend/src/components/ReportExportButtons.jsx` offering **Export PDF**, **Export Markdown**, and **Download Latest** controls with loading states and AntD custom notifications
- [X] T009 [US2] Wire `ReportExportButtons` into `frontend/src/pages/Role3EcrDetailPage.jsx`, `frontend/src/pages/Role2EcrDetailPage.jsx` (per Q1), and compact row export icons in `frontend/src/pages/ChiefEngineerDashboard.jsx`

**Checkpoint**: Authorized users can generate and download latest PDF/MD reports directly from CCB and Manager views.

---

## Phase 5: User Story 3 - Security, Determinism & Environment Portability Tests (Priority: P2)

**Goal**: Prove RBAC, Origin validation, missing-data resilience, verbatim figures, non-overwrite history, Q2 `edit_history` omission, and excluded-phrase ban via automated tests.

- [X] T010 [P] [US3] Create `backend/tests/test_report_export.py` covering: PDF `%PDF-` header & `pypdf` extracted text, Markdown all-section completeness, verbatim clash/clearance/risk/cost totals, `reports/` prefix & non-overwrite across back-to-back exports, `GET .../report/latest` (`404` before export, newest key after multiple exports), missing-agent graceful notices, `422` unsupported format, `401` unauthenticated, `403` `design_engineer` denied, `403` invalid `Origin`, `chief_engineer` + `engineering_manager` allowed, Q2 `edit_history` wording omitted while current wording & `Edited` timestamp included, and case-insensitive excluded-phrase ban in BOTH Markdown and extracted PDF text (including when injected into a test payload)
- [X] T011 [P] [US3] Create `frontend/tests/ReportExport.test.jsx` covering `ReportExportButtons` Export PDF / Export Markdown / Download Latest triggers, loading state handling, and presence on Manager/CCB flows

---

## Phase 6: Polish & Quickstart Validation

**Purpose**: Confirm zero regressions across the entire application and close out `BL-010`.

- [X] T012 Run full backend `pytest` suite (`backend/tests`), frontend `npm test -- --run`, and `npm run build` per `specs/010-consolidated-impact-report-export/quickstart.md`
- [X] T013 Update `specs/010-consolidated-impact-report-export/checklists/requirements.md` final outcome verification checkbox once all tests pass

---

## Dependencies & Execution Order

- **Phase 1 (T001)** → **Phase 2 (T002)** → **Phase 3 (US1: T003–T004)** → **Phase 4 (US2: T005–T009)** → **Phase 5 (US3: T010–T011)** → **Phase 6 (T012–T013)**
- Parallel opportunities: `T007`/`T008` alongside `T005`/`T006`; `T010`/`T011` in parallel.

## Implementation Strategy

- **MVP First**: Complete Phases 1–3 (`T001`–`T004`) to generate and store valid PDF/MD reports under `reports/`.
- **Full `BL-010` Slice**: Complete Phases 4–6 (`T005`–`T013`) for latest download, UI controls in CCB & Manager views, and full automated verification.
