# Implementation Plan: E2E Integration, Security & Deployed Cloud Run Verification

**Branch**: `011-e2e-security-and-deployment-verification` | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/011-e2e-security-and-deployment-verification/spec.md`

## Summary

Deliver the final cross-cutting verification & release sign-off package (`BL-011`) strictly honoring Clarification Q1 (Option A — zero new Playwright/Chromium downloads, honest separation between locally verified automated tests and pending live Cloud Run / GitLab CI steps):

1. **Automated Security & RBAC Suite (`backend/tests/security/test_rbac_and_origin.py`)**:
   - Dynamically enumerates every route registered on `app.routes` (`/api/*`) and asserts every endpoint except `/api/health` and `/api/auth/login` returns `401` when unauthenticated.
   - Asserts every state-changing endpoint rejects spoofed `Origin` headers with `403`.
   - Verifies full 3-role cross-role RBAC matrix (`403` for Role 1 → Role 2/3, Role 2 → Role 1/3 decision writes, Role 3 → Role 1/2 draft/pipeline mutations).
   - Verifies RAG ACL isolation (restricted `reference/`/`knowledge/` documents never leak text or citations to unauthorized roles).
   - Verifies path-traversal upload/download blocking (`..`, `/`, `\`, null bytes), disallowed extensions (`415`), and oversized upload rejection (`413`).
   - Scans `frontend/dist/` (when built) and `.env.example` for leaked dev passwords, session keys, private keys, or `AIza` / service-account tokens.
   - Scans all application code, prompts, schemas, UI copy, and fixtures case-insensitively for the excluded phrase `"Coordinate with relevant department owners."`.
2. **Full 3-Role Multi-Round E2E Test (`backend/tests/e2e/test_full_ecr_flow.py`)**:
   - Executes the complete uninterrupted journey on **Front Splitter (`PART-FSP-003`)**:
     - `design_engineer`: creates ECR (`v1`), queries RAG chat (cited BOM answer), drafts ECR edit diff, runs Role 1 agents (Change Request guidance + CAD/BOM affected parts + preliminary risk score), fetches CAD `.glb` asset, reviews HITL fix decision, uploads revised ECR (`v2`), re-runs Role 1, submits to Manager.
     - `engineering_manager`: views ECR, queries RAG chat, runs Role 2 agents (Tier 1/2 suppliers, manufacturing excluding banned phrase, deterministic cost/risk `HOLD`/`PROCEED`), records comment, sends back to Design Engineer → DE re-runs & re-submits → Manager re-runs & submits to CCB.
     - `chief_engineer`: opens 7-section `ConsolidatedEcrPackage`, adds comment, edits comment (`Edited` + audit history), sends back to Manager → Manager re-submits → sends back to Design Engineer → DE reworks (`v3`) & submits → Manager re-submits → verifies `v2` comment is locked read-only (`409`), approves (with override acknowledgment & justification if `HOLD`/clashing), exports both **PDF** (`%PDF-`, `pypdf` extracted text check) & **Markdown** to `reports/`, downloads latest, verifies zero excluded phrases and zero prior-wording draft leaks.
3. **Static Deployment & CI/CD Contract Verifier (`backend/tests/security/test_deployment_contracts.py`)**:
   - Checks `infra/cloud_run.tf` exposes `APP_ENV = "development"` (never `dev`) on backend & migrate job, `container_port = 8080`, and binds `AUTH_SESSION_SECRET` to `tarun-session-key`.
   - Checks `cloudbuild.yaml` accepts `_BACKEND_IMAGE` and `_FRONTEND_IMAGE`, `cad_engine/cloudbuild.yaml` exposes `_RUN_REPRO_CHECK` with build context `.`, `backend/Dockerfile` and `frontend/Dockerfile` expose port `8080`.
   - Checks `bigquery_audit.py` matches exact 6-column `tarun_chat.messages` schema (`created_at`, `username`, `question`, `answer`, `conversation_id`, `session_id`).
   - Checks `.gitignore` excludes `.env`, `*.tfstate*`, `*.tfvars`, and service account key JSON files.
4. **Dependency Audits & Release Sign-Off Runbook (`docs/RELEASE_VERIFICATION.md`)**:
   - Run `npm audit` (frontend) and check `pip-audit` availability (backend), documenting actual findings honestly without fabricating clean scans.
   - Author `docs/RELEASE_VERIFICATION.md` recording exact local test counts, security matrix results, excluded-phrase check, dependency audit summary, and pending live GCP Cloud Run / GitLab CI checklist (`build-image`, `verify-cad-engine`, `infra:validate`/`infra:plan`/`infra:apply`, `migrate-db`, `add-username-password-accounts`, two-step `TF_VAR_frontend_origin`, BigQuery `tarun_chat.messages`, GCS 6 managed folders, Cloud Logging structured JSON, `infra/storage_test.tf` cleanup status).

## Technical Context

**Language/Version**: Python 3.12 (`pytest`, `pypdf`, `fastapi.testclient`), Node.js / npm (`npm audit`, `vitest`)
**Primary Dependencies**: Zero new packages required (reuses existing `backend\.venv` and `frontend/node_modules`).
**Storage**: Isolated temporary SQLite DBs & local disk dirs under `pytest` `tmp_path` (zero mutation of developer `.env` or `backend/local_dev.db`).
**Target Platform**: Local `APP_ENV=dev` verification now + documented GitLab CI / GCP Cloud Run rollout checks.
**Constraints**:
- Zero edits to `infra/` or `.gitlab-ci.yml` (`prevent_destroy` resources untouched).
- Zero fabricated live GCP, Docker, Terraform, or real `OCP` claims.
- Zero new Alembic migrations (`0005_ccb_comments_and_decisions` remains single head).

## Constitution Check

| Principle / Rule | Status | Notes |
|---|---|---|
| I. Product Scope (6 parts only) | PASS | E2E uses `PART-FSP-003` (Front Splitter); no extra parts added. |
| II. Auth, Origin & RBAC Security | PASS | Dynamically tests EVERY `/api/*` route for `401`, spoofed `Origin` `403`, cross-role `403`, RAG ACL, traversal, and bundle secret scan. |
| III. Role Hierarchy & Hard Exclusion | PASS | Exercises full 3-role multi-round rework loop + repo-wide & PDF/MD excluded-phrase ban. |
| IV. Deterministic Accuracy | PASS | Verifies exact risk/cost/clash fidelity across Role 1 → Role 2 → Role 3 → PDF/MD export. |
| V. Spec-Driven & Testing Discipline | PASS | Strictly scoped verification wave; no unrequested feature creep. |
| Infra & CI/CD Preservation | PASS | Read-only contract checks on `infra/` and `.gitlab-ci.yml`; zero mutations. |

**Post-Design Re-Check**: PASS — no violations.

## Project Structure

### Documentation (this feature)

```text
specs/011-e2e-security-and-deployment-verification/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── checklists/
│   └── requirements.md
└── contracts/
    └── verification-matrix.md
```

### Source Code / Deliverables (repository root)

```text
backend/tests/
├── security/
│   ├── test_rbac_and_origin.py          # Dynamic 401/403 route probe, RBAC matrix, RAG ACL, traversal, secret scan, excluded phrase
│   └── test_deployment_contracts.py     # Static checks on infra/, cloudbuild.yaml, Dockerfiles, BigQuery 6-col schema, .gitignore
└── e2e/
    └── test_full_ecr_flow.py            # Complete 3-role v1->v2->v3 rework, chat, 3D/HITL, CCB edits, dual send-back, PDF/MD export
docs/
└── RELEASE_VERIFICATION.md              # Honest release sign-off record (local PASS vs live GCP/CI PENDING)
```

## Complexity Tracking

No constitution violations; zero production runtime code changes required unless a security test uncovers a real defect (which we'll fix cleanly if found!).
