# Data Model: Role 3 CCB Full-Document Review, Comments & Routing

## Database Tables (Alembic `0005_ccb_comments_and_decisions`, revises `0004_ecr_workflow_and_agents`)

### 1. `ccb_comments`

Stores Chief Engineer review comments tied to an ECR and revision, with immutable edit history.

| Column | Type | Nullable | Constraints / Notes |
|---|---|---|---|
| `id` | `String(36)` | No | Primary key (UUID string) |
| `ecr_id` | `String(36)` | No | FK → `ecr_records.id`, indexed |
| `revision` | `Integer` | No | ECR revision when comment was created |
| `section_key` | `String(40)` | No | One of `overall`, `executive_summary`, `change_request`, `cad_bom`, `supplier`, `manufacturing`, `cost_risk`, `audit_timeline` |
| `comment` | `Text` | No | Current non-empty trimmed comment wording |
| `is_edited` | `Boolean` | No | Default `false`; set `true` on first `PATCH` |
| `edit_history_json` | `JSON` | No | Default `[]`; ordered list of `{previous_comment, edited_by, edited_at}` |
| `author_username` | `String(128)` | No | Creator username (`chief_engineer`) |
| `created_at` | `DateTime(timezone=True)` | No | UTC creation timestamp |
| `updated_at` | `DateTime(timezone=True)` | No | UTC last-modified timestamp (equals `created_at` initially) |

**Indexes**:
- `ix_ccb_comments_ecr_id` (`ecr_id`)
- `ix_ccb_comments_ecr_rev` (`ecr_id`, `revision`)

**Validation Rules**:
- `comment` stripped length must be `1..4000` (`422` otherwise).
- `section_key` must match the 8 allowed keys (`422` otherwise).
- Editing (`PATCH`) is allowed only when `comment.revision == ecr.revision` (`409` otherwise).
- Every successful edit appends the pre-edit text, editor username, and UTC ISO timestamp to `edit_history_json`.

---

### 2. `ccb_decisions`

Immutable record of every formal CCB disposition.

| Column | Type | Nullable | Constraints / Notes |
|---|---|---|---|
| `id` | `String(36)` | No | Primary key (UUID string) |
| `ecr_id` | `String(36)` | No | FK → `ecr_records.id`, indexed |
| `revision` | `Integer` | No | ECR revision at decision time |
| `decision` | `String(40)` | No | `APPROVE`, `HOLD`, `REJECT`, `SEND_BACK_TO_DESIGN_ENGINEER`, `SEND_BACK_TO_MANAGER` |
| `target_role` | `String(32)` | Yes | `design_engineer` or `engineering_manager` for send-back decisions; `null` otherwise |
| `from_status` | `String(40)` | No | Status before decision (`SUBMITTED_TO_CCB` or `ON_HOLD`) |
| `to_status` | `String(40)` | No | Status after decision (`APPROVED`, `ON_HOLD`, `REJECTED`, `RETURNED_TO_DESIGN_ENGINEER`, `RETURNED_TO_MANAGER`) |
| `comment` | `Text` | Yes | Mandatory non-empty for `HOLD`, `REJECT`, both send-backs, and override `APPROVE` |
| `override_acknowledged` | `Boolean` | No | Default `false`; `true` when approving over `HOLD` or unresolved clash |
| `override_reason` | `Text` | Yes | Saved justification when `override_acknowledged` is `true` |
| `override_triggers_json` | `JSON` | No | Default `[]`; deterministic reasons (e.g., `COST_RISK_HOLD`, `UNRESOLVED_CLASH`) |
| `actor_username` | `String(128)` | No | Acting `chief_engineer` username |
| `created_at` | `DateTime(timezone=True)` | No | UTC decision timestamp |

**Indexes**:
- `ix_ccb_decisions_ecr_id` (`ecr_id`)
- `ix_ccb_decisions_ecr_rev` (`ecr_id`, `revision`)

**Validation Rules & State Transitions**:
- Allowed `from_status`: `SUBMITTED_TO_CCB` → any of the 5 decisions; `ON_HOLD` → `APPROVE`, `REJECT`, `SEND_BACK_TO_DESIGN_ENGINEER`, `SEND_BACK_TO_MANAGER` (re-issuing `HOLD` from `ON_HOLD` rejected with `409`).
- All transitions validated and logged atomically via `workflow_service.transition_ecr`.
- `APPROVE` when `requires_override == True` requires `override_acknowledged == True` and non-empty `comment` (`422` otherwise).
- Send-back decisions atomically populate `ecr_records.last_return_comment_json` and route `assigned_role` to `design_engineer` or `engineering_manager`.

---

## Read Models (Response DTOs)

### `CcbCommentPublicRecord` (exposed to Role 1 & Role 2 via `GET /api/ecrs/{id}`)
- `id`, `ecr_id`, `revision`, `section_key`, `comment`, `is_edited`, `author_username`, `created_at`, `updated_at`
- **Explicitly excludes** `edit_history` (Clarification Q2).

### `CcbCommentRecord` (exposed to Role 3 via `GET /api/ccb/ecrs/{id}`)
- All fields of `CcbCommentPublicRecord` plus:
  - `is_editable`: `bool` (`comment.revision == ecr.revision`)
  - `edit_history`: `List[{previous_comment, edited_by, edited_at}]`

### `ConsolidatedEcrPackage` (7-Section View + `BL-010` Export Contract)
- `ecr`: full `EcrDetailResponse` metadata + Role 1 & Role 2 latest agent run summaries + `revision_history` + `fix_decisions` + `manager_comments` + `workflow_transitions`
- `sections`:
  1. `executive_summary` (part, scope, status, revision, assigned_role, headline risk/cost/recommendation, latest CCB disposition)
  2. `change_request` (`latest_change_request_run.output_json` or `null`)
  3. `cad_bom` (`latest_cad_bom_run.output_json`, `active_analysis_id`, `proposed_parameters`, `fix_decisions`, `clash_summary`)
  4. `supplier` (`latest_supplier_run.output_json` or `null`)
  5. `manufacturing` (`latest_manufacturing_run.output_json` or `null`)
  6. `cost_risk` (`latest_cost_risk_run.output_json` or `null`)
  7. `audit_timeline` (merged chronological view of revisions, transitions, Manager comments, CCB decisions)
- `requires_override`: `bool`
- `override_triggers`: `List[str]` (`COST_RISK_HOLD`, `UNRESOLVED_CLASH`)
- `can_decide`: `bool` (`ecr.status in {"SUBMITTED_TO_CCB", "ON_HOLD"}`)
- `allowed_decisions`: `List[str]`
- `ccb_comments`: `List[CcbCommentRecord]` (with full `edit_history`)
- `ccb_decisions`: `List[CcbDecisionRecord]`
- `latest_ccb_decision`: `Optional[CcbDecisionRecord]`
