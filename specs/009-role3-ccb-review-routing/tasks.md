# Tasks: Role 3 CCB Full-Document Review, Comments & Routing

**Input**: Design documents from `specs/009-role3-ccb-review-routing/`
**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/openapi.yaml](contracts/openapi.yaml), [quickstart.md](quickstart.md)

**Tests**: Required by Constitution Principle V and `BL-009` Definition of Done (migration head check, RBAC `401`/`403`, Origin `403`, comment edit audit, old-revision lock `409`, empty-comment `422`, both send-back targets, override safeguard, multi-revision loop, excluded-phrase negative assertion, and frontend component tests).

**Organization**: Grouped by user story (`US1`–`US4`) with explicit `data-model.md` citations for constrained fields.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: Maps to user stories in `spec.md` (`US1`, `US2`, `US3`, `US4`)

---

## Phase 1: Setup (Shared Prerequisites)

**Purpose**: Verify baseline environment before introducing `BL-009` code (no new packages required).

- [X] T001 Confirm upstream `BL-006`, `BL-007`, and `BL-008` files exist and run baseline migration/route sanity check on `backend/alembic/versions/0004_ecr_workflow_and_agents.py` and `backend/app/services/workflow_service.py`

---

## Phase 2: Foundational (Blocking Database, Models & Schemas)

**Purpose**: Shared persistence layer, migration, Pydantic contracts, and API client wrapper required by all user stories.

**⚠️ CRITICAL**: Complete Phase 2 before starting `US1`–`US4`.

- [X] T002 Create SQLAlchemy models `CcbComment` (`ccb_comments`) and `CcbDecision` (`ccb_decisions`) in `backend/app/models/ccb.py`, implementing all columns, FKs, defaults, and indexes cited in `data-model.md` (`ccb_comments.id`, `ccb_comments.ecr_id`, `ccb_comments.revision`, `ccb_comments.section_key`, `ccb_comments.comment`, `ccb_comments.is_edited`, `ccb_comments.edit_history_json`, `ccb_comments.author_username`, `ccb_comments.created_at`, `ccb_comments.updated_at`, `ccb_decisions.id`, `ccb_decisions.ecr_id`, `ccb_decisions.revision`, `ccb_decisions.decision`, `ccb_decisions.target_role`, `ccb_decisions.from_status`, `ccb_decisions.to_status`, `ccb_decisions.comment`, `ccb_decisions.override_acknowledged`, `ccb_decisions.override_reason`, `ccb_decisions.override_triggers_json`, `ccb_decisions.actor_username`, `ccb_decisions.created_at`)
- [X] T003 Export `CcbComment` and `CcbDecision` from `backend/app/models/__init__.py`
- [X] T004 Create Alembic migration `backend/alembic/versions/0005_ccb_comments_and_decisions.py` (`down_revision = "0004_ecr_workflow_and_agents"`) creating `ccb_comments` and `ccb_decisions` tables and indexes per `data-model.md`
- [X] T005 Update `backend/tests/test_db_migration.py` to assert single head `0005_ccb_comments_and_decisions` and offline SQL containing `CREATE TABLE ccb_comments` and `CREATE TABLE ccb_decisions`
- [X] T006 [P] Create Pydantic schemas in `backend/app/schemas/ccb.py` (`CcbCommentCreateRequest`, `CcbCommentUpdateRequest`, `CcbCommentEditHistoryEntry`, `CcbCommentPublicRecord`, `CcbCommentRecord`, `CcbDecisionRequest`, `CcbDecisionRecord`, `CcbQueueCounts`, `CcbQueueResponse`, `ConsolidatedEcrPackage`, `CcbDecisionResponse`) matching `contracts/openapi.yaml` and `data-model.md` (`ccb_comments.section_key`, `ccb_comments.comment`, `ccb_decisions.decision`, `ccb_decisions.target_role`, `ccb_decisions.override_acknowledged`, `CcbCommentPublicRecord`, `CcbCommentRecord`, `ConsolidatedEcrPackage`)
- [X] T007 [P] Add `ccb_comments: List[CcbCommentPublicRecord]` (current wording only, no `edit_history` per `data-model.md`) to `EcrDetailResponse` in `backend/app/agents/schemas.py`
- [X] T008 [P] Create frontend API wrapper `frontend/src/services/ccbApi.js` for `getCcbQueue`, `getCcbEcrPackage`, `addCcbComment`, `updateCcbComment`, and `submitCcbDecision` matching `contracts/openapi.yaml`

