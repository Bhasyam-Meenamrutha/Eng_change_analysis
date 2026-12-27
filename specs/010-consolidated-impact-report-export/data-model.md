# Data Model: Consolidated Impact Report Export (`reports/`)

No new database tables or Alembic migrations are introduced. Exported reports are immutable object-storage artifacts stored under the Terraform-managed `reports/` prefix (`infra/product_storage.tf`).

## Storage Artifact Schema

### `ExportedReportArtifact` (object stored in `LocalDiskStorage` / `GCSStorage`)

| Field / Attribute | Format / Value | Constraints / Notes |
|---|---|---|
| `object_key` | `reports/<safe_ecr_id>/v<rev>-<timestamp>.<ext>` | Prefix MUST be `reports/`; `<safe_ecr_id>` sanitized (`[A-Za-z0-9_-]`); `<timestamp>` is UTC `YYYYMMDDTHHMMSSffffffZ` (microseconds guarantee uniqueness); `<ext>` is `pdf` or `md` |
| `format` | `pdf` \| `md` | Any other value rejected with `422` |
| `content_type` | `application/pdf` \| `text/markdown; charset=utf-8` | Returned verbatim in HTTP `Content-Type` header |
| `download_filename` | `<safe_ecr_number>-v<rev>-<timestamp>.<ext>` | Sanitized attachment name, no `/`, `\`, `..`, or control chars |
| `ecr_id` | UUID string (or resolved ECR ID) | Resolved from DB via `get_ecr_or_404` |
| `revision` | Integer (`>= 1`) | Active `ecr.revision` at generation time |
| `generated_at` | UTC ISO-8601 string | Embedded in cover metadata & `X-Report-Generated-At` header |
| `requested_by` | Username string | Current authenticated user (`chief_engineer` or `engineering_manager`) |
| `byte_size` | Positive integer | Length of generated PDF or UTF-8 Markdown bytes |

## Input Read Contract (`ConsolidatedEcrPackage` from `BL-009`)

Consumes `ccb_service.build_consolidated_package(db, ecr, cad_service)` read-only:
- **Cover Metadata**: `ecr_number`, `title`, `part_id`, `part_name`, `requested_part_name`, `scope_status`, `status`, `assigned_role`, `revision`, `generated_at`, `requested_by`
- **Executive Summary**: headline `preliminary_risk_score` / `role2_risk_score`, `total_one_time_cost_usd`, `role2_recommendation` (`HOLD`/`PROCEED`), `latest_ccb_decision`, `override_triggers`
- **Section 1 — Change Request**: `scope_status`, `change_type`, `summary`, `missing_information_flags`, `recommended_ecr_updates`, `citations`
- **Section 2 — CAD/BOM & 3D Metrics**: `clash_volume_mm3`, `min_distance_mm`, `required_clearance_mm`, `severity_status`, `affected_parts`, `fix_decisions`, `data_gaps`, `citations`
- **Section 3 — Supplier (Tier 1 & Tier 2)**: `tier1_suppliers`, `tier2_suppliers`, `single_source_alerts`, `max_lead_time_days`, `ppap_summary`, `data_gaps`, `citations`
- **Section 4 — Manufacturing**: `production_lines`, `tooling_changes`, `fixture_changes`, `validation_requirements`, `cycle_time_impact`, `estimated_line_changeover_hours`, `data_gaps`, `citations` (excluded phrase stripped/blocked defensively)
- **Section 5 — Cost & Risk**: `one_time_cost_lines`, `total_one_time_cost_usd`, `unit_piece_price_delta_usd`, `risk_score`, `risk_level`, `recommendation`, `forced_hold`, `forced_hold_reasons`, `risk_breakdown`, `data_gaps`, `citations`
- **Section 6 — Updated CCB Review Comments**: `author_username`, `section_key`, `revision`, `comment`, `is_edited`, `updated_at` (**`edit_history` strictly omitted per Clarification Q2**)
- **Section 7 — Decision & Revision Audit Trail**: `audit_timeline` (revisions, workflow transitions, Manager comments, CCB decisions incl. `override_acknowledged` & `target_role`)
