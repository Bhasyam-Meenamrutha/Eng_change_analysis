# Implementation Plan: Role 2 Pipeline — Supplier, Manufacturing & Cost/Risk Agents (BL-008)

**Branch**: `master` | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)

## Summary

Complete the 5-agent engineering change pipeline by adding the 3 Role 2 (`engineering_manager`) agents — **Supplier Agent**, **Manufacturing Agent** (with hard exclusion of `"Coordinate with relevant department owners"`), and **Cost & Risk Agent** (backed by pure Python deterministic `risk_calculator.py` with forced-`HOLD` enforcement) — plus Manager comments, Send Back to Design Engineer, Approve & Submit to Chief Engineer / CCB, and the live `/manager/dashboard` + `/manager/ecrs/:id` workspace with embedded read-only Babylon.js 3D car viewer.

## Constitution Check

| Principle | Status | Notes |
|---|---|---|
| I. Product Scope (6 Parts Only) | PASS | `OUT_OF_SCOPE` ECRs produce empty supplier/manufacturing rows with explicit `data_gaps[]`, never invented parts/suppliers. |
| II. Env, Auth & Security | PASS | Uses `APP_ENV` (`dev` deterministic adapters vs `development` Google ADK + Vertex AI), signed session cookies, `Origin` check (`403`), and `require_roles(Role.ENGINEERING_MANAGER)` (`403`). |
| III. Role Hierarchy & Workflow | PASS | Enforces hard exclusion of `"Coordinate with relevant department owners"` across prompts, schemas, outputs, fixtures, and UI; live `/manager/dashboard` + `/manager/ecrs/:id` with read-only 3D model. |
| IV. Deterministic Accuracy | PASS | `total_one_time_cost_usd`, `risk_score`, and forced-`HOLD` (`clash_volume_mm3 > 0` or `risk_score >= 70`) computed exclusively in `backend/app/services/risk_calculator.py`. |
| V. Spec-Driven Delivery & Testing | PASS | Automated tests cover multi-tier/single-source suppliers, negative phrase exclusion, cost arithmetic, forced-`HOLD`, comment `422`, RBAC `403`, and rework loop. |

## Architecture & Module Layout

### Backend

- `backend/app/services/risk_calculator.py`:
  - Pure Python deterministic calculator (`compute_cost_and_risk`).
  - Aggregates `one_time_cost_lines[]` using exact rounded Python sum.
  - Weighted `risk_score` (`0–100`):
    - **Technical / CAD clash (`0–35` pts)** — verbatim `clash_volume_mm3`, `min_distance_mm`, `required_clearance_mm` from Role 1 CAD/BOM output.
    - **Supply chain (`0–25` pts)** — single-source Tier 1/2 count, max lead time, `IN_REVIEW` PPAP status.
    - **Manufacturing (`0–20` pts)** — tooling changes, fixture changes, validation requirements.
    - **Financial (`0–20` pts)** — `total_one_time_cost_usd` and `unit_piece_price_delta_usd`.
  - Risk levels: `LOW` (`0–24`), `MEDIUM` (`25–49`), `HIGH` (`50–69`), `CRITICAL` (`70–100`).
  - Forced-`HOLD` rule: `clash_volume_mm3 > 0` OR `risk_score >= 70` forces `recommendation = "HOLD"` with explicit `forced_hold_reasons[]`.
- `backend/app/agents/schemas.py`:
  - Extend with Role 2 output & API schemas: `SupplierItem`, `SingleSourceAlert`, `SupplierOutput`, `ManufacturingOutput`, `CostLineItem`, `Role2RiskBreakdown`, `CostRiskOutput`, `ManagerCommentRequest`, `ManagerCommentRecord`, `ReturnToDesignEngineerRequest`, `SubmitToCcbRequest`, `RunRole2Response`.
  - Extend `EcrListItem` and `EcrDetailResponse` with `assigned_role`, `role2_risk_score`, `role2_risk_level`, `role2_recommendation`, `total_one_time_cost_usd`, `latest_supplier_run`, `latest_manufacturing_run`, `latest_cost_risk_run`, and `manager_comments`.
