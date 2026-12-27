# Phase 0 Research: Role 3 CCB Full-Document Review, Comments & Routing

## Decision 1: Comment Edit Audit Storage (`edit_history_json` vs. separate history table)
- **Decision**: Store edit history as an ordered JSON array column `edit_history_json` on `ccb_comments` alongside `is_edited`, `created_at`, and `updated_at`.
- **Rationale**: Matches the established repository pattern in `ecr_records` (`revision_history_json`, `fix_decisions_json`, `last_return_comment_json`). Keeps reads fast with a single indexed query per ECR and works identically across SQLite (`APP_ENV=dev`) and PostgreSQL 16 (`APP_ENV=development`) without complex joins. Every edit appends `{previous_comment, edited_by, edited_at}` immutably before updating `comment`, `is_edited = True`, and `updated_at`.
- **Alternatives considered**: Separate `ccb_comment_revisions` table — rejected for POC complexity because comments are strictly owned by a single ECR and only edited by `chief_engineer`.

## Decision 2: Post-Review Comment Edit Policy (Clarification Q1)
- **Decision**: Allow `chief_engineer` to add and edit comments whenever `comment.revision == ecr.revision` (including when `ecr.status` is `SUBMITTED_TO_CCB`, `ON_HOLD`, `APPROVED`, or `REJECTED`, and even after `RETURNED_*` until a rework revision increments `ecr.revision`). Reject edits with `409 Conflict` if `comment.revision != ecr.revision`.
- **Rationale**: Directly implements Clarification Q1 (Option A) and honors the user requirement *"update comments after review"* while guaranteeing prior-revision comments stay permanently immutable.
- **Alternatives considered**: Locking comments on `APPROVED`/`REJECTED` — explicitly rejected during `/speckit-clarify`.

## Decision 3: Lower-Role CCB Comment Visibility (Clarification Q2)
- **Decision**: Add `CcbCommentPublicRecord` (no `edit_history` field) to `GET /api/ecrs/{id}` (`EcrDetailResponse.ccb_comments`) so `design_engineer` and `engineering_manager` can view the current wording of all overall and section-specific CCB comments read-only, while keeping `edit_history` exclusively inside `GET /api/ccb/ecrs/{id}` (`chief_engineer` only).
- **Rationale**: Directly implements Clarification Q2 (Option A) with zero risk of leaking historical draft wording to non-CCB roles.
- **Alternatives considered**: Creating a shared endpoint with conditional serialization — rejected because keeping `/api/ccb/*` strictly `chief_engineer`-only makes RBAC auditing and automated `403` tests unambiguous.

## Decision 4: Deterministic `HOLD` / Unresolved Clash Override Detection
- **Decision**: Compute `requires_override` and `override_triggers[]` deterministically on the server inside `ccb_service.py` by inspecting:
  1. Latest Role 2 `cost_risk_agent` run for the active revision (or latest available): `output_json["recommendation"] == "HOLD"`
  2. Latest Role 1 `cad_bom_agent` run (or `cad_service.get_analysis(ecr.active_analysis_id)` fallback): any `clash_volume_mm3 > 0`
  When `decision == "APPROVE"` and `requires_override` is `True`, require both `override_acknowledged == True` and a non-empty `comment` (`422` otherwise). Persist `override_acknowledged`, `override_reason`, and `override_triggers_json` on `ccb_decisions`.
- **Rationale**: Complies with Constitution Principle IV — never relies on client flags or LLM opinions to decide whether override safeguards apply.
- **Alternatives considered**: Frontend-only checkbox check — rejected as bypassable and violates server-side governance.

## Decision 5: Reusing `workflow_service.transition_ecr` for State Transitions
- **Decision**: Map CCB decision actions directly to `EcrStatus` targets and execute them through the existing `workflow_service.transition_ecr`:
  - `APPROVE` → `APPROVED`
  - `HOLD` → `ON_HOLD` (comment required)
  - `REJECT` → `REJECTED` (comment required)
  - `SEND_BACK_TO_DESIGN_ENGINEER` → `RETURNED_TO_DESIGN_ENGINEER` (comment required)
  - `SEND_BACK_TO_MANAGER` → `RETURNED_TO_MANAGER` (comment required)
  Wrap `transition_ecr` and `CcbDecision` insertion in the same DB transaction so `ecr_records.status`, `last_return_comment_json`, `workflow_transitions`, and `ccb_decisions` stay atomic.
- **Rationale**: `ALLOWED_TRANSITIONS` in `workflow_service.py` already declares every exact `(SUBMITTED_TO_CCB|ON_HOLD) -> target` transition for `Role.CHIEF_ENGINEER`. Zero duplicate state machine logic.
- **Alternatives considered**: Separate CCB status transition table — rejected as redundant and drift-prone.

## Decision 6: CCB Dashboard Queue Filtering (Clarification Q3)
- **Decision**: `GET /api/ccb/queue?bucket=<awaiting_ccb|returned|finalized|all>` returns all pipeline ECRs filtered by bucket:
  - `awaiting_ccb` (default): `SUBMITTED_TO_CCB`, `ON_HOLD`
  - `returned`: `RETURNED_TO_DESIGN_ENGINEER`, `RETURNED_TO_MANAGER`
  - `finalized`: `APPROVED`, `REJECTED`
  - `all`: every ECR record (including `DRAFT`, `ROLE1_*`, `ROLE2_*`, `SUBMITTED_TO_MANAGER`)
  Response also includes `counts: {awaiting_ccb, returned, finalized, all}` for live KPI cards and tab badges.
- **Rationale**: Matches Clarification Q3 (Option A) and provides executive visibility with zero extra round trips.
- **Alternatives considered**: Filtering client-side only — server-side bucket param keeps the API clean and ready for `BL-010`/pagination while also returning counts.

## Decision 7: Preserving Seed Data Integrity
- **Decision**: Do not alter existing `backend/seed/*` or `seed_service.py` record counts (to avoid impacting `BL-003`/`BL-004` tests). Seeded workflow scenarios in tests create full ECR → Role 1 → Role 2 → `SUBMITTED_TO_CCB` fixtures directly via service/API helpers.
- **Rationale**: Clean isolation, deterministic tests, and zero collateral regressions.

## Decision 8: Downstream `BL-010` Export Compatibility
- **Decision**: Structure `ConsolidatedEcrPackage` cleanly with all 7 sections, `ccb_comments`, `ccb_decisions`, `latest_ccb_decision`, `requires_override`, and `override_triggers` so `BL-010` (PDF/Markdown export) can consume `ccb_service.build_consolidated_package()` directly without re-querying or duplicating aggregation logic.
- **Rationale**: Explicitly requested by `BL-009` Isolation Notes.
