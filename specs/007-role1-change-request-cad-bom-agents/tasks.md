# Tasks: Role 1 Pipeline — Change Request & CAD/BOM Agents (BL-007)

**Input**: Design documents from `specs/007-role1-change-request-cad-bom-agents/`
**Prerequisites**: `spec.md`, `plan.md`, `data-model.md`, `research.md`, `contracts/openapi.yaml`

## Phase 1: Setup & Configuration

- [x] T001 Add `VERTEX_AI_MODEL` and `GOOGLE_GENAI_USE_VERTEXAI` settings to `backend/app/core/config.py` matching `infra/cloud_run.tf`.
- [x] T002 Update `backend/requirements.txt` with `google-adk` (compatible with `google-genai>=1.0.0,<2.0.0`).

## Phase 2: Database & Workflow State Machine Foundation

- [x] T003 Create Alembic migration `backend/alembic/versions/0004_ecr_workflow_and_agents.py` creating `ecr_records`, `agent_runs`, and `workflow_transitions` (PG + SQLite compatible).
- [x] T004 Create SQLAlchemy ORM models in `backend/app/models/ecr_workflow.py` and register them in `backend/app/models/__init__.py`.
- [x] T005 Implement shared 12-state machine and audit helpers in `backend/app/services/workflow_service.py` (`EcrStatus`, transition matrix, `transition_ecr`, `append_revision`, `record_fix_decision`, `build_return_banner`).
- [x] T006 Update `backend/app/services/seed_service.py` to idempotently seed `ECR-2026-001` linked to `seed-ecr-001`.

## Phase 3: User Story 1 — Role 1 Agents & Orchestrator (P1)

- [x] T007 Create Pydantic v2 agent and API schemas in `backend/app/agents/schemas.py`.
- [x] T008 Implement `ChangeRequestAgent` in `backend/app/agents/change_request_agent.py` (scope check `IN_SCOPE`/`OUT_OF_SCOPE`, missing flags, compliance triggers, detailed engineer guidance, `recommended_ecr_updates[]`, bounded retry validation, Google ADK + Vertex AI runner & deterministic dev adapter).
- [x] T009 Implement `CadBomAgent` in `backend/app/agents/cad_bom_agent.py` (reuses `RagContextPort` and `CadService`, copies numeric CAD metrics verbatim, computes deterministic `preliminary_risk_score`, `risk_level`, and `readiness_indicator` with breakdown).
- [x] T010 Implement `AgentOrchestrator` in `backend/app/agents/orchestrator.py` (sequential `ChangeRequestAgent -> CadBomAgent`, immutable `input_snapshot_json`, validated `output_json`, latency & token tracking, clean rollback from `ROLE1_RUNNING` on failure).

## Phase 4: User Story 2 & 3 — ECR REST API, Revisions, HITL Fixes & Chat Patch Integration (P1/P2)

- [x] T011 Create RBAC & Origin-enforced router `backend/app/routes/ecrs.py` (`POST /api/ecrs`, `GET /api/ecrs`, `GET /api/ecrs/{id}`, `POST /api/ecrs/{id}/revisions`, `POST /api/ecrs/{id}/run-role1`, `POST /api/ecrs/{id}/fix-decisions`, `POST /api/ecrs/{id}/submit-to-manager`).
- [x] T012 Update `backend/app/schemas/chat.py` and `backend/app/routes/chat.py` so `POST /api/chat/ecr-patch/apply` accepts optional `ecr_id` and creates an immutable ECR revision on editable records.
- [x] T013 Wire `ecrs.router` and `app.state.agent_orchestrator` into `backend/app/main.py`.

## Phase 5: User Story 4 — Dedicated Role 1 Dashboard & Click-to-Detail UI (P2)

- [x] T014 Create `frontend/src/services/ecrApi.js` for all `/api/ecrs*` endpoints.
- [x] T015 Create `frontend/src/components/EcrRole1Panel.jsx` (status badge, return banner, revision history selector, deterministic risk score card & breakdown, tabbed Change Request & CAD/BOM cards, `recommended_ecr_updates[]`, Re-upload Revised ECR modal, HITL fix decision controls + Modify Parameters modal, embedded `CarModelSlot` Babylon.js 3D car viewer, Submit to Engineering Manager button).
- [x] T016 Create `frontend/src/pages/Role1EcrDetailPage.jsx` and wire `/design-engineer/ecrs/:id` in `frontend/src/App.jsx`.
- [x] T017 Update `frontend/src/pages/DesignEngineerDashboard.jsx` to replace preview ECRs with live `GET /api/ecrs` queue, add Create ECR modal, display risk score/readiness columns, and route row clicks to `/design-engineer/ecrs/:id`.

## Phase 6: Verification, Evaluations & Security Tests

- [x] T018 Add `backend/tests/test_workflow_state_machine.py` covering valid/invalid transitions across the 12-state matrix and role permissions.
- [x] T019 Add `backend/tests/test_role1_agents.py` covering schema retry loop & rollback, `OUT_OF_SCOPE` eval, incomplete ECR eval, verbatim OpenCASCADE numeric fidelity, deterministic risk score repeatability, and excluded-phrase negative assertion.
- [x] T020 Add `backend/tests/test_ecrs_api.py` covering full Role 1 API lifecycle, revision re-upload immutability (`v1 -> v2`), RAG chat patch attachment, HITL fix decisions (`ACCEPT`/`MODIFY`/`REJECT` + bounds check), RBAC `401`/`403`, and Origin `403`.
- [x] T021 Run Alembic migrations, full backend pytest suite, and frontend `npm run build`; update `tasks.md` checkboxes.