- `backend/app/agents/supplier_agent.py`:
  - Reuses `Supplier`, `BomItem`, and `RagContextPort`.
  - Separates `tier1_suppliers[]` and `tier2_suppliers[]`, populates `single_source_alerts[]`, lead times, PPAP timelines/statuses, `data_gaps[]`, and `citations[]`.
  - Supports `GoogleAdkRunner` (`APP_ENV=development`) and deterministic `LocalSupplierRunner` (`APP_ENV=dev`) with retry validation.
- `backend/app/agents/manufacturing_agent.py`:
  - Produces `production_lines[]`, `tooling_changes[]`, `fixture_changes[]`, `validation_requirements[]`, `cycle_time_impact`, `data_gaps[]`, and `citations[]`.
  - Zero occurrences of `"Coordinate with relevant department owners"` in prompts, schemas, outputs, or comments, guarded by a runtime sanitizer assertion.
  - Supports `GoogleAdkRunner` (`APP_ENV=development`) and deterministic `LocalManufacturingRunner` (`APP_ENV=dev`) with retry validation.
- `backend/app/agents/cost_risk_agent.py`:
  - Builds cost line items (`tooling`, `fixture`, `validation`, `inventory_obsolescence`, `scrap`) + `unit_piece_price_delta_usd` grounded on BOM unit costs and Role 2 outputs.
  - Always passes lines + clash/supplier/manufacturing signals through `compute_cost_and_risk()` so totals, score, and forced-`HOLD` are 100% deterministic.
- `backend/app/agents/orchestrator.py`:
  - Adds `run_role2(db, ecr, actor_username, actor_role)` running `SupplierAgent` -> `ManufacturingAgent` -> `CostRiskAgent`, persisting all 3 runs in `agent_runs` (`pipeline_stage="ROLE2"`), transitioning `ROLE2_RUNNING -> ROLE2_READY`, and rolling back cleanly on failure.
- `backend/app/services/workflow_service.py`:
  - Adds `derive_assigned_role(status)`, `add_manager_comment(db, ecr, actor_username, actor_role, comment)`, and allows `ROLE2_READY` rollback cleanly.
- `backend/app/routes/ecrs.py`:
  - Adds:
    - `POST /api/ecrs/{id}/run-role2`
    - `POST /api/ecrs/{id}/manager-comments`
    - `POST /api/ecrs/{id}/return-to-design-engineer`
    - `POST /api/ecrs/{id}/submit-to-ccb`
  - All restricted to `engineering_manager` with Origin validation and `422` on blank required comments.

### Frontend

- `frontend/src/services/ecrApi.js`: add Role 2 API helpers.
- `frontend/src/components/EcrRole2Tabs.jsx`: styled 3-tab Role 2 panel (**Supplier**, **Manufacturing**, **Cost & Risk** with bold `HOLD`/`PROCEED` badge, risk slider/bar, cost breakdown table, single-source alerts, `.trapezoid`/`.trapezoidd`, `.ant-statistic-content-value`, `.custom-table-style`).
- `frontend/src/pages/Role2EcrDetailPage.jsx`: full Role 2 detail workspace (`/manager/ecrs/:id`) with `RETURNED_TO_MANAGER` banner, read-only Role 1 summary, embedded read-only `CarModelSlot`, `.typing-indicator` while agents execute, `EcrRole2Tabs`, Manager Comment Box, Send Back to Design Engineer button, and Approve & Submit to Chief Engineer / CCB CTA.
- `frontend/src/pages/EngineeringManagerDashboard.jsx`: live ECR queue table (`GET /api/ecrs`) with KPI cards, Role 2 risk/recommendation badges, embedded read-only `CarModelSlot`, and click-to-detail navigation to `/manager/ecrs/:id`.
- `frontend/src/App.jsx`: wire `/manager/ecrs/:id` to `Role2EcrDetailPage`.

### Database Strategy

Zero new Alembic migrations required: reuses `ecr_records`, `agent_runs`, and `workflow_transitions`. Manager standalone comments persist as audit rows in `workflow_transitions` (`from_status == to_status == ecr.status`, `actor_role == "engineering_manager"`).
