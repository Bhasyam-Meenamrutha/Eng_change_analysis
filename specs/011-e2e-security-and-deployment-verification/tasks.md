# Tasks: E2E Integration, Security & Deployed Cloud Run Verification

**Input**: Design documents from `specs/011-e2e-security-and-deployment-verification/`
**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/verification-matrix.md](contracts/verification-matrix.md), [quickstart.md](quickstart.md)

**Tests**: Core deliverable of `BL-011` (`SEC-01`–`SEC-07`, `E2E-01`, `DEP-01`, `AUD-01`).

**Organization**: Grouped by user story (`US1`–`US3`) with explicit citations to `data-model.md` (`ReleaseVerificationRecord`).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Maps to user stories in `spec.md` (`US1`, `US2`, `US3`)

---

## Phase 1: Setup

**Purpose**: Ensure test package layout exists cleanly without touching production runtime code or infra.

- [X] T001 Confirm `backend/tests/security/` and `backend/tests/e2e/` directories exist (created automatically with test files) and verify `frontend/dist/` is freshly built for secret-scan inspection

---

## Phase 2: User Story 1 - Comprehensive Security & Access-Control Verification (Priority: P1) 🎯 MVP

**Goal**: Exhaustively verify dynamic unauthenticated `401`, spoofed `Origin` `403`, cross-role RBAC `403`, RAG ACL isolation, path traversal & `413`/`415`, frontend bundle secret hygiene, and repo-wide excluded-phrase ban.

**Independent Test**: `pytest backend/tests/security/test_rbac_and_origin.py -v` passes 100%.

- [X] T002 [P] [US1] Create `backend/tests/security/test_rbac_and_origin.py` implementing `SEC-01` (dynamic `app.routes` probe asserting `401` on every `/api/*` route except `/api/health` and `/api/auth/login`), `SEC-02` (spoofed `Origin` `403` across `documents`, `chat`, `cad`, `ecrs`, `ccb`), `SEC-03` (cross-role `403` matrix across all 3 roles), `SEC-04` (RAG ACL isolation against restricted document), `SEC-05` (path traversal, null byte, `415` disallowed MIME, `413` oversized upload), `SEC-06` (`frontend/dist/` & `.env.example` secret scan without printing secret values), and `SEC-07` (repo-wide excluded-phrase ban)

---

## Phase 3: User Story 2 - Full Three-Role End-to-End Rework Journey (Priority: P1)

**Goal**: Prove uninterrupted integration across Waves 1–5 from initial `v1` upload through `v2 -> v3` rework loops, RAG chat, CAD `.glb` fetch, HITL fix review, Manager send-back, CCB comment edit, both CCB send-back targets, final disposition (with override if required), and PDF/MD export under `reports/`.

**Independent Test**: `pytest backend/tests/e2e/test_full_ecr_flow.py -v` passes 100%.

- [X] T003 [P] [US2] Create `backend/tests/e2e/test_full_ecr_flow.py` implementing `E2E-01` on **Front Splitter (`PART-FSP-003`)**: Role 1 (`v1`, RAG chat citation + diff, Role 1 agents, `.glb` asset fetch, HITL fix, `v2` revision upload, submit to Manager) → Role 2 (RAG chat, Role 2 agents, comment, send back to DE, resubmit, submit to CCB) → Role 3 (7-section package, add & edit comment, send back to Manager, resubmit, send back to DE, `v3` rework, confirm `v2` comment locked `409`, final approve w/ override if needed, export PDF + MD to `reports/`, download latest, verify zero excluded phrases and zero leaked prior-draft comment wording)

---

## Phase 4: User Story 3 - Deployment Contracts, Dependency Audits & Release Sign-Off (Priority: P2)

**Goal**: Statically verify infra/CI contracts, run available dependency vulnerability audits transparently, and emit the honest release verification record (`docs/RELEASE_VERIFICATION.md`).

**Independent Test**: `pytest backend/tests/security/test_deployment_contracts.py -v` passes and `docs/RELEASE_VERIFICATION.md` accurately separates local `PASS` from live GCP/CI `PENDING`.

- [X] T004 [P] [US3] Create `backend/tests/security/test_deployment_contracts.py` implementing `DEP-01`: assert `infra/cloud_run.tf` sets `APP_ENV = "development"`, port `8080`, and `tarun-session-key`; `cloudbuild.yaml` declares `_BACKEND_IMAGE`/`_FRONTEND_IMAGE`; `cad_engine/cloudbuild.yaml` declares `_RUN_REPRO_CHECK` with build context `.`; `backend/Dockerfile` & `frontend/Dockerfile` expose/listen on `8080`; `bigquery_audit.py` matches exact 6 columns of `tarun_chat.messages`; and `.gitignore` excludes `.env`, `*.tfstate*`, `*.tfvars`, and service account JSON keys
- [X] T005 [US3] Run full backend `pytest` suite (`backend/tests`), frontend `npm test -- --run`, `npm run build`, `npm audit --json` (frontend), and check `pip_audit` availability (backend) per `quickstart.md`
- [X] T006 [US3] Author `docs/RELEASE_VERIFICATION.md` documenting every section of `data-model.md` (`ReleaseVerificationRecord.Local Automated Test Suites`, `ReleaseVerificationRecord.Security Matrix`, `ReleaseVerificationRecord.Static Deployment Contracts`, `ReleaseVerificationRecord.Dependency Audits`, `ReleaseVerificationRecord.Live Cloud Run / GitLab CI Gates`, `ReleaseVerificationRecord.Sign-Off Metadata`) with exact results and runnable live Cloud Run / GitLab CI verification commands (marking unexecuted GCP/CI items `PENDING`)

---

## Phase 5: Closeout

- [X] T007 Update `specs/011-e2e-security-and-deployment-verification/checklists/requirements.md` final outcome verification checkbox once all tests and release doc complete

---

## Dependencies & Execution Order

- **Phase 1 (T001)** → **Parallel test creation (`T002`, `T003`, `T004`)** → **Full execution & audits (`T005`)** → **Sign-off doc (`T006`)** → **Checklist closeout (`T007`)**
