# Feature Specification: ECR, BOM & Reference Upload with Managed Storage (BL-003)

**Feature Branch**: `003-ecr-upload-bom-storage`

**Created**: 2026-12-27

**Status**: Draft

**Input**: User description: "Implement BL-003: ECR, BOM & Reference Upload with GCS Storage"

## Clarifications

### Session 2026-12-27

- Q: Which database should `APP_ENV=dev` use locally when Cloud SQL is not connected? → A: Option A — Controlled solely by `APP_ENV`: `APP_ENV=dev` runs 100% locally (local disk storage + local SQLite `backend/local_dev.db` when no explicit `DATABASE_URL`/`DB_HOST` is set; zero GCP/Terraform/CI needed), while `APP_ENV=development` runs strictly against Terraform/CI-provisioned Cloud SQL PostgreSQL 16 (`ford_forge`) and GCS (`GCS_BUCKET`), failing closed if missing.
- Q: What should happen if someone uploads the exact same file content (identical SHA-256) into the same managed folder? → A: Option A — Return the existing active document with `duplicate: true` (no redundant copy); different content with the same filename creates a new version (`v2`, `v3`...).
- Q: Who should be allowed to archive (soft-delete) a document from the Document Library? → A: Option A — Same role(s) allowed to upload to that folder (`reports/` cannot be manually deleted).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Upload, Store & Manage Engineering Documents (Priority: P1)

As a Design Engineer (or permitted Engineering Manager / Chief Engineer for allowed folders), I want to upload ECR documents, BOM spreadsheets, CAD files, and reference/knowledge files into organized folders, browse them in a searchable Document Library, download them securely, and archive outdated files so that all roles share a single, reliable source of truth.

**Why this priority**: Persistent document management replaces Wave 1's local-only preview receipts and unlocks downstream RAG chat (`BL-004`) and AI agent analysis (`BL-007`–`BL-008`).

**Independent Test**: Sign in as `design_engineer`, upload a valid ECR document and BOM CSV for an in-scope part, refresh the page, verify the files persist in the Document Library with accurate folder/part tags and ingestion status, download a file back intact, and confirm unauthorized uploads or unsafe files are blocked cleanly.

**Acceptance Scenarios**:

1. **Given** an authenticated `design_engineer` uploads a valid document to `ecr/`, `bom/`, `cad/`, or `reference/`, **When** accepted, **Then** the file is stored under a sanitized, folder-scoped path (`<folder_prefix>/<doc_id>/<sanitized_filename>`), its SHA-256 fingerprint and metadata are persisted, and it immediately appears in the Document Library.
2. **Given** a file with the exact same content fingerprint (SHA-256) is uploaded again into the same folder, **When** processed, **Then** the system handles deduplication/versioning cleanly (incrementing revision or linking the existing version rather than silently creating confusing duplicates).
3. **Given** any authenticated user requests a list or download of documents they are permitted to read, **When** retrieved, **Then** results can be filtered by folder, target part (from the 6 in-scope parts), status, and filename search, and downloads stream intact with safe download headers.
4. **Given** an unsupported file type (e.g., `.exe`, `.sh`) or an oversized file (>25 MB for documents, >50 MB for CAD files) is submitted, **When** validated server-side, **Then** upload is rejected with clear messaging (`415` for unsupported type, `413` for oversized).
5. **Given** a filename contains path-traversal characters (e.g., `../`, backslashes, or null bytes), **When** processed, **Then** the path is safely rejected or sanitized so storage stays strictly confined within the intended managed folder.
6. **Given** an authorized user removes a document from the library, **When** deleted, **Then** it is soft-deleted (archived from default active listings while retaining historical audit metadata).

---

### User Story 2 - Strict Role-Based Managed Folder Access (Priority: P1)

As a platform security owner, I want every document upload, read, and archive action strictly enforced by role per managed folder because the underlying cloud storage identity has broad bucket access.

**Why this priority**: Enforcing folder-level permissions in the application prevents unauthorized users from altering engineering sources of truth or archived reports.