**Checkpoint**: Database schema, migration `0005`, Pydantic DTOs, and frontend API client ready.

---

## Phase 3: User Story 1 - Dedicated CCB Queue & Unified 7-Section Consolidated Review Document (Priority: P1) 🎯 MVP

**Goal**: Deliver `/ccb/dashboard` backed by live `/api/ccb/queue` (defaulting to `awaiting_ccb`) and `/ccb/ecrs/:id` displaying the unified 7-section `ConsolidatedEcrPackage` with embedded read-only Babylon.js 3D car model.

**Independent Test**: Sign in as `chief_engineer`, open `/ccb/dashboard`, confirm default **Awaiting CCB Action** filter and bucket tabs (`Returned`, `Finalized`, `All`), click an ECR row, and verify all 7 sections plus read-only 3D car model render with zero occurrences of `"Coordinate with relevant department owners."`.

### Implementation for User Story 1

- [X] T009 [US1] Implement `list_ccb_queue(db, bucket)` (returning `CcbQueueResponse` with `counts` across `awaiting_ccb`, `returned`, `finalized`, `all`), `compute_override_state(db, ecr, cad_service)` (deterministic check for `COST_RISK_HOLD` and `UNRESOLVED_CLASH` per `research.md`), and `build_consolidated_package(db, ecr, cad_service)` (assembling all 7 sections of `ConsolidatedEcrPackage` per `data-model.md`, reusing `ecrs.py` serialization helpers so `BL-010` can consume it directly) in `backend/app/services/ccb_service.py`
- [X] T010 [US1] Create `backend/app/routes/ccb.py` with `GET /api/ccb/queue` and `GET /api/ccb/ecrs/{ecr_id}` (enforcing `chief_engineer` role via `require_roles(Role.CHIEF_ENGINEER)`), and mount `ccb.router` in `backend/app/main.py`
- [X] T011 [P] [US1] Upgrade `frontend/src/pages/ChiefEngineerDashboard.jsx` from `PREVIEW_ECRS` to live `getCcbQueue(bucket)` with KPI statistics, queue filter tabs (`Awaiting CCB Action` default, `Returned`, `Finalized`, `All (incl. In Progress)`), `.custom-table-style` compact table (`#f8f8f8` selected row), risk/recommendation/cost badges, and row-click navigation to `/ccb/ecrs/:id`
- [X] T012 [P] [US1] Create `frontend/src/components/CcbDocumentView.jsx` rendering quick jump navigation / collapsible panels for all 7 sections (`Executive Summary`, `Change Request`, `CAD/BOM & 3D Evidence` with embedded `<CarModelSlot mode="readonly" />`, `Supplier Tier 1/2 & PPAP`, `Manufacturing`, `Cost & Risk + HOLD/PROCEED`, and `Decision & Revision Audit Timeline`), handling missing upstream sections gracefully with explicit data-gap badges
- [X] T013 [US1] Create `frontend/src/pages/Role3EcrDetailPage.jsx` composing `AppShell`, header status/revision/override warning banner, `CcbDocumentView`, and slots for comment editor and decision bar; replace `EcrDetailPlaceholderPage` at `/ccb/ecrs/:id` in `frontend/src/App.jsx`

**Checkpoint**: User Story 1 delivers a live, clickable CCB dashboard and full 7-section consolidated view with read-only 3D car model (MVP complete).

---

## Phase 4: User Story 2 - Add and Update Review Comments with Edit Audit History (Priority: P1)

**Goal**: Allow `chief_engineer` to add overall or section-specific comments and edit active-revision comments (including after `ON_HOLD`/`APPROVED`/`REJECTED`), preserving `is_edited`, `updated_at`, and immutable `edit_history_json`, while locking previous-revision comments read-only.

**Independent Test**: Add a section-specific comment, edit it twice, reload, and confirm updated text, `Edited` badge, timestamp, and both prior entries in audit history; confirm blank edits return `422` and prior-revision edits return `409`.

### Implementation for User Story 2

