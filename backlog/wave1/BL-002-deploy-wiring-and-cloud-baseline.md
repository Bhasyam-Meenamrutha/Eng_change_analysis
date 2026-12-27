# BL-002: Containerization, CI/CD & Cloud Deployment Wiring

| Field | Value |
|---|---|
| **Number** | BL-002 |
| **Title** | Containerization, CI/CD & Cloud Deployment Wiring |
| **Type** | devops |
| **Domain** | Platform & Deployment |
| **Wave** | 1 |
| **Depends On** | BL-001 |

## Description

Makes the repository **immediately buildable and deployable** with the existing Terraform configuration in `infra/` and GitLab CI pipeline in `.gitlab-ci.yml`. Creates `backend/Dockerfile`, `frontend/Dockerfile`, root `cloudbuild.yaml`, `.dockerignore`, and the baseline SQLAlchemy/Alembic migration setup (`alembic upgrade heads` enabling `pgvector` inside `ford_forge`), and resolves known Terraform/README inconsistencies so CI/CD deploys Wave 1 cleanly to Cloud Run.

## User Story

As a developer deploying this app on GCP via GitLab CI, I want matching Dockerfiles, `cloudbuild.yaml`, Alembic migration entrypoint, and aligned Terraform config so that every completed wave builds and deploys cleanly to Cloud Run without manual hacks.

## Acceptance Criteria

- Given `.gitlab-ci.yml`'s `build-image` job, when triggered on `main`, then `backend/Dockerfile`, `frontend/Dockerfile`, and `cloudbuild.yaml` accept `_BACKEND_IMAGE` and `_FRONTEND_IMAGE` substitutions verbatim and push both images to `us-central1-docker.pkg.dev/${TF_VAR_project_id}/tarun-repo/`.
- Given the frontend container runs with `BACKEND_ORIGIN` set by `infra/cloud_run.tf`, when a browser hits `/api/*` on port `8080`, then nginx reverse-proxies `/api/*` to `${BACKEND_ORIGIN}` preserving `Cookie` and `Origin` headers with `VITE_API_BASE_URL=/api` baked at build time.
- Given `.gitlab-ci.yml`'s `migrate-db` job runs `engineering-change-analysis-migrate` (`alembic upgrade heads`), when executed against Cloud SQL PostgreSQL 16 `ford_forge`, then it runs idempotently and enables `CREATE EXTENSION IF NOT EXISTS vector;`.
- Given the greenfield two-step `TF_VAR_frontend_origin` procedure in `infra/README.md`, when Apply 1 runs with placeholder origin, `TF_VAR_frontend_origin` is set to `frontend_service_url`, and Apply 2 runs, then `GET <frontend_url>/api/health` returns `200` and login works end-to-end with `tarun-accounts` seeded via `add-username-password-accounts`.
- Given the infra drift items below, when reviewed/reconciled in MR before apply, then `terraform fmt -check -recursive` and `terraform validate` pass in `infra/`:
  - Subnet name mismatch: `infra/README.md` (`...-psa-mss-ford-forge-001-...`) vs `infra/cloud_sql.tf` (`...-mss-ford-forge-001-...`).
  - Shared VPC doc mismatch: `infra/README.md` vs `infra/variables.tf` (`network_project_id = "cloud-admin-sbx"`).
  - Align `infra/cloud_run.tf` `APP_ENV` intentionally (`development` for Secret Manager cloud mode, matching `BL-001`).
  - Evaluate moving `DB_PASSWORD` from plain env var in `infra/cloud_run.tf` to Secret Manager if approved by CloudOps.
  - Plan removal of temporary `infra/storage_test.tf` once onboarding smoke check is confirmed.

## Definition of Done

- [ ] `backend/Dockerfile` (port `8080`, non-root user, includes `alembic` CLI + `requirements.txt`).
- [ ] `frontend/Dockerfile` (multi-stage Node Vite build with `VITE_API_BASE_URL=/api` + nginx template proxying `/api` to `BACKEND_ORIGIN` on port `8080`).
- [ ] `cloudbuild.yaml` and `.dockerignore` matching `.gitlab-ci.yml` substitutions exactly.
- [ ] `backend/alembic.ini` + initial migration (`CREATE EXTENSION IF NOT EXISTS vector;`).
- [ ] Local `docker build` + health/proxy smoke test succeeds; `infra/` drift PR notes documented and `terraform fmt`/`validate` pass.
- [ ] Live Cloud Run runbook verified (`infra:apply` pass 1 → set `TF_VAR_frontend_origin` → `infra:apply` pass 2 → `migrate-db` → `add-username-password-accounts`).

## Out of Scope

- `cad_engine/Dockerfile` and `cad_engine/cloudbuild.yaml` — owned by `BL-005` (Wave 3) matching `verify-cad-engine`.
- Full E2E application security audit — `BL-011` (Wave 5).

## Open Questions / Assumptions

- Confirm with CloudOps whether `infra/cloud_sql.tf` subnet name or `infra/README.md` is authoritative before modifying any subnet resource (subnet has `prevent_destroy = true`).
- Confirm if `DB_PASSWORD` should remain a sensitive `TF_VAR_postgres_password` or be moved to Secret Manager.

## Additional Notes

- Never commit `.env`, state files, plan files, service account keys, or plaintext passwords.
- `infra/cloud_run.tf` currently sets `APP_ENV = "dev"`; switching it to `"development"` ensures cloud deploys never allow dev sample logins.

## Technical Requirements

**Containers / CI:** `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf.template`, `cloudbuild.yaml`, `.dockerignore`, `backend/requirements.txt`.

**Database:** `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/versions/0001_enable_pgvector.py`, `backend/app/db/session.py`.

**Infra References:** `.gitlab-ci.yml`, `infra/cloud_run.tf`, `infra/cloud_sql.tf`, `infra/variables.tf`, `infra/outputs.tf`, `infra/build.tf`, `infra/storage_test.tf`, `infra/README.md`.

## Isolation Notes

Owns container packaging, nginx `/api` proxy, Alembic baseline, and CI/CD deployment wiring. Once complete, Wave 1 deploys live and every subsequent wave ships through the exact same pipeline.