**Independent Test**: Test upload and archive operations across all three roles (`design_engineer`, `engineering_manager`, `chief_engineer`) for every managed folder (`ecr/`, `bom/`, `cad/`, `reference/`, `knowledge/`, `reports/`) and verify exact allowed/denied responses.

**Acceptance Scenarios**:

1. **Given** a `design_engineer`, **When** uploading to `ecr/`, `bom/`, `cad/`, or `reference/`, **Then** upload succeeds; **When** attempting to upload to `knowledge/` or `reports/`, **Then** access is denied (`403`).
2. **Given** an `engineering_manager`, **When** uploading to `reference/` or `knowledge/`, **Then** upload succeeds; **When** attempting to upload to `ecr/`, `bom/`, `cad/`, or `reports/`, **Then** access is denied (`403`).
3. **Given** a `chief_engineer`, **When** uploading to `knowledge/`, **Then** upload succeeds; **When** attempting to upload to `ecr/`, `bom/`, `cad/`, `reference/`, or `reports/`, **Then** access is denied (`403`).
4. **Given** any of the three authenticated roles, **When** listing or downloading active documents across the six managed folders, **Then** read access succeeds for authorized items, while unauthenticated callers are denied (`401`).
5. **Given** any mutating request arrives from a disallowed request origin in cloud mode, **When** checked, **Then** it is denied (`403`).

---

### User Story 3 - BOM & Tier 1/2 Supplier Ingestion + Cohesive Mock Dataset (Priority: P1)

As an engineering reviewer or downstream agent, I want uploaded BOM and Tier 1/Tier 2 supplier spreadsheets parsed automatically into structured records — and a cohesive seeded mock dataset covering all 6 in-scope parts available immediately — so that part hierarchies, material specs, costs, and supplier dependencies are immediately queryable.

**Why this priority**: Accurate structured BOM and supplier data powers both the RAG Q&A chat (`BL-004`) and all five AI agents (`BL-007`–`BL-008`).

**Independent Test**: Upload a sample BOM CSV/XLSX and supplier CSV/XLSX, verify normalized BOM hierarchy and Tier 1/Tier 2 supplier rows are persisted accurately (and bad rows surface readable warnings instead of silent crashes); confirm the seeded dataset covers all 6 in-scope parts consistently.

**Acceptance Scenarios**:

1. **Given** a valid BOM CSV or XLSX upload containing part numbers, parent references, hierarchy levels, materials, quantities, vehicle variants, Tier 1/Tier 2 suppliers, revisions, and unit costs, **When** processed, **Then** normalized BOM records are stored and linked back to their source document.
2. **Given** a valid supplier CSV or XLSX upload containing supplier names, tier (`1` or `2`), single-source flags, lead times, PPAP level/status, and supplied parts, **When** processed, **Then** normalized supplier records are stored and linked back to their source document.
3. **Given** the system is seeded for POC testing, **When** queried, **Then** all 6 in-scope parts (*Air Intake Duct, Rear Spoiler, Front Splitter, Splash Shield, Front Grille, Side Skirt*) exist along with cohesive mock Tier 1 & Tier 2 suppliers, BOM hierarchy rows, CAD detail metadata aligned by `part_id`, and sample ECR documents.
4. **Given** a malformed spreadsheet (missing required columns or invalid numeric values), **When** processed, **Then** the document records a clear failure status and readable error message without crashing the application or leaving partial corrupt rows.
5. **Given** a document is successfully persisted and extracted (PDF, DOCX, TXT, MD, CSV, XLSX, JSON), **When** ingestion completes, **Then** an extensible notification hook fires so Wave 2 RAG indexing (`BL-004`) can attach seamlessly without changing upload logic.

---

### User Story 4 - Live Design Engineer Document Library UI (Priority: P2)

As a Design Engineer, I want my dashboard's upload dropzone wired directly to persistent storage alongside a searchable, filterable Document Library table so that I can see live upload progress, folder/part tags, ingestion statuses, downloads, and archive actions without refreshing manually.