- [X] T014 [US2] Add `create_ccb_comment(db, ecr, actor_username, section_key, comment)` and `update_ccb_comment(db, ecr, comment_id, actor_username, comment)` to `backend/app/services/ccb_service.py`, enforcing `data-model.md` validation (`ccb_comments.section_key`, `ccb_comments.comment`, `409` when `comment.revision != ecr.revision`, appending `{previous_comment, edited_by, edited_at}` to `ccb_comments.edit_history_json`, setting `ccb_comments.is_edited = True`, updating `ccb_comments.updated_at`)
- [X] T015 [US2] Add `POST /api/ccb/ecrs/{ecr_id}/comments` and `PATCH /api/ccb/ecrs/{ecr_id}/comments/{comment_id}` endpoints (with `validate_request_origin` and `require_roles(Role.CHIEF_ENGINEER)`) to `backend/app/routes/ccb.py`
- [X] T016 [P] [US2] Create `frontend/src/components/CcbCommentEditor.jsx` supporting overall/section-key selection, adding new comments, inline **Edit Comment** on active-revision items (`is_editable`), `Edited` badge with updated timestamp, collapsible prior-value edit history timeline, and read-only badge for prior-revision comments
- [X] T017 [US2] Wire `CcbCommentEditor` into `frontend/src/pages/Role3EcrDetailPage.jsx` with live state refresh and custom AntD notifications

**Checkpoint**: User Stories 1 & 2 work together with persisted, auditable comment editing.

---

## Phase 5: User Story 3 - Explicit Send-Back Routing & Final Disposition with Override Safeguards (Priority: P1)

**Goal**: Provide sticky decision bar with **Approve**, **Hold**, **Reject**, and **Send Back** (mandatory radio choice between **Design Engineer** vs **Engineering Manager**), mandatory comments where required, and server+UI override acknowledgment + justification when approving `HOLD`-recommended or clashing ECRs.

**Independent Test**: Send back one ECR to Design Engineer and another to Engineering Manager (verifying exact queue routing & return banner), verify blank mandatory comments return `422`, verify approving a `HOLD`/clashing ECR is blocked until override checkbox + justification are provided, and verify approved override is recorded immutably.

### Implementation for User Story 3

- [X] T018 [US3] Implement `submit_ccb_decision(db, ecr, actor_username, decision, comment, override_acknowledged, cad_service)` in `backend/app/services/ccb_service.py`, mapping actions to `EcrStatus` via `workflow_service.transition_ecr`, persisting `CcbDecision` (`ccb_decisions.decision`, `ccb_decisions.target_role`, `ccb_decisions.from_status`, `ccb_decisions.to_status`, `ccb_decisions.comment`, `ccb_decisions.override_acknowledged`, `ccb_decisions.override_reason`, `ccb_decisions.override_triggers_json`) atomically, returning `422` on blank mandatory comments or missing override acknowledgment/justification, and `409` on illegal transitions
- [X] T019 [US3] Add `POST /api/ccb/ecrs/{ecr_id}/decision` endpoint (with `validate_request_origin` and `require_roles(Role.CHIEF_ENGINEER)`) to `backend/app/routes/ccb.py`
- [X] T020 [P] [US3] Create `frontend/src/components/CcbDecisionBar.jsx` featuring sticky bottom action bar (disabled when `!can_decide`), **Approve** modal (conditionally requiring explicit override acknowledgment checkbox + justification when `requires_override` is true), **Hold** / **Reject** modals (mandatory comment), and **Send Back** modal with `.custom-radio-group` forcing explicit selection of **Design Engineer (Role 1)** vs **Engineering Manager (Role 2)** + mandatory comment and `.ant-popconfirm-buttons`
- [X] T021 [US3] Wire `CcbDecisionBar` into `frontend/src/pages/Role3EcrDetailPage.jsx` refreshing `ConsolidatedEcrPackage` after each decision

**Checkpoint**: Full CCB disposition, two-target send-back routing, and override safeguards operational end-to-end.

---

## Phase 6: User Story 4 - Role-Based Access Protection & Multi-Revision Rework Continuity (Priority: P2)

**Goal**: Expose current-wording-only CCB comments read-only to Role 1 and Role 2 (Clarification Q2, no `edit_history`), verify strict `401`/`403` guards across `/api/ccb/*`, and ensure rework cycles increment revision while preserving tagged prior-revision comments.

**Independent Test**: Confirm `design_engineer` and `engineering_manager` receive `403` on all `/api/ccb/*` calls, receive `ccb_comments` without `edit_history` on `GET /api/ecrs/{id}`, see read-only CCB comments in their detail pages, and confirm `v1` comments stay locked after rework produces `v2`.

