# Implementation Plan: Containerization, CI/CD & Cloud Deployment Wiring (BL-002)

**Branch**: `002-deploy-wiring-cloud-baseline` | **Date**: 2026-12-27 | **Spec**: [spec.md](./spec.md)

## Summary

Package the Wave 1 FastAPI backend and React/Vite frontend into non-root, port-`8080` Docker images wired to `.gitlab-ci.yml`'s `build-image` job (`cloudbuild.yaml` accepting `_BACKEND_IMAGE` and `_FRONTEND_IMAGE`), add `.dockerignore`, configure SQLAlchemy + Alembic with an idempotent `0001_enable_pgvector` migration (`alembic upgrade heads` matching `engineering-change-analysis-migrate`), align `infra/cloud_run.tf` (`APP_ENV = "development"` + `AUTH_SESSION_SECRET` bound to existing `tarun-session-key` secret) without touching any `prevent_destroy` resource, and reconcile `infra/README.md` + add a concise deployment runbook (`docs/DEPLOYMENT.md`).

## Technical Context

**Language/Version**: Python 3.12 (`python:3.12-slim` container), Node.js 22 (`node:22-alpine` build stage), Nginx unprivileged (`nginxinc/nginx-unprivileged:1.27-alpine`), Terraform `>= 1.11` (Google provider `~> 7.0`, validated in GitLab CI — `terraform` CLI not installed locally), Docker `28.4.0`.

**Primary Dependencies**:
- Backend additions (`backend/requirements.txt`): `sqlalchemy>=2.0.35,<3.0.0`, `alembic>=1.14.0,<2.0.0`, `psycopg[binary]>=3.2.0,<4.0.0` (PostgreSQL 16 driver; pure-binary wheels work cleanly on `python:3.12-slim`).
- Frontend runtime: `nginxinc/nginx-unprivileged:1.27-alpine` with built-in `envsubst` template processing (`/etc/nginx/templates/default.conf.template`).

**Storage**: Cloud SQL PostgreSQL 16 (`ford_forge`, private IP via VPC egress) — `0001_enable_pgvector` runs `CREATE EXTENSION IF NOT EXISTS vector;`.

**Testing**: `pytest` unit tests for DB URL construction, credential masking, and Alembic migration metadata/offline SQL generation; local `docker build` + container health/proxy/SPA smoke test (if Docker daemon is reachable); HCL inspection locally + `terraform fmt -check -recursive` / `terraform validate` commands documented for CI.

**Target Platform**: GCP Cloud Run v2 (`engineering-change-analysis-backend`, `engineering-change-analysis-frontend`, `engineering-change-analysis-migrate` job, `us-central1`, port `8080`).

**Constraints**:
- Zero changes to any `prevent_destroy` resource (`google_sql_database_instance.app`, `google_sql_database.app`, `google_compute_global_address.psa`, `google_service_networking_connection.psa`, `google_storage_managed_folder.product_data`).
- Exact substitution names in `cloudbuild.yaml`: `_BACKEND_IMAGE`, `_FRONTEND_IMAGE`.
- No `cad_engine/` files created here (belongs to `BL-005`).
- Zero secrets baked into images or committed to Git.

## Constitution Check

| Principle / Rule | Status | How This Plan Complies |
| --- | --- | --- |
| I. Product Scope | PASS | No feature creep; `cad_engine/` explicitly deferred to `BL-005`. |
| II. Auth & Security | PASS | `infra/cloud_run.tf` switches to `APP_ENV="development"`, binds `AUTH_SESSION_SECRET` to existing `tarun-session-key` secret (zero plaintext in `.tf`), `.dockerignore` excludes `.env*`/state/keys. |
| III–IV. Roles & Determinism | PASS | Unchanged; backend enforces auth/CSRF identically in containers. |
| V. Delivery & Testing | PASS | Unit tests for DB/Alembic config + offline SQL + Docker build smoke verification. |
| Existing Infra & CI/CD | PASS | Matches `.gitlab-ci.yml` `build-image`, `migrate-db`, `add-username-password-accounts`, and `infra/cloud_run.tf` port `8080` & `BACKEND_ORIGIN` verbatim. |

## Project Structure

### Documentation (this feature)

```text
specs/002-deploy-wiring-cloud-baseline/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── deployment-contract.md
├── checklists/
│   └── requirements.md
└── tasks.md
```

### Source Code & Infra Files Touched

```text
.dockerignore                              # Exclude .env, .git, venv, node_modules, tfstate, backlog
cloudbuild.yaml                            # Builds & pushes _BACKEND_IMAGE and _FRONTEND_IMAGE
docs/DEPLOYMENT.md                         # Two-step origin rollout, secrets, migrate-db & verification runbook

backend/
├── Dockerfile                             # python:3.12-slim, non-root, port 8080, includes alembic CLI
├── requirements.txt                       # + sqlalchemy, alembic, psycopg[binary]
├── alembic.ini                            # Points to backend/alembic (script_location = alembic)
├── alembic/
│   ├── env.py                             # Reads DB URL via app.db.session (no secret logging)
│   ├── script.py.mako
│   └── versions/
│       └── 0001_enable_pgvector.py        # CREATE EXTENSION IF NOT EXISTS vector;
├── app/db/
│   ├── __init__.py
│   └── session.py                         # build_database_url(), engine/session helpers, safe masking
└── tests/
    └── test_db_migration.py               # URL building, masking, missing-env error, Alembic offline SQL

frontend/
├── Dockerfile                             # node:22-alpine build (VITE_API_BASE_URL=/api) -> nginx-unprivileged:1.27
└── nginx.conf.template                    # Port 8080, SPA fallback, /api/* proxy to ${BACKEND_ORIGIN} + SNI

infra/
├── cloud_run.tf                           # APP_ENV="development" + AUTH_SESSION_SECRET from tarun-session-key
└── README.md                              # Reconcile subnet name, Shared VPC wording, drift & runbook notes
```

## Complexity Tracking

No constitution violations — section intentionally empty.
