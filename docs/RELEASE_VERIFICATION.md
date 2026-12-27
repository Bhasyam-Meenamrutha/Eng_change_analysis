# Release Verification & Sign-Off Record (`BL-011`)

**Project**: Agentic Engineering Change Impact Analyzer (`engineering-change-analysis`)  
**Date**: 2026-12-28  
**Backlog Coverage**: Waves 1–5 (`BL-001` through `BL-011`) — all 11 tickets implemented locally.

> [!IMPORTANT]
> This record strictly separates **locally executed & verified automated checks (`PASS`)** from **live GCP Cloud Run / GitLab CI checks (`PENDING`)** that require CloudOps credentials, Docker daemon, Terraform CLI, and Linux AMD64 OpenCASCADE build runners.

---

## 1. Local Automated Test Suites

| Suite | Command | Status | Exact Result |
|---|---|---|---|
| Backend Full Suite (incl. `security/` & `e2e/`) | `backend\.venv\Scripts\python.exe -m pytest backend\tests -v` | **PASS** | `66 passed` (`55` regression + `7` RBAC/security + `3` deployment contracts + `1` full 3-role E2E) |
| Frontend Full Suite | `cd frontend; npm test -- --run` | **PASS** | `8/8` test files, `20/20` tests passed |
| Frontend Production Build | `cd frontend; npm run build` | **PASS** | `index` 151.80 kB, `antd` 1,207.98 kB, lazy `babylon` 8,955.12 kB |
| CAD Engine Unit Tests (unchanged since `BL-005`) | `cad_engine/tests` | **PASS** (analytical fallback) | `4/4` passed (`engine_backend: "analytical_dev_fallback"`; real `OCP` runs in CI `verify-cad-engine`) |
| Alembic Migration Chain | `test_db_migration.py` | **PASS** | Single linear head: `0005_ccb_comments_and_decisions` |

---

## 2. Security Matrix (`backend/tests/security/test_rbac_and_origin.py`)

| Gate ID | Verification Check | Status |
|---|---|---|
| `SEC-01` | Dynamic probe via `app.openapi()["paths"]`: every `/api/*` endpoint except `GET /api/health`, `POST /api/auth/login`, and idempotent Origin-validated `POST /api/auth/logout` returns `401` unauthenticated | **PASS** |
| `SEC-02` | Spoofed `Origin: https://attacker.example.com` returns `403` across `auth`, `ecrs`, `chat`, `cad`, `ccb`, and `report` endpoints | **PASS** |
| `SEC-03` | Cross-role RBAC matrix (`403` for Role 1 → Role 2/3, Role 2 → Role 1/3 decision writes, Role 3 → Role 1/2 draft/pipeline writes) | **PASS** |
| `SEC-04` | RAG ACL isolation: restricted `chief_engineer` document content and filename never leak to `design_engineer` chat queries | **PASS** |
| `SEC-05` | Path traversal (`../../`), disallowed MIME (`.exe` → `415`), CAD asset traversal, and manual `reports/` upload (`403`) blocked cleanly | **PASS** |
| `SEC-06` | Compiled `frontend/dist/` and `.env.example` scanned for private keys, Google API keys, SA JSON keys, and `.env` dev passwords — `0` leaks | **PASS** |
| `SEC-07` | Case-insensitive scan across `backend/app`, `backend/seed`, `frontend/src`, plus generated PDF & Markdown reports for `"Coordinate with relevant department owners."` — `0` occurrences | **PASS** |

---

## 3. End-to-End 3-Role Workflow (`backend/tests/e2e/test_full_ecr_flow.py`)

- **`E2E-01` Status**: **PASS**
- **Verified Journey (`PART-FSP-003` — Front Splitter)**:
  - Role 1 (`design_engineer`): RAG chat BOM query → create `v1` → run Role 1 (Change Request + CAD/BOM + `preliminary_risk_score`) → fetch `.glb` 3D asset → upload `v2` → re-run Role 1 → submit to Manager.
  - Role 2 (`engineering_manager`): RAG chat supplier query → run Role 2 (Tier 1/2, Manufacturing w/o excluded phrase, Cost & Risk) → save comment → send back to Design Engineer → DE re-submits → Manager re-runs & submits to CCB.
  - Role 3 (`chief_engineer`): load 7-section `ConsolidatedEcrPackage` → add comment → edit comment (`is_edited=True`, `edit_history` preserved) → send back to Manager → resubmitted → send back to Design Engineer → `v3` rework & resubmitted → confirm `v2` comment locked read-only (`409`) → approve (with override flag if triggered) → export PDF (`%PDF-`, `pypdf` verified) & Markdown to `reports/` → confirm updated comment present, prior draft wording omitted (`Q2`), and excluded phrase absent.

---

## 4. Static Deployment Contracts (`backend/tests/security/test_deployment_contracts.py`)

