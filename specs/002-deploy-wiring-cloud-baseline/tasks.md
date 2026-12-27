---

description: "Task list for BL-002: Containerization, CI/CD & Cloud Deployment Wiring"
---

# Tasks: Containerization, CI/CD & Cloud Deployment Wiring (BL-002)

**Input**: Design documents from `/specs/002-deploy-wiring-cloud-baseline/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/deployment-contract.md`, `quickstart.md`

**Organization**: Tasks grouped by user story (`US1`–`US3`) plus final verification.

## Phase 1: Setup & Ignore Rules

- [X] T001 [P] Create `.dockerignore` excluding `.env`, `.env.*`, `.git/`, `**/__pycache__/`, `**/.venv/`, `**/node_modules/`, `**/dist/`, `infra/`, `backlog/`, `specs/`, `*.tfstate*`, `*.tfplan`, `*.tfvars`, `*.log`
- [X] T002 [P] Update `backend/requirements.txt` adding `sqlalchemy>=2.0.35,<3.0.0`, `alembic>=1.14.0,<2.0.0`, and `psycopg[binary]>=3.2.0,<4.0.0`

---

## Phase 2: User Story 1 - Reproducible Service Packaging & Build Pipeline (Priority: P1)

**Goal**: Non-root port-`8080` Dockerfiles for backend and frontend + root `cloudbuild.yaml` matching `.gitlab-ci.yml` substitutions verbatim.

**Independent Test**: Build both Docker images locally, run them on a local Docker network, confirm `/api/health`, `/nginx-health`, and SPA deep-link refresh return `200`, and verify `.env` is absent inside both images.

- [X] T003 [P] [US1] Create `backend/Dockerfile` (`python:3.12-slim`, non-root `appuser`, `WORKDIR /app`, installs `backend/requirements.txt`, copies `backend/`, exposes `8080`, includes `alembic` CLI, `CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]`)
- [X] T004 [P] [US1] Create `frontend/nginx.conf.template` (listens `8080`, `/nginx-health`, `/api/` proxy to `${BACKEND_ORIGIN}` with `proxy_ssl_server_name on`, `Host $proxy_host`, `Cookie`, `Origin`, `Referer`, `X-Forwarded-For`, `X-Forwarded-Proto`, and SPA `try_files $uri $uri/ /index.html;`)
- [X] T005 [P] [US1] Create `frontend/Dockerfile` (multi-stage `node:22-alpine` build with `ARG VITE_API_BASE_URL=/api` → `nginxinc/nginx-unprivileged:1.27-alpine`, `NGINX_ENVSUBST_FILTER=BACKEND_ORIGIN`, fails fast if `BACKEND_ORIGIN` unset, exposes `8080`)
- [X] T006 [US1] Create root `cloudbuild.yaml` defining substitutions `_BACKEND_IMAGE` and `_FRONTEND_IMAGE` matching `.gitlab-ci.yml` verbatim, building and pushing both images

---

## Phase 3: User Story 2 - Idempotent Database Migration Baseline (Priority: P1)

**Goal**: Database session helper + Alembic baseline enabling `pgvector` (`CREATE EXTENSION IF NOT EXISTS vector;`) matching `engineering-change-analysis-migrate`.

**Independent Test**: Run `pytest backend/tests/test_db_migration.py` verifying URL construction, credential masking, missing-env failure, single head, and offline SQL output.

- [X] T007 [US2] Create `backend/app/db/__init__.py` and `backend/app/db/session.py` (`data-model.md` `DatabaseConfig.DATABASE_URL`, `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, safe URL builder using `URL.create`, credential masking, missing-env fail-closed error)
- [X] T008 [US2] Create `backend/alembic.ini`, `backend/alembic/env.py` (reads URL via `app.db.session`, supports offline/online modes without logging password), and `backend/alembic/script.py.mako`
- [X] T009 [US2] Create `backend/alembic/versions/0001_enable_pgvector.py` executing `CREATE EXTENSION IF NOT EXISTS vector;` idempotently (safe no-op downgrade)
- [X] T010 [P] [US2] Write `backend/tests/test_db_migration.py` testing `DATABASE_URL` override, `DB_*` URL construction, missing env error without leaking password, single Alembic head, and offline SQL generation containing `CREATE EXTENSION IF NOT EXISTS vector`

---

## Phase 4: User Story 3 - Safe Cloud Run Config & Infra Drift Reconciliation (Priority: P2)

**Goal**: Align `infra/cloud_run.tf` (`APP_ENV="development"` + `AUTH_SESSION_SECRET` bound to `tarun-session-key`) without touching `prevent_destroy` resources, update `infra/README.md` to resolve drift, and add `docs/DEPLOYMENT.md` runbook.

**Independent Test**: Inspect `infra/cloud_run.tf` and verify zero edits to `cloud_sql.tf` / `product_storage.tf`, verify `infra/README.md` matches actual `.tf` names, and review `docs/DEPLOYMENT.md` steps.

- [X] T011 [US3] Update `infra/cloud_run.tf` setting `APP_ENV = "development"` on `google_cloud_run_v2_service.backend` and `google_cloud_run_v2_job.migrate`, injecting `AUTH_SESSION_SECRET` from existing `google_secret_manager_secret.session` (`tarun-session-key`, version `latest`), and adding `google_secret_manager_secret_iam_member.session_accessor` to backend `depends_on`
- [X] T012 [P] [US3] Update `infra/README.md` reconciling subnet name (`miraclesoft-gcp-sbx002-mss-ford-forge-001-us-central1`), Shared VPC host project (`cloud-admin-sbx`), `tarun-session-key` secret requirement, `DB_PASSWORD` Secret Manager follow-up note, and `storage_test.tf` removal note
- [X] T013 [P] [US3] Create `docs/DEPLOYMENT.md` documenting exact two-step `TF_VAR_frontend_origin` rollout, `tarun-session-key` & `tarun-accounts` seeding (`add-username-password-accounts`), `migrate-db`, health checks, and CI Terraform validation steps

---

## Phase 5: Verification & Polish

- [X] T014 Install updated backend deps (`sqlalchemy`, `alembic`, `psycopg[binary]`) into `backend\.venv` via `uv`, run full `pytest backend/tests` (all Wave 1 tests including `test_db_migration.py`)
- [X] T015 Run local `docker build` for both `backend/Dockerfile` and `frontend/Dockerfile` + container smoke check (`GET /api/health`, `GET /nginx-health`, SPA route refresh, `.env` absent inside image) if Docker daemon is running; otherwise report exact daemon status and syntax verification
- [X] T016 Note `terraform` CLI availability (`terraform` not installed locally — official `terraform fmt -check -recursive` / `terraform validate` runs in GitLab CI `infra:validate`), verify zero `prevent_destroy` files touched, and mark all completed tasks `[X]`
