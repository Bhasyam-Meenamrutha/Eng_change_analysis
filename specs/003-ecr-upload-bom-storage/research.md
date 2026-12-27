# Phase 0 Research & Decisions: BL-003

## 1. Single `APP_ENV` Switch for Local vs Terraform/CI Cloud
- **Decision**:
  - `APP_ENV=dev`: If neither `DATABASE_URL` nor `DB_HOST` is provided, `build_database_url()` automatically uses `sqlite:///backend/local_dev.db` (and `main.py` runs `Base.metadata.create_all` + idempotent seed for instant zero-setup local testing). Object storage uses `LocalDiskStorage` under `backend/local_storage/`.
  - `APP_ENV=development`: Strictly requires `DB_HOST`/`DB_NAME`/`DB_USER`/`DB_PASSWORD` (or explicit `DATABASE_URL`) pointing at Cloud SQL PostgreSQL 16 (`ford_forge`) and `GCS_BUCKET` pointing at GCS. Missing any required variable fails startup immediately — zero silent fallback to SQLite or local disk.
- **Rationale**: Satisfies the user's explicit single-variable rule — flipping `APP_ENV` switches the entire app from standalone local mode to full Terraform/CI GCP mode without editing code or Terraform.
- **Alternatives considered**: Separate `USE_SQLITE` / `USE_GCS` flags (rejected — extra knobs risk mismatched environments).

## 2. Portable SQLAlchemy Types Across SQLite & PostgreSQL 16
- **Decision**: Use standard SQLAlchemy types (`String`, `Integer`, `Float`, `Boolean`, `Text`, `JSON`, `DateTime(timezone=True)`) in `models/` and `0002_documents_bom_suppliers.py`.
- **Rationale**: Identical schema runs seamlessly on both local SQLite (`APP_ENV=dev`) and Cloud SQL PostgreSQL 16 (`APP_ENV=development`).
- **Alternatives considered**: Postgres-only `ARRAY` / `JSONB` (rejected — breaks local SQLite fallback).

## 3. Managed Folder RBAC Matrix (Exact Match to `BL-003`)
- **Decision**: Centralize permissions in `backend/app/services/folder_rbac.py`:
  - `ecr/`: Upload/Archive = `{design_engineer}`, Read = all 3 roles
  - `bom/`: Upload/Archive = `{design_engineer}`, Read = all 3 roles
  - `cad/`: Upload/Archive = `{design_engineer}`, Read = all 3 roles
  - `reference/`: Upload/Archive = `{design_engineer, engineering_manager}`, Read = all 3 roles
  - `knowledge/`: Upload/Archive = `{engineering_manager, chief_engineer}`, Read = all 3 roles
  - `reports/`: Upload/Archive = `set()` (system write only in `BL-010`; manual delete blocked), Read = all 3 roles
- **Rationale**: Terraform grants `roles/storage.objectUser` on the whole bucket, so backend enforcement is mandatory per Constitution Principle II.

## 4. Deduplication & Versioning Rule
- **Decision**: Compute SHA-256 over uploaded bytes before persisting:
  - If an active (`is_deleted=False`) document exists in the same `folder_prefix` with the same `sha256`, return `200` with that existing document plus `duplicate: true` (no redundant blob write).
  - Otherwise, query max `version` for `(folder_prefix, sanitized_filename)` and store a new row + blob at `<folder_prefix>/<doc_id>/<sanitized_filename>` with `version = max + 1` (starting at `1`).
- **Rationale**: Cleanly prevents duplicate storage while preserving full revision history for modified files.

## 5. Filename Sanitization & Path-Traversal Prevention
- **Decision**: Reject filenames containing `\x00`, `..`, `/`, or `\` outright (`400 Bad Request`), strip unsafe characters to `[A-Za-z0-9._-]`, verify resolved local path stays inside `local_storage_root`, and validate extension against allowlist (`415`) and size against `MAX_UPLOAD_MB` / `MAX_CAD_UPLOAD_MB` (`413`).
- **Rationale**: Defense-in-depth against traversal attacks on both local disk and GCS object keys.

## 6. Atomic BOM & Supplier Spreadsheet Parsing
- **Decision**: Parse CSV (stdlib `csv`) and XLSX (`openpyxl`) into validated Python dicts **before** touching the database session; if any required column or numeric field is invalid, record `ingestion_status=FAILED` with readable `error_message` and commit zero partial `bom_items`/`suppliers` rows.
- **Rationale**: Guarantees no corrupt partial BOM/supplier data enters downstream RAG or agents.
