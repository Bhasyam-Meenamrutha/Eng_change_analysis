# BL-008: Role 2 Pipeline — Supplier, Manufacturing & Cost/Risk Agents

| Field | Value |
|---|---|
| **Number** | BL-008 |
| **Title** | Role 2 Pipeline — Supplier, Manufacturing & Cost/Risk Agents |
| **Type** | feature |
| **Domain** | AI Agents (Role 2) |
| **Wave** | 4 |
| **Depends On** | BL-007 |

## Description

Completes the **5-agent pipeline** by adding **Role 2 (`engineering_manager` / Lead Reviewer)** agents running on Google ADK + Vertex AI (`gemini-3-flash-preview`), **Manager comments with Send Back to Design Engineer OR Approve & Submit to Chief Engineer / CCB**, and the dedicated **Manager ECR status dashboard** (click any ECR row to open its full Role 2 detail view with embedded **car design 3D model**):
1. **Supplier Agent** — identifies affected **Tier 1 and Tier 2 suppliers**, single-source dependencies, lead times, and PPAP timelines.
2. **Manufacturing Agent** — identifies affected production lines, tooling, fixtures, and validation requirements. *(**Explicit exclusion:** Do **NOT** include "Coordinate with relevant department owners." anywhere in prompts, schemas, outputs, UI, or fixtures.)*
3. **Cost & Risk Agent** — estimates tooling, fixture, validation, inventory obsolescence, scrap, and unit piece-price delta; computes a **deterministic** weighted risk score (`0–100`) in Python; and recommends **`HOLD` or `PROCEED`**.

## User Story

As an Engineering Manager / Lead Reviewer (`engineering_manager`), I want a dedicated dashboard to review incoming ECR details, run Supplier, Manufacturing, and Cost & Risk agents, inspect the car 3D model, add comments, and either **send the ECR back to the Design Engineer** or **approve and submit it to the Chief Engineer / CCB**.

## Acceptance Criteria

- Given an ECR in `SUBMITTED_TO_MANAGER` or `RETURNED_TO_MANAGER`, when `engineering_manager` triggers `POST /api/ecrs/{id}/run-role2`, then **Supplier Agent** and **Manufacturing Agent** execute using `BL-007` outputs + `BL-004` RAG context, followed by **Cost & Risk Agent**, persisting all 3 runs in `agent_runs` and setting status `ROLE2_READY`.
- Given **Supplier Agent** outputs, when checked, then it explicitly separates **Tier 1** and **Tier 2** suppliers, highlights every impacted single-source supplier, reports PPAP timelines from retrieved data, and lists unknowns inside `data_gaps[]` (zero invented supplier names).
- Given **Manufacturing Agent** prompts, schemas, outputs, fixtures, and UI components, when scanned case-insensitively, then the excluded phrase **`"Coordinate with relevant department owners"` MUST NOT appear anywhere**.
- Given **Cost & Risk Agent**, when computing totals and recommendations, then `total_one_time_cost_usd` equals the exact Python sum of cost lines, and **unresolved `CRITICAL` CAD clash (`clash_volume_mm3 > 0`) or `risk_score >= 70` deterministically forces `recommendation = "HOLD"`**.
- Given `engineering_manager` adds a review comment (`POST /api/ecrs/{id}/manager-comments`), when clicking **Send Back to Design Engineer** (`POST /api/ecrs/{id}/return-to-design-engineer`), then a non-empty comment is required (`422` if empty), status transitions to `RETURNED_TO_DESIGN_ENGINEER`, `assigned_role = design_engineer`, and the comment appears prominently on Role 1's dashboard & detail view.
- Given `design_engineer` tries to call `/run-role2`, `/return-to-design-engineer`, or `/submit-to-ccb`, when checked server-side, then API returns `403`.
- Given the **dedicated Manager ECR status dashboard** (`/manager/dashboard`), when rendered, then clicking any ECR row opens `/manager/ecrs/:id` showing Role 2 status & queue, `RETURNED_TO_MANAGER` banner with CCB comment, read-only Role 1 summary, embedded **car design 3D model** (`BL-006`, read-only), 3 styled AntD tabs (**Supplier**, **Manufacturing**, **Cost & Risk** with bold `HOLD`/`PROCEED` badge & risk slider/bar), **Manager Comment Box**, **Send Back to Design Engineer** button, and **Approve & Submit to Chief Engineer / CCB** CTA.

## Definition of Done

- [ ] BE: `SupplierAgent`, `ManufacturingAgent` (with negative-assertion test for excluded phrase), `CostRiskAgent` (deterministic cost & risk calculator + forced-`HOLD` rule), plus endpoints `POST /api/ecrs/{id}/run-role2`, `POST /api/ecrs/{id}/manager-comments`, `POST /api/ecrs/{id}/return-to-design-engineer`, and `POST /api/ecrs/{id}/submit-to-ccb` (`engineering_manager` only).
- [ ] FE: Dedicated `EngineeringManagerDashboard` status queue + click-to-detail route `/manager/ecrs/:id` (`.custom-table-style`, `.ant-tabs-ink-bar`, `.trapezoid`/`.trapezoidd`, `.ant-statistic-content-value`, `.typing-indicator`) with embedded **car 3D model**, Manager comments, **Send Back to Design Engineer**, and **Approve & Submit to CCB**.
- [ ] Tests: Multi-tier & single-source supplier evals, negative phrase assertion across prompts/outputs/UI, exact cost arithmetic & forced-`HOLD` unit tests, Manager comment + empty-comment `422` + send-back-to-DE routing tests, RBAC `403` tests, and rework re-run test (`RETURNED_TO_MANAGER → ROLE2_READY → SUBMITTED_TO_CCB`).

## Out of Scope

- Role 3 CCB decision, comment editing, and report export — `BL-009` & `BL-010` (Wave 5).
- Automated email alerts on phase completion (Future Scope).

## Open Questions / Assumptions

- Cost defaults/rates come from uploaded BOM/reference documents (`BL-003`); any missing rates surface clearly in `assumptions[]` / `data_gaps[]`.

## Additional Notes

- Explicitly enforces user requirement: *"in role 2 remove this point Coordinate with relevant department owners."*

## Technical Requirements

**Frontend:** `frontend/src/pages/EngineeringManagerDashboard.*`, `frontend/src/components/EcrRole2Tabs.*`.

**Backend:** `backend/app/agents/{supplier_agent,manufacturing_agent,cost_risk_agent}.py`, `backend/app/services/risk_calculator.py`, extends `backend/app/routes/ecrs.py`.

**Database / Infra:** Reuses `ecr_records`, `agent_runs`, `workflow_transitions` in `ford_forge`; Vertex AI `gemini-3-flash-preview`.

## Isolation Notes

Completes the full 5-agent pipeline and Manager workspace. Cleanly hands off `SUBMITTED_TO_CCB` packages to `BL-009`.
