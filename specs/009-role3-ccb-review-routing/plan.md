# Implementation Plan: Role 3 CCB Full-Document Review, Comments & Routing

**Branch**: `009-role3-ccb-review-routing` | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/009-role3-ccb-review-routing/spec.md`

## Summary

Implement the complete **Role 3 (`chief_engineer` / CCB Approver)** review workflow and dashboard (`BL-009`) on top of the existing `BL-006` Babylon.js viewer, `BL-007` Role 1 agents, and `BL-008` Role 2 agents:

1. **Database & Alembic Migration (`0005_ccb_comments_and_decisions`)**: Add `ccb_comments` (with `is_edited`, `edit_history_json`, `section_key`, `revision`, `updated_at`) and `ccb_decisions` (immutable disposition records capturing `decision`, `target_role`, `comment`, `override_acknowledged`, `override_reason`, `from_status`, `to_status`) tables referencing `ecr_records.id`.
2. **Backend Service & Routes (`/api/ccb/*`)**: Add `ccb_service.py`, `models/ccb.py`, `schemas/ccb.py`, and `routes/ccb.py` providing:
   - `GET /api/ccb/queue` (all pipeline ECRs with bucket filter `awaiting_ccb`, `returned`, `finalized`, `all`)
   - `GET /api/ccb/ecrs/{id}` (full 7-section `ConsolidatedEcrPackage` including all 5 agent outputs, CAD/heatmap reference, fix decisions, Manager comments, CCB comments with full edit history, CCB decisions, and cross-role transitions)
   - `POST /api/ccb/ecrs/{id}/comments` (add overall or section-specific comment on active revision)
   - `PATCH /api/ccb/ecrs/{id}/comments/{comment_id}` (edit active-revision comment even after `ON_HOLD`/`APPROVED`/`REJECTED`; locked as `409` if `comment.revision != ecr.revision`; appends immutable entry to `edit_history_json`)
   - `POST /api/ccb/ecrs/{id}/decision` (`APPROVE`, `HOLD`, `REJECT`, `SEND_BACK_TO_DESIGN_ENGINEER`, `SEND_BACK_TO_MANAGER` reusing `workflow_service.transition_ecr`, enforcing mandatory comments `422`, and deterministic `HOLD`/clash override gate `422`)
   - Expose read-only `ccb_comments` (**current wording only**, zero `edit_history`) on existing `GET /api/ecrs/{id}` so Role 1 & Role 2 satisfy Clarifications Q2.
3. **Frontend CCB UI**: Upgrade `ChiefEngineerDashboard.jsx` from preview data to live `/api/ccb/queue` with queue filter tabs (`Awaiting CCB Action` default, `Returned`, `Finalized`, `All`). Replace the `/ccb/ecrs/:id` placeholder in `App.jsx` with `Role3EcrDetailPage.jsx` hosting `CcbDocumentView.jsx` (7 jump-nav sections + embedded read-only `CarModelSlot` / `BabylonCadViewer`), `CcbCommentEditor.jsx` (add/edit inline + `Edited` badge + timestamp + expandable audit history), and `CcbDecisionBar.jsx` (sticky bar with `Approve`, `Hold`, `Reject`, `Send Back` modal featuring `.custom-radio-group` for Design Engineer vs. Engineering Manager and `.ant-popconfirm-buttons`, plus override acknowledgment checkbox + justification when `HOLD` or clashing). Add read-only CCB comments display (current wording only) to `Role1EcrDetailPage.jsx` and `Role2EcrDetailPage.jsx`.

## Technical Context

**Language/Version**: Python 3.12 (FastAPI, SQLAlchemy 2.x, Alembic, Pydantic v2); JavaScript / React 18 (Vite)
**Primary Dependencies**: Existing backend (`fastapi`, `sqlalchemy`, `alembic`, `pydantic`) and frontend (`antd` v5, Tailwind CSS, `@babylonjs/core`, `@babylonjs/loaders`, `vitest`, `@testing-library/react`). Zero new packages required.
**Storage**: SQLAlchemy dialect-portable tables (`ccb_comments`, `ccb_decisions`) working identically on SQLite (`APP_ENV=dev`) and Cloud SQL PostgreSQL 16 (`APP_ENV=development`).
**Testing**: Backend `pytest` (`backend/tests/test_ccb_review.py` + updated `backend/tests/test_db_migration.py`); Frontend `vitest` (`frontend/src/components/__tests__/CcbReview.test.jsx`).
**Target Platform**: Local `APP_ENV=dev` (SQLite + local disk) and GCP Cloud Run `APP_ENV=development` (Cloud SQL PG16 + GCS + Secret Manager).
**Project Type**: Full-stack web application (`backend/` + `frontend/`).
**Performance Goals**: Single-query/indexed package assembly (`<500ms` local, `<1.5s` cloud excluding external 3D `.glb` fetch); zero extra LLM calls during CCB review or comment editing.
**Constraints**:
- Preserve all 12 workflow states already declared in `backend/app/services/workflow_service.py` (`ALLOWED_TRANSITIONS`).
- Preserve hard exclusion of `"Coordinate with relevant department owners."` everywhere (including CCB Manufacturing section & fixtures).
- Single `APP_ENV` variable switch; zero edits to `infra/` or `.gitlab-ci.yml`.
- Preserve read-only Babylon.js `CarModelSlot` lifecycle & disposal on unmount.
**Scale/Scope**: POC covering 6 automotive parts, 3 roles, up to hundreds of ECRs with multi-revision rework loops and ordered audit histories.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle / Rule | Status | Notes |
|---|---|---|
| I. Product Scope (6 parts only) | PASS | CCB displays whatever `part_id` / `scope_status` exists; out-of-scope requests flagged clearly; no extra parts introduced. |
| II. Auth, Origin & RBAC Security | PASS | All `/api/ccb/*` routes enforce `401` unauth, `403` non-`chief_engineer`, and `validate_request_origin` (`403`) on `POST`/`PATCH`. Lower-role comment exposure strips `edit_history`. |
| III. Role 3 Workflow & Mandatory Features | PASS | 7-section unified doc, read-only 3D car model, add/edit active-revision comments with audit trail, explicit 2-target Send Back radio, Approve/Hold/Reject with `HOLD`/clash override safeguard, dashboard click-to-detail, shared RAG chat drawer via `AppShell`. |
| III (Hard Exclusion). Role 2 Phrase Ban | PASS | Manufacturing section & negative-assertion test verify `"Coordinate with relevant department owners."` never appears. |
| IV. Deterministic Accuracy | PASS | Clash check (`clash_volume_mm3 > 0`), `HOLD` recommendation gate, and cost/risk totals come strictly from deterministic persisted Role 1/2 records; CCB never uses an LLM to override or recompute them. |
| V. Spec-Driven & Testing Discipline | PASS | Focused strictly on `BL-009` boundaries; tests cover RBAC `401`/`403`, Origin `403`, comment edit audit, old-revision lock `409`, empty `422`, both send-back routes, override gate `422`/success, multi-revision loop, and excluded-phrase ban. |
| Infra & CI/CD Preservation | PASS | Zero changes to `infra/` or `.gitlab-ci.yml`; Alembic `0005` maintains single linear head for `engineering-change-analysis-migrate`. |
| Frontend Design System | PASS | Reuses Montserrat, Tailwind tokens (`primary`, `secondary`, `border`, `background2`, `background3`, `muted`), `.custom-table-style`, `#f8f8f8` selected row, `.custom-radio-group`, `.ant-popconfirm-buttons`, custom notification icons. |

**Post-Design Re-Check**: PASS — no violations or justified exceptions.

## Project Structure

### Documentation (this feature)

```text
specs/009-role3-ccb-review-routing/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── checklists/
│   └── requirements.md
└── contracts/
    └── openapi.yaml
```

### Source Code (repository root)

```text
backend/
├── alembic/versions/
│   └── 0005_ccb_comments_and_decisions.py   # New migration (head -> 0005)
├── app/
│   ├── main.py                              # Mount ccb.router
│   ├── models/
│   │   ├── __init__.py                      # Export CcbComment, CcbDecision
│   │   └── ccb.py                           # New SQLAlchemy models
│   ├── schemas/
│   │   └── ccb.py                           # New Pydantic request/response schemas
│   ├── agents/
│   │   └── schemas.py                       # Add ccb_comments (public/current-only) to EcrDetailResponse
│   ├── services/
│   │   └── ccb_service.py                   # Queue, consolidated package, comment edit, decision + override logic
│   └── routes/
│       ├── ccb.py                           # New /api/ccb/* router (strictly chief_engineer)
│       └── ecrs.py                          # Populate public ccb_comments (no edit_history) on GET /api/ecrs/{id}
└── tests/
    ├── test_db_migration.py                 # Update head assertion to 0005 + new table SQL checks
    └── test_ccb_review.py                   # New comprehensive BL-009 test suite

frontend/src/
├── App.jsx                                  # Replace EcrDetailPlaceholderPage at /ccb/ecrs/:id with Role3EcrDetailPage
├── services/
│   └── ccbApi.js                            # Typed API wrapper for /api/ccb/*
├── components/
│   ├── CcbCommentEditor.jsx                 # Add/edit comments, Edited badge, timestamp, audit history drawer/collapse
│   ├── CcbDecisionBar.jsx                   # Sticky bar, Send Back radio modal, override gate modal
│   ├── CcbDocumentView.jsx                  # 7-section unified view + quick jump nav + read-only CarModelSlot
│   └── __tests__/
│       └── CcbReview.test.jsx               # Vitest component & interaction tests
└── pages/
    ├── ChiefEngineerDashboard.jsx           # Upgraded live /api/ccb/queue dashboard with filter tabs
    ├── Role3EcrDetailPage.jsx               # New page for /ccb/ecrs/:id
    ├── Role1EcrDetailPage.jsx               # Display read-only CCB comments (current wording only)
    └── Role2EcrDetailPage.jsx               # Display read-only CCB comments (current wording only)
```

**Structure Decision**: Matches the exact file layout specified in `backlog/wave5/BL-009-role3-ccb-review-comments-and-routing.md` and mirrors `Role1EcrDetailPage.jsx` / `Role2EcrDetailPage.jsx` conventions.

## Complexity Tracking

No constitution violations; zero extra abstractions beyond the existing service/route/model layering.
