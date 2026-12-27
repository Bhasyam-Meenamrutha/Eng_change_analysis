# Feature Specification: Role 2 Pipeline — Supplier, Manufacturing & Cost/Risk Agents (BL-008)

**Feature Branch**: `master` (direct delivery per user request)

**Created**: 2026-12-28

**Status**: Approved

**Input**: User description: "BL-008: Role 2 Pipeline — Supplier, Manufacturing & Cost/Risk Agents. Completes the 5-agent pipeline by adding Role 2 (engineering_manager / Lead Reviewer) agents on Google ADK + Vertex AI (gemini-3-flash-preview), deterministic Cost & Risk calculator with forced-HOLD rules, Manager comments with Send Back to Design Engineer OR Approve & Submit to Chief Engineer / CCB, and dedicated Manager ECR status dashboard + click-to-detail view with embedded read-only car 3D model."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Run Role 2 Analysis Pipeline (Priority: P1)

An Engineering Manager / Lead Reviewer (`engineering_manager`) opens an ECR in `SUBMITTED_TO_MANAGER`, `RETURNED_TO_MANAGER`, or `ROLE2_READY` state and triggers Role 2 analysis (`POST /api/ecrs/{id}/run-role2`). The system sequentially runs the **Supplier Agent** and **Manufacturing Agent** grounded on `BL-007` Role 1 outputs, database BOM/supplier tables, and `BL-004` RAG context, followed by the **Cost & Risk Agent** which computes deterministic cost totals, a weighted risk score (`0–100`), and a `HOLD` or `PROCEED` recommendation. All 3 agent runs are persisted immutably in `agent_runs` and the ECR transitions to `ROLE2_READY`.

**Acceptance Scenarios**:

1. **Given** an ECR in `SUBMITTED_TO_MANAGER` or `RETURNED_TO_MANAGER`, **When** `engineering_manager` triggers `POST /api/ecrs/{id}/run-role2`, **Then** `supplier_agent` and `manufacturing_agent` execute using Role 1 outputs + RAG context, followed by `cost_risk_agent`, all 3 runs are saved immutably in `agent_runs` (`pipeline_stage="ROLE2"`), and the ECR status becomes `ROLE2_READY`.
2. **Given** `supplier_agent` output, **When** inspected, **Then** Tier 1 and Tier 2 suppliers are explicitly separated, every single-source supplier is highlighted in `single_source_alerts[]`, lead times and PPAP statuses/timelines come from retrieved data, and missing supplier records appear in `data_gaps[]` with zero invented supplier names.
3. **Given** `manufacturing_agent` prompts, schemas, outputs, fixtures, and UI components, **When** scanned case-insensitively, **Then** the excluded phrase `"Coordinate with relevant department owners"` MUST NOT appear anywhere.
4. **Given** `cost_risk_agent` output, **When** inspected, **Then** `total_one_time_cost_usd` equals the exact Python sum of `one_time_cost_lines[]`, and any unresolved clash (`clash_volume_mm3 > 0`) OR `risk_score >= 70` deterministically forces `recommendation = "HOLD"`.

---

### User Story 2 - Manager Comments, Send Back to Design Engineer & Submit to CCB (Priority: P1)

After reviewing Role 1 evidence, 3D geometry, and Role 2 outputs, the Engineering Manager adds review comments, and explicitly chooses to either **Send Back to Design Engineer** (requiring a non-empty comment) or **Approve & Submit to Chief Engineer / CCB** (available when `ROLE2_READY`).

**Acceptance Scenarios**:

1. **Given** `engineering_manager` posts a comment via `POST /api/ecrs/{id}/manager-comments`, **When** non-empty, **Then** it is stored immutably and returned in `manager_comments[]`; **When** blank/whitespace, **Then** API returns `422`.
2. **Given** `engineering_manager` calls `POST /api/ecrs/{id}/return-to-design-engineer`, **When** comment is empty, **Then** API returns `422`; **When** non-empty, **Then** status transitions to `RETURNED_TO_DESIGN_ENGINEER`, `assigned_role` becomes `design_engineer`, and `last_return_comment` displays prominently on Role 1's dashboard & detail view.
3. **Given** an ECR in `ROLE2_READY`, **When** `engineering_manager` calls `POST /api/ecrs/{id}/submit-to-ccb`, **Then** status transitions to `SUBMITTED_TO_CCB`, `assigned_role` becomes `chief_engineer`, and an immutable audit entry is recorded.
4. **Given** an ECR returned by CCB (`RETURNED_TO_MANAGER`), **When** `engineering_manager` re-runs Role 2 and submits again, **Then** the rework loop (`RETURNED_TO_MANAGER -> ROLE2_RUNNING -> ROLE2_READY -> SUBMITTED_TO_CCB`) succeeds while preserving prior revision runs.

