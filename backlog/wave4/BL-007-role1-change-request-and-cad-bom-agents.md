# BL-007: Role 1 Pipeline — Change Request & CAD/BOM Agents

| Field | Value |
|---|---|
| **Number** | BL-007 |
| **Title** | Role 1 Pipeline — Change Request & CAD/BOM Agents |
| **Type** | feature |
| **Domain** | AI Agents (Role 1) |
| **Wave** | 4 |
| **Depends On** | BL-003, BL-004, BL-005, BL-006 |

## Description

Implements the **Google ADK + Vertex AI (`gemini-3-flash-preview`)** agent orchestration foundation, the shared ECR workflow state machine (`ecr_records`, `agent_runs`, `workflow_transitions`), and **Role 1 (`design_engineer`)**:
1. **Change Request Agent** — analyzes uploaded ECRs, produces a detailed report explaining **what the Design Engineer needs to do**, **what changes they can make to update the ECR** (`recommended_ecr_updates[]`), plus structured classification (part, change type, parameter deltas, variants, missing info, compliance triggers).
2. **CAD/BOM Agent** — checks affected BOM items/variants (`BL-004` `RagContextPort`) and exact OpenCASCADE B-Rep clash / min-distance heatmap / **HITL automated fix suggestions** (`BL-005` `CadAnalysisPort`), and computes a **preliminary technical/CAD/BOM risk score** (`0–100`, `LOW|MEDIUM|HIGH|CRITICAL`, plus `REVISE` vs `READY_TO_SUBMIT` indicator) so the Design Engineer knows whether to update & **re-upload a new ECR revision** before submitting to the Engineering Manager.

Includes the **dedicated Role 1 ECR status dashboard** (click any ECR row to open its full Role 1 detail view with **car design 3D model**, re-upload revision control, HITL fix approval, and submit to Role 2).

## User Story

As a Design Engineer (`design_engineer`), I want to upload an ECR, see a detailed report with affected parts, recommended ECR updates, HITL fix suggestions, and a preliminary risk score — then update and re-upload my ECR revision as needed before deciding to submit it to the Engineering Manager.

## Acceptance Criteria

- Given an uploaded ECR record (draft or `RETURNED_TO_DESIGN_ENGINEER`), when `design_engineer` triggers `POST /api/ecrs/{id}/run-role1`, then Google ADK runs **Change Request Agent → CAD/BOM Agent** in order using `VERTEX_AI_MODEL` (`gemini-3-flash-preview`), persists immutable `input_snapshot_json`, validated Pydantic `output_json` (including `recommended_ecr_updates[]`, `affected_parts[]`, and deterministic `preliminary_risk_score`), latency, and token usage in `agent_runs`.
- Given the Design Engineer receives the Role 1 report and chooses to revise the ECR (manually, via `BL-004` RAG Chat diff, or by **accepting a HITL fix suggestion** from `BL-006`), when uploading a revised ECR document (`POST /api/ecrs/{id}/revisions`), then `revision` increments (`v1 → v2 → ...`), prior revisions remain immutable for audit, and re-running Role 1 recalculates affected parts and `preliminary_risk_score` cleanly.
- Given an ECR requests a part outside the 6 in-scope parts, when classified by Change Request Agent, then it explicitly flags `OUT_OF_SCOPE` rather than hallucinating; missing dimensions populate `missing_information_flags[]` and actionable guidance in `recommended_ecr_updates[]`.
- Given `CadAnalysisPort` returns clash metrics (`clash_volume_mm3`, `min_distance_mm`, `analysis_id`, `FixSuggestion[]`), when CAD/BOM Agent synthesizes its report, then **all numerical values match OpenCASCADE outputs verbatim**, compute deterministic `preliminary_risk_score` (clash + affected part count + missing specs), and embed the interactive **Babylon.js car design 3D model** (`BL-006`).
- Given the ECR workflow state machine (`DRAFT → ROLE1_RUNNING → ROLE1_READY → SUBMITTED_TO_MANAGER → ROLE2_RUNNING → ROLE2_READY → SUBMITTED_TO_CCB`, plus `RETURNED_TO_DESIGN_ENGINEER`, `RETURNED_TO_MANAGER`, `APPROVED`, `ON_HOLD`, `REJECTED`), when an illegal jump is attempted (e.g., Role 1 approving), then backend returns `409`/`403`.
- Given Role 1 submits (`POST /api/ecrs/{id}/submit-to-manager`), when `ROLE1_READY`, then status transitions to `SUBMITTED_TO_MANAGER` and `workflow_transitions` logs actor, timestamp, and comment.
- Given the **dedicated Role 1 ECR status dashboard**, when rendered, then clicking any ECR row opens its detail page showing status badge, revision history, embedded **car 3D model**, Agents 1–2 report, `recommended_ecr_updates[]`, **preliminary risk score**, **Re-upload Revised ECR** action, HITL fix approval buttons, return-comment banner (if returned by Manager or CCB), and **Submit to Engineering Manager** button (disabled until Role 1 succeeds).

