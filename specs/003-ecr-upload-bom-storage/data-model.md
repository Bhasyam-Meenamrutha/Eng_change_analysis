# Data Model: BL-003 (Documents, Parts, BOM & Suppliers)

All tables use portable SQLAlchemy types (SQLite in `APP_ENV=dev`, Cloud SQL PostgreSQL 16 `ford_forge` in `APP_ENV=development`).

## 1. `parts`

| Field | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `part_id` | `String(32)` | PK | One of `PART-AID-001`..`PART-SSK-006` |
| `part_name` | `String(120)` | NOT NULL, UNIQUE | Canonical 6 part names |
| `category` | `String(64)` | NOT NULL | e.g., `Aero / Exterior`, `Intake / Ducting` |
| `baseline_revision` | `String(32)` | NOT NULL | e.g., `Rev A` |
| `cad_metadata` | `JSON` | NOT NULL | Dimensions, nominal clearance, mass, adjacent `part_ids` |

## 2. `documents`

| Field | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `String(36)` | PK | UUIDv4 |
| `filename` | `String(255)` | NOT NULL | Original display name |
| `sanitized_filename` | `String(255)` | NOT NULL | `[A-Za-z0-9._-]+` |
| `folder_prefix` | `String(32)` | NOT NULL, indexed | Enum: `ecr`, `bom`, `cad`, `reference`, `knowledge`, `reports` |
| `part_tags` | `JSON` | NOT NULL | List of `part_id`s (subset of 6 parts) or `["ALL"]` |
| `content_type` | `String(128)` | NOT NULL | Validated MIME type |
| `size_bytes` | `Integer` | NOT NULL, `> 0` | Enforced against 25 MB / 50 MB limits |
| `sha256` | `String(64)` | NOT NULL, indexed | Lowercase hex content digest |
| `storage_uri` | `String(512)` | NOT NULL | `local://...` or `gs://<bucket>/<folder>/<id>/<name>` |
| `object_key` | `String(512)` | NOT NULL, UNIQUE | `<folder_prefix>/<id>/<sanitized_filename>` |
| `uploaded_by` | `String(128)` | NOT NULL | Authenticated username |
| `allowed_roles` | `JSON` | NOT NULL | Default all 3 roles (`BL-004` ACL filter) |
| `ingestion_status` | `String(24)` | NOT NULL, indexed | `PENDING` \| `PROCESSING` \| `INDEXED` \| `FAILED` |
| `error_message` | `Text` | NULL | Populated when `FAILED` |
| `version` | `Integer` | NOT NULL, default `1` | Increments per `(folder_prefix, sanitized_filename)` |
| `is_deleted` | `Boolean` | NOT NULL, default `False` | Soft-delete flag |
| `extracted_text` | `Text` | NULL | Reusable text/table extract for `BL-004` RAG |
| `created_at` | `DateTime(tz)` | NOT NULL | UTC |
| `updated_at` | `DateTime(tz)` | NOT NULL | UTC |

## 3. `bom_items`

| Field | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `Integer` | PK autoincrement | |
| `part_number` | `String(64)` | NOT NULL, indexed | e.g., `FSP-ASSY-100` |
| `part_name` | `String(160)` | NOT NULL | Component name |
| `parent_part_number` | `String(64)` | NULL | Root items have `NULL` |
| `part_id` | `String(32)` | FK → `parts.part_id`, NULL | Mapped to one of the 6 parts when applicable |
| `level` | `Integer` | NOT NULL | Hierarchy depth (`0`, `1`, `2`...) |
| `material` | `String(120)` | NOT NULL | Material spec |
| `quantity` | `Float` | NOT NULL, `> 0` | Quantity per assembly |
| `vehicle_variants` | `JSON` | NOT NULL | List of variant labels |
| `tier1_supplier` | `String(160)` | NULL | Tier 1 supplier name |
| `tier2_supplier` | `String(160)` | NULL | Tier 2 supplier name |
| `revision` | `String(32)` | NOT NULL | Revision label |
| `unit_cost` | `Float` | NOT NULL, `>= 0` | USD |
| `source_document_id` | `String(36)` | FK → `documents.id`, NULL | Null/seed doc link |

## 4. `suppliers`

| Field | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `Integer` | PK autoincrement | |
| `name` | `String(160)` | NOT NULL, indexed | Supplier name |
| `tier` | `Integer` | NOT NULL | `1` or `2` |
| `is_single_source` | `Boolean` | NOT NULL, default `False` | Single-source risk flag |
| `lead_time_days` | `Integer` | NOT NULL, `>= 0` | Standard lead time |
| `ppap_level` | `String(32)` | NULL | e.g., `Level 3` |
| `ppap_status` | `String(40)` | NOT NULL | e.g., `APPROVED`, `PENDING`, `IN_REVIEW` |
| `parts_supplied` | `JSON` | NOT NULL | List of `part_id` / `part_number` strings |
| `location` | `String(160)` | NULL | Facility location |
| `risk_notes` | `Text` | NULL | Notes for Supplier Agent |
| `source_document_id` | `String(36)` | FK → `documents.id`, NULL | |
