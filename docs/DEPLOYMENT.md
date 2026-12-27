# Deployment Runbook (Wave 1+ on GCP Cloud Run)

This runbook wires the repository directly to [infra/](../infra) and [.gitlab-ci.yml](../.gitlab-ci.yml).

## 1. Prerequisites (CloudOps / GitLab CI Variables)

Confirm these variables exist in **GitLab → Settings → CI/CD → Variables**:
- `WIF_PROVIDER`, `WIF_AUDIENCE`, `PLATFORM_CI_SA`
- `TF_VAR_project_id`, `TF_STATE_BUCKET`, `TF_STATE_PREFIX`
- `TF_VAR_postgres_password` (masked), `TF_VAR_network_name`, `TF_VAR_create_psa_connection`, `TF_VAR_database_tier`, `TF_VAR_product_bucket_name`
- `AUTH_USERNAME_PASSWORD_SECRET_JSON` (masked, JSON matching `BL-010` Argon2id schema)

## 2. Two-Step Greenfield Deployment

1. **Terraform check in MR:** Open a merge request touching `infra/` or app files. Review `preflight` → `infra:validate` → `infra:plan` logs (confirm **zero** unintended changes to `prevent_destroy` resources).
   - *Note:* Run `terraform fmt -recursive` and `terraform validate` inside `infra/` whenever Terraform CLI is installed (CI fails on unformatted `.tf` files).
2. **Merge to `main` & build images:** Trigger/wait for `build-image` (uses root `cloudbuild.yaml` with `_BACKEND_IMAGE` and `_FRONTEND_IMAGE`).
3. **Pass 1 (`infra:apply`):** Run `infra:apply` without `TF_VAR_frontend_origin` (uses temporary placeholder). Read `frontend_service_url` from Terraform outputs.
4. **Set exact origin:** Add `TF_VAR_frontend_origin` = exact `frontend_service_url` (`https://...`, no trailing slash).
5. **Pass 2 (`infra:apply`):** Re-run pipeline on `main` and manually run `infra:apply` so backend enforces exact `AUTH_ALLOWED_ORIGIN`.

## 3. Secrets & Database Migration

1. **Session secret (`tarun-session-key`):** Add an enabled random value version in Secret Manager (`tarun-session-key`) so `APP_ENV=development` backend starts cleanly (`AUTH_SESSION_SECRET`).
2. **Accounts secret (`tarun-accounts`):** Run the manual `add-username-password-accounts` CI job on `main` (reads masked `AUTH_USERNAME_PASSWORD_SECRET_JSON`).
3. **Database migration (`migrate-db`):** Run the manual `migrate-db` CI job on `main` (executes `engineering-change-analysis-migrate` → `alembic upgrade heads`, enabling `vector` extension in `ford_forge`).

## 4. Smoke Verification

- `GET <frontend_service_url>/nginx-health` → `200 ok`
- `GET <frontend_service_url>/api/health` → `200` with `app_env: "development"`, `auth_provider: "secret_manager"`, `dev_role_hints: []`
- Refresh `<frontend_service_url>/design-engineer/dashboard` → `200` (SPA fallback serves `index.html`)
- Sign in with each of the 3 seeded accounts; confirm invalid password returns `401` and spoofed `Origin` returns `403`.

## 5. Retry / Rollback Notes

- If `infra:apply` fails part-way, re-run the pipeline for a fresh plan rather than retrying a stale apply job.
- `infra/storage_test.tf` is a temporary onboarding smoke bucket; remove it in a dedicated MR once confirmed.
- Evaluate moving `DB_PASSWORD` in `infra/cloud_run.tf` to Secret Manager `secret_key_ref` with CloudOps approval.