| Gate ID | Check | Status |
|---|---|---|
| `DEP-01` | `infra/cloud_run.tf` sets `APP_ENV = "development"` (not `"dev"`), `container_port = 8080`, and binds `AUTH_SESSION_SECRET` to `google_secret_manager_secret.session.secret_id` (`tarun-session-key`) | **PASS** |
| `DEP-01` | Root `cloudbuild.yaml` declares `_BACKEND_IMAGE` and `_FRONTEND_IMAGE` | **PASS** |
| `DEP-01` | `cad_engine/cloudbuild.yaml` declares `_RUN_REPRO_CHECK` | **PASS** |
| `DEP-01` | `backend/Dockerfile` & `frontend/Dockerfile` expose/listen on port `8080` (`BACKEND_ORIGIN` required in nginx) | **PASS** |
| `DEP-01` | `bigquery_audit.build_chat_audit_row` matches exact 6 columns: `created_at`, `username`, `question`, `answer`, `conversation_id`, `session_id` | **PASS** |
| `DEP-01` | `.gitignore` protects `.env`, `*.tfstate*`, `*.tfvars` | **PASS** |

---

## 5. Dependency Audits (`AUD-01`)

| Scope | Command | Result | Mitigation / Notes |
|---|---|---|---|
| Frontend (Production only) | `cd frontend; npm audit --omit=dev` | **2 advisories** (`1 moderate`, `1 high`) | `react-router-dom` v6 → `react-router` (open-redirect / SSR hydration advisories). App is a client-rendered SPA (no SSR hydration); schedule non-blocking upgrade to `react-router-dom@7.x` before external production exposure. |
| Frontend (All incl. Dev) | `cd frontend; npm audit --json` | **10 advisories** (`4 moderate`, `3 high`, `3 critical`) | Additional 8 advisories are in `devDependencies` (`vitest`, embedded `vite`, `vite-node`, `@vitest/mocker`, `esbuild`, `jsdom`, `parse5`), which are **not** bundled into the runtime `nginx` container. Track upgrade to `vitest@5` / `jsdom@29` separately. |
| Backend Python | `backend\.venv\Scripts\python.exe -m pip_audit` | **UNAVAILABLE locally** | `pip_audit` is not installed in local `backend\.venv`. Run `pip install pip-audit && pip-audit -r backend/requirements.txt` inside GitLab CI. |

---

## 6. Live Cloud Run & GitLab CI Verification Gates (`PENDING`)

These checks require CloudOps variables (`WIF_*`, `TF_VAR_*`, masked `AUTH_USERNAME_PASSWORD_SECRET_JSON`), Docker, Terraform, and GCP access:

| Gate | Command / Pipeline Job | Status |
|---|---|---|
| Real OpenCASCADE reproducibility (`OCP`, 3x `--no-cache`) | GitLab CI `verify-cad-engine` (`_RUN_REPRO_CHECK=true`) | **PENDING** |
| Terraform format & validate | GitLab CI `infra:validate`, `infra:plan` | **PENDING** |
| Container builds & push | GitLab CI `build-image` (backend + frontend) | **PENDING** |
| Terraform apply & two-step `TF_VAR_frontend_origin` | GitLab CI `infra:apply` (manual on `main`) | **PENDING** |
| Cloud SQL `pgvector` & Alembic `0005` migration | Cloud Run Job `engineering-change-analysis-migrate` (`migrate-db`) | **PENDING** |
| Secret Manager `tarun-accounts` Argon2id seeding | GitLab CI `add-username-password-accounts` | **PENDING** |
| Live deployed 3-role smoke test (3D, Vertex AI 768-dim RAG, agents, CCB, PDF/MD export) | Against `frontend_service_url` with `APP_ENV=development` | **PENDING** |
| BigQuery `tarun_chat.messages` live rows | Query `SELECT * FROM tarun_chat.messages ORDER BY created_at DESC LIMIT 5` | **PENDING** |
| GCS 6 managed folders (`ecr/`, `bom/`, `cad/`, `reference/`, `knowledge/`, `reports/`) | `gsutil ls gs://$GCS_BUCKET/` | **PENDING** |
| Structured JSON logs & zero secrets in Cloud Logging | GCP Logs Explorer check | **PENDING** |
| `infra/storage_test.tf` test-bucket cleanup status | CloudOps confirmation | **PENDING** |

---

## 7. Sign-Off Metadata (To Be Filled After Live CI/CD Rollout)

- **GitLab Pipeline URL**: `______________________________`
- **Deployed `frontend_service_url`**: `______________________________`
- **Sample Exported PDF Key (`reports/...`)**: `______________________________`
- **Sample Exported MD Key (`reports/...`)**: `______________________________`
- **`infra/storage_test.tf` Cleanup Status**: `[ ] Retained  [ ] Cleaned up`
- **CloudOps / Release Approver**: `______________________________`  **Date**: `____________`
