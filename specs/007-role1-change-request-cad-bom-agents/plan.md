# Implementation Plan: Role 1 Pipeline — Change Request & CAD/BOM Agents (BL-007)

**Branch**: `007-role1-change-request-cad-bom-agents` | **Date**: 2026-12-27 | **Spec**: [spec.md](spec.md)

## Summary

Implement the Google ADK + Vertex AI (`gemini-3-flash-preview`) Role 1 multi-agent orchestration foundation, the shared 12-state ECR workflow state machine (`ecr_records`, `agent_runs`, `workflow_transitions`), immutable revision re-upload & RAG-patch integration, HITL CAD fix decision recording, deterministic `preliminary_risk_score` calculation, and the dedicated Role 1 Design Engineer ECR status dashboard & click-to-detail view with embedded Babylon.js 3D car model.

## Technical Context

- **Backend**: Python 3.11+, FastAPI, SQLAlchemy 2.x, Alembic (`0004_ecr_workflow_and_agents`), Pydantic v2.
- **Agents**: Google ADK (`google-adk`) + Vertex AI (`gemini-3-flash-preview`, `GOOGLE_GENAI_USE_VERTEXAI=TRUE`, `GOOGLE_CLOUD_LOCATION=global`, `VERTEX_AI_LOCATION=global`, `VERTEX_AI_MODEL=gemini-3-flash-preview`) when `APP_ENV=development`; deterministic offline structured-output adapter conforming to identical Pydantic schemas when `APP_ENV=dev` (or when an explicit LLM client is injected in tests).
- **Reused Ports**:
  - `RagContextPort` (`backend/app/services/rag_retriever.py`) — BOM, supplier, and ECR retrieval with citations.
  - `CadService` (`backend/app/services/cad_service.py`) — OpenCASCADE B-Rep clash, min-distance heatmap, and verified fix suggestions (`CadAnalysisPort`).
  - `StorageProvider` (`backend/app/services/storage.py`) — immutable ECR revision document storage under `ecr/`.
  - `IndexingService` (`backend/app/services/indexing_service.py`) — re-indexes newly uploaded ECR revisions into `document_chunks`.
- **Frontend**: React 18 (Vite), Ant Design v5, Tailwind CSS, Montserrat design tokens, Babylon.js (`CarModelSlot` / `BabylonCadViewer`).
- **Security**: Signed `HttpOnly` session cookies, `Origin` validation on every mutating route, backend RBAC (`design_engineer` exclusively for Role 1 mutations), upload validation (extension, size, traversal), and zero occurrences of `"Coordinate with relevant department owners."`.

## Constitution Check

| Principle | Status | Notes |
|---|---|---|
| I. Product Scope (6 Parts Only) | PASS | Strictly constrained to `PART-AID-001`..`PART-SSK-006`; anything else flagged `OUT_OF_SCOPE`. |
| II. Env, Auth & Security | PASS | Uses `APP_ENV` (`dev` vs `development`), `get_current_user`, `require_roles(Role.DESIGN_ENGINEER)`, and `validate_request_origin`. |
| III. Role Hierarchy & Workflow | PASS | Full 12-state machine; Role 1 cannot approve/skip; HITL-only fix acceptance; live dashboard + click-to-detail with 3D model. |
| IV. Deterministic Accuracy | PASS | All CAD numbers (`clash_volume_mm3`, `min_distance_mm`, `analysis_id`) copied verbatim from `CadService`; `preliminary_risk_score` computed deterministically in Python. |
| V. Spec-Driven Delivery & Testing | PASS | Comprehensive unit/integration tests for state machine matrix, schema retry validation, out-of-scope/incomplete ECR evals, numeric clash fidelity, and RBAC `403`. |

## Architecture & Module Layout

### Backend

- `backend/alembic/versions/0004_ecr_workflow_and_agents.py` — creates `ecr_records`, `agent_runs`, and `workflow_transitions` (compatible with PostgreSQL and SQLite).
- `backend/app/models/ecr_workflow.py` — SQLAlchemy 2.x ORM models (`EcrRecord`, `AgentRun`, `WorkflowTransition`), registered in `app/models/__init__.py`.
- `backend/app/core/config.py` — adds `VERTEX_AI_MODEL: str = "gemini-3-flash-preview"` and `GOOGLE_GENAI_USE_VERTEXAI: bool = False`.
- `backend/app/services/workflow_service.py` — authoritative 12-state machine definition (`EcrStatus`), allowed transition matrix keyed by `(from_status, to_status) -> allowed_roles`, `transition_ecr()`, `record_revision()`, `record_fix_decision()`, and `build_return_banner()`.
- `backend/app/agents/schemas.py` — Pydantic v2 schemas:
  - `RecommendedEcrUpdate`, `ParameterDelta`, `ChangeRequestOutput`
  - `AffectedBomPart`, `CadMetricsSnapshot`, `RiskScoreBreakdown`, `CadBomOutput`
  - `EcrCreateRequest`, `EcrListItem`, `EcrDetailResponse`, `AgentRunSummary`, `WorkflowTransitionItem`, `FixDecisionRequest`, `FixDecisionRecord`, `SubmitToManagerRequest`, `RunRole1Response`, `RevisionUploadResponse`
