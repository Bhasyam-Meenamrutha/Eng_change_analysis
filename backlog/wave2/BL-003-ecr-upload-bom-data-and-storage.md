# BL-003: ECR, BOM & Reference Upload with GCS Storage

| Field | Value |
|---|---|
| **Number** | BL-003 |
| **Title** | ECR, BOM & Reference Upload with GCS Storage |
| **Type** | feature |
| **Domain** | Documents & Data |
| **Wave** | 2 |
| **Depends On** | BL-001, BL-002 |

## Description

Wires the Design Engineer upload zone (`BL-001`) to real persistent storage and structured engineering data tables inside `ford_forge`. Stores uploaded files in the existing GCS bucket's managed folders (`ecr/`, `bom/`, `cad/`, `reference/`, `knowledge/`, `reports/` from `infra/product_storage.tf`) with local-disk fallback when `APP_ENV=dev`. Parses BOM and **Tier 1 / Tier 2 supplier** spreadsheets/CSVs into normalized PostgreSQL tables and extracts text from ECR/reference docs (PDF, DOCX, TXT, MD, CSV, XLSX, JSON) for downstream RAG (`BL-004`) and agents (`BL-007`–`BL-008`).

## User Story

As a Design Engineer, I want to upload ECR documents, BOM files, CAD files, and reference docs from my dashboard and track their status, so that all roles share a clean, authoritative, role-scoped source of truth stored in GCS and PostgreSQL.

## Acceptance Criteria

- Given the managed folders in `infra/product_storage.tf` (`ecr/`, `bom/`, `cad/`, `reference/`, `knowledge/`, `reports/`), when files are uploaded, then object keys strictly follow `<folder_prefix>/<doc_id>/<sanitized_filename>` with path-traversal protection and SHA-256 checksum deduplication/versioning.
- Given Terraform grants `roles/storage.objectUser` to the runtime SA on the whole bucket, when API requests hit upload/download/list routes, then backend RBAC enforces folder restrictions:
  - `ecr/`, `bom/`, `cad/` — Upload: `design_engineer`; Read: all 3 roles.
  - `reference/` — Upload: `design_engineer`, `engineering_manager`; Read: all 3 roles.
  - `knowledge/` — Upload: `engineering_manager`, `chief_engineer`; Read: all 3 roles.
  - `reports/` — Write: system (`BL-010`); Read: all 3 roles.
- Given a valid BOM or Tier 1/Tier 2 supplier CSV/XLSX upload, when parsed, then structured rows populate `bom_items` (`part_number`, `part_name`, `parent_part_number`, `level`, `material`, `quantity`, `vehicle_variants`, `tier1_supplier`, `tier2_supplier`, `revision`, `unit_cost`) and `suppliers` (`name`, `tier`, `is_single_source`, `lead_time_days`, `ppap_level`, `ppap_status`, `parts_supplied`).
- Given the 6 in-scope parts (*Air Intake Duct, Rear Spoiler, Front Splitter, Splash Shield, Front Grille, Side Skirt*), when migrations/seed run, then master `parts` rows and a cohesive **mock POC dataset** — **Tier 1 & Tier 2 suppliers**, **BOM hierarchy**, **CAD design & detail metadata** (aligned by `part_id` with `BL-005` fixtures), and **sample ECR documents** — are seeded and ready for immediate POC testing.
- Given an unsupported extension (e.g., `.exe`, `.sh`) or oversized file is submitted, when validated server-side, then upload is rejected with `415`/`413` and clear error messaging.
- Given the Design Engineer dashboard upload widget, when uploading succeeds, then the Document Library table displays live metadata, part tags, folder tag, and ingestion status (`PENDING` → `PROCESSING` → `INDEXED` / `FAILED`).

## Definition of Done

- [ ] DB: Alembic migration creating `parts` (seeded with 6 parts), `documents`, `bom_items`, and `suppliers`.
- [ ] BE: `StorageProvider` (`LocalDiskStorage` for `APP_ENV=dev`, `GCSStorage` for `APP_ENV=development`), document text/table extractor, BOM/supplier CSV/XLSX parser, and endpoints `POST /api/documents/upload`, `GET /api/documents`, `GET /api/documents/{id}/download`, `DELETE /api/documents/{id}` (soft-delete).
- [ ] FE: Wire `BL-001` upload dropzone to real API + searchable Document Library table styled with `.custom-table-style`, `.compact-row`, `.custom-tag-style`, and upload chips (`.files-div-sty`, `.doc-main-style`).
- [ ] Seed pack: Sample BOM CSV, Tier 1/Tier 2 supplier CSV, and sample ECR doc covering the 6 in-scope parts.
- [ ] Tests: Upload/download, folder RBAC enforcement, path traversal rejection, BOM/supplier parsing accuracy, and local/mocked-GCS adapter tests.

## Out of Scope

- Embedding generation & conversational chat UI — `BL-004` (Wave 2).
- OpenCASCADE STEP/GLB B-Rep processing — `BL-005` (Wave 3).

## Open Questions / Assumptions

- Max upload limit defaults to 25 MB (50 MB for CAD files); adjust via env var `MAX_UPLOAD_MB`.
- File downloads stream through authenticated backend routes initially (signed URLs optional later if `roles/iam.serviceAccountTokenCreator` is granted by CloudOps).

## Additional Notes

- Exposes clean `on_document_uploaded(document_id)` hook consumed by `BL-004` for chunking and embedding.

## Technical Requirements

**Frontend:** `frontend/src/services/documentsApi.*`, `frontend/src/components/DocumentLibraryTable.*`, updates `BL-001` `DesignEngineerDashboard`.

**Backend:** `backend/app/routes/documents.py`, `backend/app/services/storage.py`, `backend/app/services/doc_extractor.py`, `backend/app/services/bom_parser.py`, `backend/app/models/{part,document,bom,supplier}.py`, `backend/app/schemas/documents.py`.

**Database / Infra:** Alembic migration in `ford_forge`; `GCS_BUCKET` managed folders in `infra/product_storage.tf`.

## Isolation Notes

Owns storage adapters, GCS folder RBAC, `documents`, `parts`, `bom_items`, and `suppliers` tables. Cleanly unblocks `BL-004` RAG and `BL-007`/`BL-008` agents.
