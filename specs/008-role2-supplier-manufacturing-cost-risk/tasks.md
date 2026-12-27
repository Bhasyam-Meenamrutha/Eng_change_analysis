# Tasks: Role 2 Pipeline — Supplier, Manufacturing & Cost/Risk Agents (BL-008)

**Input**: Design documents from `specs/008-role2-supplier-manufacturing-cost-risk/`
**Prerequisites**: `spec.md`, `plan.md`, `data-model.md`, `research.md`, `contracts/openapi.yaml`

## Phase 1: Deterministic Cost & Risk Calculator + Schemas

- [x] T001 Implement pure Python `backend/app/services/risk_calculator.py` with exact cost aggregation, weighted 0–100 risk score, and forced-`HOLD` rule (`clash_volume_mm3 > 0` or `risk_score >= 70`).
- [x] T002 Extend `backend/app/agents/schemas.py` with Role 2 output schemas, Manager comment/routing request schemas, `assigned_role`, and Role 2 summary fields on `EcrListItem` / `EcrDetailResponse`.

## Phase 2: Role 2 Agents (Google ADK + Local Dev Adapters)

- [x] T003 Implement `backend/app/agents/supplier_agent.py` separating Tier 1 / Tier 2 suppliers, single-source alerts, lead times, PPAP timelines, and `data_gaps[]` with zero hallucinated supplier names.
- [x] T004 Implement `backend/app/agents/manufacturing_agent.py` with production lines, tooling, fixtures, validation requirements, and runtime guard excluding `"Coordinate with relevant department owners"`.
- [x] T005 Implement `backend/app/agents/cost_risk_agent.py` grounding cost lines in BOM/reference data and enforcing Python-computed totals and forced-`HOLD` rules.

## Phase 3: Orchestrator, Workflow Helpers & REST API

- [x] T006 Extend `backend/app/services/workflow_service.py` with `derive_assigned_role()` and `add_manager_comment()`.
- [x] T007 Extend `backend/app/agents/orchestrator.py` with `run_role2()` executing Supplier & Manufacturing then Cost & Risk, persisting all 3 runs in `agent_runs`, and rolling back cleanly on failure.
- [x] T008 Extend `backend/app/routes/ecrs.py` with `POST /api/ecrs/{id}/run-role2`, `POST /api/ecrs/{id}/manager-comments`, `POST /api/ecrs/{id}/return-to-design-engineer`, and `POST /api/ecrs/{id}/submit-to-ccb` (`engineering_manager` only, Origin enforced, `422` blank comment).

## Phase 4: Manager Dashboard & Role 2 Detail UI

- [x] T009 Extend `frontend/src/services/ecrApi.js` with Role 2 API functions.
- [x] T010 Create `frontend/src/components/EcrRole2Tabs.jsx` with styled **Supplier**, **Manufacturing**, and **Cost & Risk** AntD tabs (`HOLD`/`PROCEED` badge, risk slider/bar, cost table, single-source alerts).
- [x] T011 Create `frontend/src/pages/Role2EcrDetailPage.jsx` (`/manager/ecrs/:id`) with `RETURNED_TO_MANAGER` banner, read-only Role 1 summary, embedded read-only `CarModelSlot`, `.typing-indicator` run state, `EcrRole2Tabs`, Manager Comment Box, Send Back to Design Engineer button, and Approve & Submit to CCB CTA.
- [x] T012 Update `frontend/src/pages/EngineeringManagerDashboard.jsx` to display live `GET /api/ecrs` queue with click-to-detail navigation and update `frontend/src/App.jsx` route `/manager/ecrs/:id`.

## Phase 5: Verification, Negative Assertions & Build

- [x] T013 Add `backend/tests/test_role2_agents.py` (multi-tier/single-source supplier evals, excluded-phrase negative assertion across prompts/schemas/outputs/fixtures/UI, exact cost math, forced-`HOLD` rule, rollback on failure).
- [x] T014 Add `backend/tests/test_role2_api.py` (run-role2 lifecycle, manager comments, empty-comment `422`, send-back-to-DE routing + Role 1 banner visibility, RBAC `403`, Origin `403`, rework loop `RETURNED_TO_MANAGER -> ROLE2_READY -> SUBMITTED_TO_CCB`).
- [x] T015 Run full backend `pytest` suite and frontend `npm run build`, update `tasks.md` checkboxes.