**Why this priority**: Turns Wave 1's upload preview panel into a real, usable end-to-end feature.

**Independent Test**: Sign in as `design_engineer`, upload a file via drag-and-drop, confirm it appears immediately in the live Document Library table with status badges, filter by part and folder, search by filename, download it, and soft-delete it.

**Acceptance Scenarios**:

1. **Given** `design_engineer` uploads a file through the dashboard upload panel, **When** upload completes, **Then** the Document Library table refreshes automatically showing filename, folder badge, target part tag(s), file size, version, uploader, ingestion status (`PENDING`, `PROCESSING`, `INDEXED`, `FAILED`), and actions.
2. **Given** a user searches by filename or filters by folder/part/status, **When** applied, **Then** the table updates cleanly to show matching documents.
3. **Given** an upload fails server validation (e.g., unsupported type, oversized, forbidden folder), **When** rejected, **Then** a styled error notification displays the exact server reason cleanly.
4. **Given** `engineering_manager` or `chief_engineer` views the Document Library (read-only or restricted to their permitted upload folders), **When** loaded, **Then** upload controls reflect only the folders their role is permitted to write to.

---

### Edge Cases

- Uploading a zero-byte file returns a clear validation error (`400`/`422`).
- Filenames containing spaces, Unicode characters, or repeated dots are sanitized safely while preserving the valid file extension.
- Re-uploading an identical file into the same folder does not duplicate active records unexpectedly (either increments version cleanly or records deduplicated version metadata).
- Uploading a BOM/supplier file referencing a part outside the 6 in-scope parts flags a warning or rejects cleanly without corrupting valid in-scope records.
- Database unavailability in local `dev` testing vs cloud `development` mode surfaces a clear error message without leaking connection strings or passwords.
- Concurrent uploads with identical filenames do not collide in storage because each stored object key includes a unique document identifier prefix.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST support persistent document storage across the six managed folders (`ecr/`, `bom/`, `cad/`, `reference/`, `knowledge/`, `reports/`) and persistent structured database storage switched solely by `APP_ENV`: `APP_ENV=dev` uses local disk + local SQLite (`backend/local_dev.db`, unless `DATABASE_URL` overrides) with zero GCP dependency; `APP_ENV=development` strictly requires Cloud SQL PostgreSQL 16 (`ford_forge`) and GCS (`GCS_BUCKET`) matching Terraform/CI, failing closed if missing.
- **FR-002**: System MUST strictly construct sanitized object keys (`<folder_prefix>/<doc_id>/<sanitized_filename>`), reject path-traversal attempts, reject empty files, enforce extension allowlists, and enforce configurable size limits (default 25 MB documents, 50 MB CAD files, returning `413`/`415`).
- **FR-003**: System MUST enforce role-based permissions per managed folder on every upload, read, and delete operation (`401` unauthenticated, `403` forbidden role/folder/origin).
- **FR-004**: System MUST compute and persist a content checksum (SHA-256) and version number for every uploaded document: identical content in the same folder returns the existing active document with `duplicate: true`, while modified content with the same filename increments `version` (`v2`, `v3`...).
- **FR-005**: System MUST support soft-deleting (archiving) active documents without destroying audit metadata, restricted to the same role(s) permitted to upload to that folder (`reports/` cannot be manually deleted).
- **FR-006**: System MUST parse BOM and Tier 1/Tier 2 supplier spreadsheets (CSV/XLSX) atomically into normalized records linked to the source document, reporting clear validation failures for malformed inputs.
- **FR-007**: System MUST extract readable text/table content from supported document formats (PDF, DOCX, TXT, MD, CSV, XLSX, JSON) and invoke a clean post-upload hook ready for RAG indexing (`BL-004`).
- **FR-008**: System MUST maintain canonical master records for the 6 in-scope automotive parts (*Air Intake Duct, Rear Spoiler, Front Splitter, Splash Shield, Front Grille, Side Skirt*) and include a cohesive mock POC seed dataset covering Tier 1 & Tier 2 suppliers, BOM hierarchy, CAD design & detail metadata aligned by `part_id`, and sample ECR documents.
- **FR-009**: System MUST expose authenticated operations to upload, list/filter/search, inspect structured BOM/supplier summary counts, download (streaming through authenticated endpoints), and archive documents.
- **FR-010**: System MUST connect the Design Engineer dashboard upload panel to live persistence and display a searchable, filterable Document Library table styled with the project's established design system.
- **FR-011**: System MUST limit document tag selectors strictly to the 6 in-scope parts (plus optional multi-part / "All 6 Parts" for shared BOM/supplier files).

