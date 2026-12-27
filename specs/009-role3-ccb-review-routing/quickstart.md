# Quickstart Validation Guide: BL-009 (Role 3 CCB Review, Comments & Routing)

## Prerequisites
- Local `APP_ENV=dev` with `backend\.venv` (CPython 3.12 via `uv`) and `frontend/node_modules` installed.
- Database migration chain at `0005_ccb_comments_and_decisions` (on SQLite `backend/local_dev.db` automatically via lifespan `create_all`, and verified against PostgreSQL offline SQL via Alembic).

## Automated Verification Commands

### 1. Backend tests (migration head + RBAC + comment audit + dual send-back + override gate + rework loop)
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_db_migration.py backend\tests\test_ccb_review.py -v
```
Expected: all tests pass; Alembic single head asserts `0005_ccb_comments_and_decisions` and generates `CREATE TABLE ccb_comments` and `CREATE TABLE ccb_decisions`.

### 2. Full backend regression suite
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```
Expected: 100% pass with zero regressions across `BL-001`–`BL-008`.

### 3. Frontend unit/component tests & production build
```powershell
cd frontend; npm test -- --run; npm run build
```
Expected: `CcbReview.test.jsx` and all prior suites pass; `vite build` succeeds cleanly.

## Manual End-to-End Scenarios
1. **Queue & 7-Section View**: Sign in as `chief_engineer`, confirm `/ccb/dashboard` opens defaulting to **Awaiting CCB Action**, click a `SUBMITTED_TO_CCB` ECR, and verify all 7 sections render including the embedded read-only 3D car model and zero occurrences of `"Coordinate with relevant department owners."`.
2. **Comment Create & Edit Audit**: Add a section-specific comment (e.g., `cost_risk`), click **Edit**, update wording, reload, verify `Edited` badge + timestamp + expandable prior-value history. Sign in as `design_engineer` or `engineering_manager` on the same ECR and confirm the current comment wording is visible read-only with no edit history and no edit button.
3. **Two-Target Send Back**: Select **Send Back**, confirm empty comment is rejected, send one ECR to **Design Engineer** (`RETURNED_TO_DESIGN_ENGINEER`) and verify it appears on Role 1's dashboard with the return banner; send another to **Engineering Manager** (`RETURNED_TO_MANAGER`) and verify it appears on Role 2's dashboard with the return banner.
4. **Override Safeguard**: Open a `HOLD`-recommended or clashing ECR, click **Approve**, verify submission is blocked until both the override acknowledgment checkbox and justification comment are supplied, then approve and verify the override flag is recorded in the decision timeline.
5. **Post-Review Comment Edit & Rework Revision Lock**: Confirm active-revision comments remain editable after `ON_HOLD`/`APPROVED`/`REJECTED`. After a returned ECR is reworked (`v1 -> v2`) and re-submitted to CCB, verify `v1` comments stay tagged `v1` and read-only while `v2` comments can be added and edited.