## Definition of Done

- [ ] DB: Alembic migration creating `ecr_records`, `agent_runs`, and `workflow_transitions`.
- [ ] BE: Google ADK orchestrator + Pydantic-validated `ChangeRequestAgent` (with `recommended_ecr_updates[]`) & `CadBomAgent` (with deterministic `preliminary_risk_score`), HITL fix-decision endpoint (`POST /api/ecrs/{id}/fix-decisions`), revision re-upload endpoint (`POST /api/ecrs/{id}/revisions`), plus RBAC-enforced endpoints: `POST /api/ecrs`, `GET /api/ecrs`, `GET /api/ecrs/{id}`, `POST /api/ecrs/{id}/run-role1`, `POST /api/ecrs/{id}/submit-to-manager`.
- [ ] FE: Dedicated `DesignEngineerDashboard` status queue + click-to-detail route `/design-engineer/ecrs/:id` with Create/Re-upload drawer, *Run Role 1 Analysis*, tabbed Change Request & CAD/BOM cards, `preliminary_risk_score` badge, embedded **car 3D model** (`BL-006`), HITL fix accept/modify/reject controls, return-comment banner, and *Submit to Engineering Manager*.
- [ ] Tests: State machine transition matrix, schema retry validation, out-of-scope / incomplete ECR evals, numeric clash-fidelity check, and RBAC `403` tests.

## Out of Scope

- Role 2 agents (Supplier, Manufacturing, Cost & Risk) — `BL-008` (Wave 4).
- Role 3 CCB decision, comment editing, and report export — `BL-009` & `BL-010` (Wave 5).

## Open Questions / Assumptions

- Uses `GOOGLE_GENAI_USE_VERTEXAI=TRUE`, `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION=global`, `VERTEX_AI_LOCATION=global`, `VERTEX_AI_MODEL=gemini-3-flash-preview` from `infra/cloud_run.tf`.

## Additional Notes

- Also enables `BL-004` Chat Assistant (`ecr_assist` mode) to apply user-confirmed patches onto `DRAFT` / `RETURNED_TO_DESIGN_ENGINEER` ECR records cleanly.

## Technical Requirements

**Frontend:** `frontend/src/pages/DesignEngineerDashboard.*` (extended), `frontend/src/components/EcrRole1Panel.*`, `frontend/src/services/ecrApi.*`.

**Backend:** `backend/app/routes/ecrs.py`, `backend/app/agents/{orchestrator,change_request_agent,cad_bom_agent,schemas}.py`, `backend/app/models/ecr_workflow.py`, `backend/app/services/workflow_service.py`.

**Infra:** `infra/cloud_run.tf` (`VERTEX_AI_*`), `infra/backend_app.tf` (`roles/aiplatform.user`).

## Isolation Notes

Owns `ecr_records`, `agent_runs`, `workflow_transitions`, and Role 1 agents. `BL-008` extends the exact same orchestrator and tables with Role 2 agents.