- `backend/app/agents/change_request_agent.py` — `ChangeRequestAgent` with strict JSON schema validation, retry loop (max 2 retries), deterministic local adapter for `APP_ENV=dev`, and Google ADK / Vertex AI `LlmAgent` runner for `APP_ENV=development`.
- `backend/app/agents/cad_bom_agent.py` — `CadBomAgent` calling `RagContextPort` + `CadService` (`CadAnalysisPort`), enforcing verbatim numeric CAD metric copy, computing deterministic `preliminary_risk_score` (`0–100`), `risk_level`, and `readiness_indicator` (`REVISE`/`READY_TO_SUBMIT`).
- `backend/app/agents/orchestrator.py` — `AgentOrchestrator` running sequential Role 1 pipeline (`ChangeRequestAgent -> CadBomAgent`), persisting immutable `input_snapshot_json`, validated `output_json`, latency, token usage, and recovering cleanly from `ROLE1_RUNNING` on failure. Designed cleanly so BL-008 plugs in Role 2 agents without refactoring.
- `backend/app/routes/ecrs.py` — RBAC-enforced REST API:
  - `POST /api/ecrs` (`design_engineer`)
  - `GET /api/ecrs` (all authenticated roles)
  - `GET /api/ecrs/{id}` (all authenticated roles)
  - `POST /api/ecrs/{id}/revisions` (`design_engineer`, multipart upload)
  - `POST /api/ecrs/{id}/run-role1` (`design_engineer`)
  - `POST /api/ecrs/{id}/fix-decisions` (`design_engineer`)
  - `POST /api/ecrs/{id}/submit-to-manager` (`design_engineer`)
- `backend/app/routes/chat.py` — extends `POST /api/chat/ecr-patch/apply` with optional `ecr_id` so confirmed chat diffs attach cleanly as a new immutable revision on editable ECR records.
- `backend/app/services/seed_service.py` — idempotently seeds `ECR-2026-001` linked to `seed-ecr-001` (`sample_ecr_front_splitter.md`) in `DRAFT` so the live dashboard is immediately usable.
- `backend/app/main.py` — wires `ecrs.router` and `app.state.agent_orchestrator`.

### Frontend

- `frontend/src/services/ecrApi.js` — typed wrappers for all `/api/ecrs*` endpoints.
- `frontend/src/components/EcrRole1Panel.jsx` — reusable Role 1 detail panel displaying status badge, return-comment banner, revision history selector, `preliminary_risk_score` card with breakdown bars, tabbed Change Request & CAD/BOM report cards, `recommended_ecr_updates[]` action list, Re-upload Revised ECR modal/control, HITL fix decision controls (Accept / Modify / Reject), embedded `CarModelSlot` (Babylon.js 3D car design viewer), and Submit to Engineering Manager button.
- `frontend/src/pages/Role1EcrDetailPage.jsx` — `/design-engineer/ecrs/:id` page wrapper hosting `EcrRole1Panel`.
- `frontend/src/pages/DesignEngineerDashboard.jsx` — replaces `PREVIEW_ECRS` with live `listEcrs()` queue, adds Create ECR drawer/modal, displays preliminary risk score & readiness badges, and routes row clicks to `/design-engineer/ecrs/:id`.
- `frontend/src/App.jsx` — updates `/design-engineer/ecrs/:id` route to `Role1EcrDetailPage`.

### Deterministic `preliminary_risk_score` Formula

Computed purely in Python (`backend/app/agents/cad_bom_agent.py`):
- **Clash & clearance component (`0–55` pts)**:
  - If `OUT_OF_SCOPE`: `15` pts (unverified scope baseline; no fabricated clash).
  - Else if `clash_volume_mm3 > 0`: base `35` + `min(20, round(clash_volume_mm3 / 2500.0, 2) * 20)` (capped at `55`).
  - Else if `min_distance_mm < required_clearance_mm`: shortfall ratio `min(1.0, (required_clearance_mm - min_distance_mm) / max(required_clearance_mm, 1.0))` → `15 + round(ratio * 18)` (`15–33`).
  - Else: `0` pts.
- **Affected parts / BOM impact component (`0–25` pts)**:
  - `min(25, affected_part_count * 5)` (each unique affected BOM sub-part/adjacent part adds `5` pts).
- **Missing specifications component (`0–20` pts)**:
  - `min(20, len(missing_information_flags) * 5)` (each missing required spec adds `5` pts).
- **Total**: `preliminary_risk_score = min(100, round(clash_pts + bom_pts + missing_pts))`.
- **Risk level**:
  - `0–24`: `LOW`
  - `25–49`: `MEDIUM`
  - `50–69`: `HIGH`
  - `70–100`: `CRITICAL`
- **Readiness indicator**:
  - `REVISE` if `clash_volume_mm3 > 0` OR `preliminary_risk_score >= 50` OR `len(missing_information_flags) > 0` OR `scope_status == "OUT_OF_SCOPE"`.
  - Otherwise `READY_TO_SUBMIT`.

## Verification Plan

- Backend pytest suite (`backend/tests/test_workflow_state_machine.py`, `backend/tests/test_role1_agents.py`, `backend/tests/test_ecrs_api.py`):
  - Complete transition matrix test (valid + invalid jumps + role enforcement).
  - Schema validation retry loop test (invalid output recovered on retry; exhausted retries rollback out of `ROLE1_RUNNING`).
  - Out-of-scope ECR eval (`OUT_OF_SCOPE`, zero hallucinated part IDs).
  - Incomplete ECR eval (`missing_information_flags` + actionable `recommended_ecr_updates`).
  - Numeric clash fidelity test (verbatim match against `CadService` output).
  - Deterministic `preliminary_risk_score` repeatability test.
  - Revision re-upload (`v1 -> v2`) immutability + RAG chat `ecr_assist` patch attachment.
  - HITL fix decision validation (`ACCEPT`/`MODIFY`/`REJECT`, bounds validation).
  - RBAC `401`/`403` and CSRF Origin `403` tests.
  - Negative assertion ensuring `"Coordinate with relevant department owners."` is absent across all backend/frontend files.
- Frontend verification: `npm run build` succeeds with zero errors.