---

### User Story 3 - Enforce Role 2 RBAC & CSRF Origin Security (Priority: P1)

All Role 2 mutating endpoints enforce authentication (`401`), `Origin` validation (`403`), and `engineering_manager`-only authorization (`403`).

**Acceptance Scenarios**:

1. **Given** `design_engineer` or `chief_engineer` calls `/run-role2`, `/manager-comments`, `/return-to-design-engineer`, or `/submit-to-ccb`, **When** checked server-side, **Then** API returns `403`.
2. **Given** a mutating request with an invalid `Origin` header, **When** checked server-side, **Then** API returns `403`.

---

### User Story 4 - Dedicated Manager Dashboard & Click-to-Detail View (Priority: P2)

The Engineering Manager lands on `/manager/dashboard` backed by live ECR records from `GET /api/ecrs`. Clicking any ECR row opens `/manager/ecrs/:id` featuring:
- Role 2 status, `assigned_role`, and queue metadata
- `RETURNED_TO_MANAGER` banner showing the CCB return comment when applicable
- Read-only Role 1 summary (Change Request + CAD/BOM metrics + preliminary risk score)
- Embedded read-only Babylon.js **car design 3D model** (`CarModelSlot`)
- 3 styled AntD tabs (**Supplier**, **Manufacturing**, **Cost & Risk** with bold `HOLD`/`PROCEED` badge, risk slider/bar, and cost breakdown)
- **Manager Comment Box**, **Send Back to Design Engineer** button, and **Approve & Submit to Chief Engineer / CCB** CTA

## Requirements *(mandatory)*

- **FR-001**: Implement `SupplierAgent` separating Tier 1 and Tier 2 suppliers, flagging single-source alerts, reporting lead times and PPAP timelines from DB/RAG data, and recording unknowns in `data_gaps[]` with zero hallucinated supplier names.
- **FR-002**: Implement `ManufacturingAgent` identifying production lines, tooling changes, fixture changes, and validation requirements with strict exclusion of `"Coordinate with relevant department owners"`.
- **FR-003**: Implement pure Python `risk_calculator.py` computing exact `total_one_time_cost_usd` sums, weighted risk score (`0–100`) with 4 transparent components, and deterministic forced-`HOLD` rule (`clash_volume_mm3 > 0` OR `risk_score >= 70`).
- **FR-004**: Implement `CostRiskAgent` consuming Role 1 + Role 2 outputs and enforcing Python-computed totals and forced-`HOLD` decisions.
- **FR-005**: Extend `AgentOrchestrator` with `run_role2()` executing `SupplierAgent` and `ManufacturingAgent` then `CostRiskAgent`, persisting immutable `agent_runs`, and rolling back cleanly from `ROLE2_RUNNING` on failure.
- **FR-006**: Expose `POST /api/ecrs/{id}/run-role2`, `POST /api/ecrs/{id}/manager-comments`, `POST /api/ecrs/{id}/return-to-design-engineer`, and `POST /api/ecrs/{id}/submit-to-ccb` restricted to `engineering_manager` with Origin validation and `422` validation on blank required comments.
- **FR-007**: Reuse existing `ecr_records`, `agent_runs`, and `workflow_transitions` tables with zero breaking schema migrations.
- **FR-008**: Build `EngineeringManagerDashboard`, `Role2EcrDetailPage` (`/manager/ecrs/:id`), and `EcrRole2Tabs` following the existing AntD + Tailwind + Montserrat design system.
- **FR-009**: Include automated tests for multi-tier & single-source suppliers, excluded-phrase negative assertion across prompts/schemas/outputs/UI, exact cost arithmetic, forced-`HOLD` logic, empty-comment `422`, send-back-to-DE routing, RBAC `403`, Origin `403`, and rework re-run (`RETURNED_TO_MANAGER -> ROLE2_READY -> SUBMITTED_TO_CCB`).

## Out of Scope

- Role 3 CCB decision, editable comments, and PDF/MD report export (`BL-009`, `BL-010`).
- Automated email alerts on phase completion.
