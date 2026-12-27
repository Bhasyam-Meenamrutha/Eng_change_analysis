# Deployment & CI/CD Contract: BL-002

## 1. `.gitlab-ci.yml` → `cloudbuild.yaml` Contract
CI invokes:
```bash
gcloud beta builds submit . \
  --config=cloudbuild.yaml \
  --substitutions=_BACKEND_IMAGE="us-central1-docker.pkg.dev/${TF_VAR_project_id}/tarun-repo/engineering-change-analysis-backend:${CI_COMMIT_SHORT_SHA}",_FRONTEND_IMAGE="us-central1-docker.pkg.dev/${TF_VAR_project_id}/tarun-repo/engineering-change-analysis-frontend:${CI_COMMIT_SHORT_SHA}"
```
- `cloudbuild.yaml` MUST define substitutions `_BACKEND_IMAGE` and `_FRONTEND_IMAGE`, build `backend/Dockerfile` (context `.`) and `frontend/Dockerfile` (context `frontend`, build arg `VITE_API_BASE_URL=/api`), and push both images.

## 2. Frontend Nginx Reverse Proxy Contract
- Listens on `0.0.0.0:8080` (non-root `nginx` user).
- Requires `BACKEND_ORIGIN` env var (fails fast if missing).
- Routes:
  - `GET /nginx-health` → `200 "ok"` (lightweight static probe).
  - `/api/` → `proxy_pass ${BACKEND_ORIGIN}` with `proxy_ssl_server_name on`, `proxy_set_header Host $proxy_host`, `Cookie`, `Origin`, `Referer`, `X-Forwarded-For`, `X-Forwarded-Proto`.
  - `/` → static files with `try_files $uri $uri/ /index.html;`.

## 3. Database Migration Job Contract
- Cloud Run job `engineering-change-analysis-migrate` runs: `alembic upgrade heads` in `/app` of `_BACKEND_IMAGE`.
- Must exit `0` idempotently on fresh or already-migrated PostgreSQL 16 `ford_forge`.
- Must never log `DB_PASSWORD` or full DSN containing password.

## 4. Terraform Safety Contract (`infra/cloud_run.tf`)
- Backend service & migrate job: `APP_ENV = "development"`.
- Backend service: `AUTH_SESSION_SECRET` bound via `value_source.secret_key_ref` to `google_secret_manager_secret.session` (`tarun-session-key`, version `latest`).
- Zero edits to `prevent_destroy` resources in `cloud_sql.tf` or `product_storage.tf`.
