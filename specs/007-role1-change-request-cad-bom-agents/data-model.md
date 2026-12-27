# Data Model: BL-007 — ECR Workflow & Role 1 Agents

## Tables (`backend/alembic/versions/0004_ecr_workflow_and_agents.py`)

### 1. `ecr_records`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | `String(36)` PK | No | UUID primary key |
| `ecr_number` | `String(64)` UNIQUE | No | Human-readable code (e.g., `ECR-2026-001`) |
| `title` | `String(255)` | No | Short title |
| `description` | `Text` | No | Detailed change summary |
| `part_id` | `String(32)` FK (`parts.part_id`) | Yes | Null when `OUT_OF_SCOPE` |
| `requested_part_name` | `String(128)` | Yes | Raw part name requested in ECR |
| `scope_status` | `String(32)` | No | `PENDING`, `IN_SCOPE`, or `OUT_OF_SCOPE` |
| `status` | `String(40)` | No | One of the 12 workflow states (default `DRAFT`) |
| `revision` | `Integer` | No | Current revision integer (`1`, `2`, ...) |
| `active_document_id` | `String(36)` FK (`documents.id`) | Yes | Latest uploaded ECR document |
| `revision_history_json` | `JSON` | No | Immutable list of `{ revision, document_id, filename, summary, source, created_by, created_at }` |
| `active_analysis_id` | `String(64)` | Yes | Latest CAD engine `analysis_id` |
| `proposed_parameters_json` | `JSON` | No | Latest numeric CAD parameter overrides |
| `preliminary_risk_score` | `Integer` | Yes | Deterministic `0–100` score from CAD/BOM Agent |
| `preliminary_risk_level` | `String(16)` | Yes | `LOW`, `MEDIUM`, `HIGH`, `CRITICAL` |
| `readiness_indicator` | `String(24)` | Yes | `REVISE` or `READY_TO_SUBMIT` |
| `preliminary_risk_breakdown_json` | `JSON` | Yes | `{ clash_points, bom_points, missing_spec_points, total, rationale }` |
| `fix_decisions_json` | `JSON` | No | Append-only HITL fix decisions list |
| `last_return_comment_json` | `JSON` | Yes | `{ from_status, actor_username, actor_role, comment, created_at }` |
| `created_by` | `String(128)` | No | Creator username |
| `created_at` | `DateTime(tz)` | No | Creation timestamp |
| `updated_at` | `DateTime(tz)` | No | Last update timestamp |

Indexes: `ix_ecr_records_status`, `ix_ecr_records_part_id`, `ix_ecr_records_ecr_number` (unique).

### 2. `agent_runs`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | `String(36)` PK | No | UUID primary key |
| `ecr_id` | `String(36)` FK (`ecr_records.id`) | No | Parent ECR |
| `revision` | `Integer` | No | ECR revision evaluated |
| `pipeline_stage` | `String(16)` | No | `ROLE1` (or `ROLE2` in BL-008) |
| `agent_name` | `String(64)` | No | `change_request_agent` or `cad_bom_agent` |
| `status` | `String(16)` | No | `SUCCEEDED` or `FAILED` |
| `model_name` | `String(128)` | No | e.g. `gemini-3-flash-preview` or `local-dev-deterministic` |
| `input_snapshot_json` | `JSON` | No | Immutable input snapshot |
| `output_json` | `JSON` | Yes | Validated Pydantic output dictionary |
| `error_message` | `Text` | Yes | Failure message if `status == FAILED` |
| `latency_ms` | `Integer` | No | Execution duration in milliseconds |
| `token_usage_json` | `JSON` | No | `{ prompt_tokens, output_tokens, total_tokens }` |
| `triggered_by` | `String(128)` | No | Actor username |
| `created_at` | `DateTime(tz)` | No | Timestamp |

Indexes: `ix_agent_runs_ecr_id`, `ix_agent_runs_ecr_rev_agent`.

### 3. `workflow_transitions`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | `String(36)` PK | No | UUID primary key |
| `ecr_id` | `String(36)` FK (`ecr_records.id`) | No | Parent ECR |
| `revision` | `Integer` | No | Revision at transition time |
| `from_status` | `String(40)` | No | Previous state (or `NONE` on creation) |
| `to_status` | `String(40)` | No | New state |
| `actor_username` | `String(128)` | No | Actor username |
| `actor_role` | `String(32)` | No | Actor role |
| `comment` | `Text` | Yes | Optional or mandatory rationale comment |
| `created_at` | `DateTime(tz)` | No | Timestamp |

Index: `ix_workflow_transitions_ecr_id`.

## State Machine Transition Matrix

```
DRAFT -> ROLE1_RUNNING [design_engineer]
ROLE1_RUNNING -> ROLE1_READY [design_engineer]
ROLE1_RUNNING -> DRAFT | RETURNED_TO_DESIGN_ENGINEER [design_engineer] (rollback on failure)
ROLE1_READY -> ROLE1_RUNNING [design_engineer]
ROLE1_READY -> SUBMITTED_TO_MANAGER [design_engineer]
RETURNED_TO_DESIGN_ENGINEER -> ROLE1_RUNNING [design_engineer]
SUBMITTED_TO_MANAGER -> ROLE2_RUNNING [engineering_manager]
SUBMITTED_TO_MANAGER -> RETURNED_TO_DESIGN_ENGINEER [engineering_manager] (comment required)
ROLE2_RUNNING -> ROLE2_READY [engineering_manager]
ROLE2_RUNNING -> SUBMITTED_TO_MANAGER | RETURNED_TO_MANAGER [engineering_manager] (rollback on failure)
ROLE2_READY -> ROLE2_RUNNING [engineering_manager]
ROLE2_READY -> RETURNED_TO_DESIGN_ENGINEER [engineering_manager] (comment required)
ROLE2_READY -> SUBMITTED_TO_CCB [engineering_manager]
RETURNED_TO_MANAGER -> ROLE2_RUNNING [engineering_manager]
RETURNED_TO_MANAGER -> RETURNED_TO_DESIGN_ENGINEER [engineering_manager] (comment required)
SUBMITTED_TO_CCB -> APPROVED | ON_HOLD | REJECTED [chief_engineer]
SUBMITTED_TO_CCB -> RETURNED_TO_DESIGN_ENGINEER | RETURNED_TO_MANAGER [chief_engineer] (comment required)
ON_HOLD -> APPROVED | REJECTED | RETURNED_TO_DESIGN_ENGINEER | RETURNED_TO_MANAGER [chief_engineer]
```
