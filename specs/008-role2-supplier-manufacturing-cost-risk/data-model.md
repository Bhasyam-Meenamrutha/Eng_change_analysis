# Data Model: Role 2 Pipeline (BL-008)

Reuses existing tables from `0004_ecr_workflow_and_agents.py` without schema changes.

## Reused Tables

- **`ecr_records`**: Source of truth for `status`, `revision`, `part_id`, `scope_status`, `active_analysis_id`, `last_return_comment_json`, and workflow history.
- **`agent_runs`**: Stores immutable Role 2 runs with `pipeline_stage = "ROLE2"` and:
  - `agent_name = "supplier_agent"` -> `SupplierOutput`
  - `agent_name = "manufacturing_agent"` -> `ManufacturingOutput`
  - `agent_name = "cost_risk_agent"` -> `CostRiskOutput`
- **`workflow_transitions`**: Stores:
  - State transitions (`SUBMITTED_TO_MANAGER -> ROLE2_RUNNING -> ROLE2_READY`, `RETURNED_TO_MANAGER -> ROLE2_RUNNING -> ROLE2_READY`, `ROLE2_READY -> SUBMITTED_TO_CCB`, `* -> RETURNED_TO_DESIGN_ENGINEER`).
  - Standalone Manager review comments (`from_status == to_status == ecr.status`, `actor_role == "engineering_manager"`, non-empty `comment`).

## Derived API Fields

- `assigned_role`:
  - `DRAFT`, `ROLE1_RUNNING`, `ROLE1_READY`, `RETURNED_TO_DESIGN_ENGINEER` -> `design_engineer`
  - `SUBMITTED_TO_MANAGER`, `ROLE2_RUNNING`, `ROLE2_READY`, `RETURNED_TO_MANAGER` -> `engineering_manager`
  - `SUBMITTED_TO_CCB`, `ON_HOLD`, `APPROVED`, `REJECTED` -> `chief_engineer`
- `role2_risk_score`, `role2_risk_level`, `role2_recommendation`, `total_one_time_cost_usd`: derived from latest succeeded `cost_risk_agent` run for the ECR.
- `manager_comments[]`: ordered list of comments authored by `engineering_manager` from `workflow_transitions`.