### Key Entities *(include if feature involves data)*

- **Part**: Canonical automotive part record limited strictly to the 6 in-scope parts (`part_id`, `part_name`, `category`, `baseline_revision`, `cad_metadata`).
- **Document**: Uploaded file record (`id`, `filename`, `sanitized_filename`, `folder_prefix`, `part_tags`, `content_type`, `size_bytes`, `sha256`, `storage_uri`, `uploaded_by`, `allowed_roles`, `ingestion_status`, `error_message`, `version`, `is_deleted`, `extracted_text`, `created_at`, `updated_at`).
- **BomItem**: Normalized Bill of Materials row (`id`, `part_number`, `part_name`, `parent_part_number`, `part_id`, `level`, `material`, `quantity`, `vehicle_variants`, `tier1_supplier`, `tier2_supplier`, `revision`, `unit_cost`, `source_document_id`).
- **Supplier**: Tier 1 or Tier 2 supplier record (`id`, `name`, `tier`, `is_single_source`, `lead_time_days`, `ppap_level`, `ppap_status`, `parts_supplied`, `location`, `risk_notes`, `source_document_id`).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of authorized uploads persist across page refreshes and server restarts (in both local disk mode and cloud storage mode).
- **SC-002**: 100% of unauthorized folder upload attempts, unauthenticated calls, and disallowed origins are rejected (`401`/`403`).
- **SC-003**: 100% of path-traversal, unsupported-extension, zero-byte, and oversized upload attempts are rejected cleanly without writing stray files.
- **SC-004**: Uploading the provided mock BOM CSV and Tier 1/Tier 2 supplier CSV populates accurate counts covering all 6 in-scope parts with zero parsing errors or partial corrupt writes.
- **SC-005**: Users can search, filter (by folder/part/status), download, and archive documents from the live Document Library table in under 2 seconds locally.

## Assumptions

- **Local Database Fallback for `APP_ENV=dev`**: In `APP_ENV=dev`, if PostgreSQL isn't running locally, `DATABASE_URL` can point to a local SQLite file (e.g., `sqlite:///./backend/local_dev.db`) using portable column types (`JSON` instead of Postgres-only `ARRAY`), while `APP_ENV=development` uses Cloud SQL PostgreSQL 16 (`ford_forge`) seamlessly.
- **Download Delivery**: Files stream through authenticated backend endpoints in `BL-003`; short-lived signed URLs can be added later once CloudOps confirms `roles/iam.serviceAccountTokenCreator`.
- **Upload Limits**: Defaults to 25 MB for documents and 50 MB for CAD files, configurable via `MAX_UPLOAD_MB` / `MAX_CAD_UPLOAD_MB`.
- **Initial Ingestion Status**: Without `BL-004` embedding wired yet, successfully parsed/extracted uploads transition `PENDING` → `PROCESSING` → `INDEXED` (or remain ready for `BL-004` chunk embedding via the post-upload hook — confirm in `/speckit-clarify`).
- **Seed Data Ownership**: All mock BOM, Tier 1/2 supplier, CAD metadata, and sample ECR files live in `backend/seed/` so developers and tests share identical deterministic fixtures aligned by `part_id` (`PART-AID-001`–`PART-SSK-006`).