### Implementation for User Story 4

- [X] T022 [US4] Populate `ccb_comments` using `CcbCommentPublicRecord` (explicitly omitting `edit_history`) inside `GET /api/ecrs/{id}` response builder in `backend/app/routes/ecrs.py`
- [X] T023 [P] [US4] Render a read-only "CCB Review Comments" card (current wording, section tag, revision tag, `Edited` badge, NO edit button and NO edit history) in `frontend/src/pages/Role1EcrDetailPage.jsx` and `frontend/src/pages/Role2EcrDetailPage.jsx`

**Checkpoint**: Cross-role visibility, strict RBAC isolation, and multi-revision audit continuity complete.

---

## Phase 7: Polish, Automated Testing & Quickstart Validation

**Purpose**: Verify every requirement, constitution invariant, and design-system detail.

- [X] T024 [P] Create comprehensive backend test suite `backend/tests/test_ccb_review.py` covering: queue bucket filtering & counts (`awaiting_ccb`, `returned`, `finalized`, `all`), full 7-section `ConsolidatedEcrPackage`, `401` unauthenticated & `403` non-`chief_engineer` RBAC on all `/api/ccb/*` endpoints, `403` invalid `Origin`, comment create & repeated edit audit persistence, post-review edit allowed on `ON_HOLD`/`APPROVED`/`REJECTED`, blank comment `422`, both send-back targets updating `status`/`assigned_role`/`last_return_comment`, `HOLD`/clash override `422` & success audit persistence, illegal state transition `409`, lower-role `GET /api/ecrs/{id}` stripping `edit_history`, multi-revision rework loop locking `v1` comments (`409`), and case-insensitive negative assertion banning `"Coordinate with relevant department owners"`
- [X] T025 [P] Create frontend Vitest suite `frontend/tests/CcbReview.test.jsx` covering: `ChiefEngineerDashboard` default `Awaiting CCB Action` filter & bucket switching, `CcbDocumentView` 7 sections + read-only `CarModelSlot` + excluded-phrase ban, `CcbCommentEditor` add/edit/`Edited` badge/history expansion/read-only prior revision, and `CcbDecisionBar` Send Back radio requirement + override checkbox/justification gating
- [X] T026 Run full validation per `specs/009-role3-ccb-review-routing/quickstart.md`: backend `pytest` (`backend/tests`), frontend `npm test -- --run`, and `npm run build`
- [X] T027 Update `specs/009-role3-ccb-review-routing/checklists/requirements.md` final outcome verification checkbox once tests pass

---

## Dependencies & Execution Order

- **Phase 1 (T001)** → **Phase 2 (T002–T008)** (blocking foundation; `T006`/`T007`/`T008` run in parallel after `T002`–`T004`)
- **Phase 3 (US1: T009–T013)** → MVP complete; `T011`/`T012` run in parallel with backend `T009`/`T010`
- **Phase 4 (US2: T014–T017)** → depends on Phase 2 & `T010`/`T013`; `T016` runs in parallel with `T014`/`T015`
- **Phase 5 (US3: T018–T021)** → depends on Phase 2 & `T010`/`T013`; `T020` runs in parallel with `T018`/`T019`
- **Phase 6 (US4: T022–T023)** → depends on Phase 2 & `T014` (`T022`/`T023` parallelizable across BE/FE)
- **Phase 7 (T024–T027)** → depends on Phases 3–6 (`T024`/`T025` parallelizable)

## Parallel Example

```text
Phase 2: T006 (schemas/ccb.py) || T007 (agents/schemas.py) || T008 (services/ccbApi.js)
Phase 3: T009–T010 (BE queue/package) || T011 (ChiefEngineerDashboard) || T012 (CcbDocumentView)
Phase 4: T014–T015 (BE comment API) || T016 (CcbCommentEditor)
Phase 5: T018–T019 (BE decision API) || T020 (CcbDecisionBar)
Phase 7: T024 (pytest) || T025 (vitest)
```

## Implementation Strategy

- **MVP First**: Complete Phases 1–3 (`T001`–`T013`) to unlock the live CCB dashboard and 7-section consolidated view with read-only 3D model.
- **Full `BL-009` Slice**: Complete Phases 4–7 (`T014`–`T027`) for comment edit audit, two-target send-back, override safeguards, lower-role read-only comment view, and full automated test verification.
