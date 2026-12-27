# BL-009: Role 3 CCB Full-Document Review, Comments & Routing

| Field | Value |
|---|---|
| **Number** | BL-009 |
| **Title** | Role 3 CCB Full-Document Review, Comments & Routing |
| **Type** | feature |
| **Domain** | CCB Review & Workflow |
| **Wave** | 5 |
| **Depends On** | BL-006, BL-008 |

## Description

Delivers the complete **Role 3 (`chief_engineer` / CCB Approver)** review experience. Displays the **entire consolidated ECR impact document** (all 5 agent outputs, interactive Babylon.js 3D clash/heatmap preview link/embed, automated fix suggestions, BOM & Tier 1/2 supplier impacts, manufacturing impacts, cost/risk recommendation, and revision timeline).

Gives the Chief Engineer:
1. **Access to add and update review comments** after review (preserving audit trail with `is_edited` + timestamp).
2. **Explicit choice to send the ECR back to either Design Engineer (`design_engineer`) OR Engineering Manager (`engineering_manager`)**, or issue final **Approve / Hold / Reject** disposition.

## User Story

As a Chief Engineer / CCB Approver (`chief_engineer`), I want to review the entire consolidated engineering change document in one place, update my review comments, and decide whether to approve, hold, reject, or send it back specifically to either the Design Engineer or the Engineering Manager.

## Acceptance Criteria

- Given `chief_engineer` views the **dedicated CCB ECR status dashboard** (`/ccb/dashboard`) and clicks any ECR row, when `/ccb/ecrs/:id` opens, then a single unified document view displays all 7 sections cleanly including the **interactive car design 3D model** (`BL-006`, read-only): (1) Executive Summary, (2) Change Request, (3) CAD/BOM + 3D clash/heatmap & fix suggestions, (4) Supplier Tier 1/2 & PPAP, (5) Manufacturing (excluding *"Coordinate with relevant department owners."*), (6) Cost & Risk + `HOLD`/`PROCEED`, and (7) Decision & Revision Audit Timeline.
- Given `chief_engineer` writes a comment (overall or section-specific), when clicking **Edit Comment** (`PATCH /api/ccb/ecrs/{id}/comments/{comment_id}`), then the updated comment persists across reload, displays an `Edited` badge with timestamp, and records the prior value in audit history.
- Given `chief_engineer` selects **Send Back**, when submitting the decision modal, then an explicit radio selector (`.custom-radio-group`) forces choosing **either**:
  - `Send back to Design Engineer (Role 1)` → sets status `RETURNED_TO_DESIGN_ENGINEER`, `assigned_role = design_engineer`, OR
  - `Send back to Engineering Manager (Role 2)` → sets status `RETURNED_TO_MANAGER`, `assigned_role = engineering_manager`.
  - Empty comments are rejected with `422`.
- Given `chief_engineer` chooses **Approve** on an ECR where Cost & Risk recommended `HOLD` (or an unresolved clash exists), when clicked, then UI & API require an explicit override acknowledgment checkbox + justification comment.
- Given `design_engineer` or `engineering_manager` attempts to call CCB comment-update or decision endpoints, when checked server-side, then API returns `403`.
- Given a returned ECR is reworked and re-submitted, when viewed by CCB, then revision increments and prior comments remain clearly tagged to the earlier revision.

## Definition of Done

- [ ] DB: Alembic migration creating `ccb_comments` (with edit audit history) and `ccb_decisions`.
- [ ] BE: Endpoints `GET /api/ccb/queue`, `GET /api/ccb/ecrs/{id}`, `POST /api/ccb/ecrs/{id}/comments`, `PATCH /api/ccb/ecrs/{id}/comments/{comment_id}`, `POST /api/ccb/ecrs/{id}/decision` (strictly `chief_engineer` for writes).
- [ ] FE: `ChiefEngineerDashboard` (`/ccb/dashboard`) with queue table (`.custom-table-style`, `#f8f8f8` selected row), full-document collapsible/jump-nav view, embedded/linked `BabylonCadViewer` (`readOnly`), inline comment editor (`Add`/`Edit`), sticky action bar with **Approve / Hold / Reject / Send Back (Design Engineer vs Manager)** + `.ant-popconfirm-buttons`, and cross-role revision timeline.
- [ ] Tests: RBAC `403` checks, comment create/edit audit persistence, empty-comment `422`, both send-back targets routing to exact queues, override safeguard on `HOLD` ECRs, and multi-revision loop test.

## Out of Scope

- PDF / Markdown downloadable report generation — `BL-010` (Wave 5).
- Email notifications when sent back or approved (Future Scope).

## Open Questions / Assumptions

- Previous revision comments stay read-only once a new revision is submitted, while active revision comments remain editable by `chief_engineer`.

## Additional Notes

- Directly fulfills: *"for role 3 he has the access to update the comments after review and choice to send it to either design engineer or manager"*.

## Technical Requirements

**Frontend:** `frontend/src/pages/ChiefEngineerDashboard.*`, `frontend/src/components/CcbDocumentView.*`, `frontend/src/components/CcbCommentEditor.*`, `frontend/src/components/CcbDecisionBar.*`, `frontend/src/services/ccbApi.*`.

**Backend:** `backend/app/routes/ccb.py`, `backend/app/services/ccb_service.py`, `backend/app/models/ccb.py`, `backend/app/schemas/ccb.py`.

**Database:** `ccb_comments`, `ccb_decisions` in `ford_forge`.

## Isolation Notes

Owns `/ccb/dashboard`, `/api/ccb/*`, and comment/decision audit tables. Supplies complete decision state consumed by `BL-010` report export.
