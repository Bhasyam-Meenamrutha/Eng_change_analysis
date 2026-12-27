# Quickstart Validation Guide: BL-002

## 1. Backend Migration Unit Tests
```powershell
backend\.venv\Scripts\pytest.exe backend\tests\test_db_migration.py -v
```
Expected: URL building, credential masking, missing-env failure, and Alembic `0001_enable_pgvector` offline SQL generation pass.

## 2. Local Docker Builds
```powershell
docker build -f backend/Dockerfile -t eca-backend:local .
docker build -f frontend/Dockerfile --build-arg VITE_API_BASE_URL=/api -t eca-frontend:local frontend
```
Verify `.env`, `node_modules`, and `backend/.venv` are excluded by `.dockerignore`.

## 3. Container Smoke Test (Proxy + SPA Fallback + Health)
Run backend container on local Docker network (`APP_ENV=dev`, sample test creds) and frontend container with `BACKEND_ORIGIN=http://eca-backend:8080`, then verify:
- `GET http://localhost:18080/api/health` → `200 OK`
- `GET http://localhost:18080/design-engineer/dashboard` → `200 OK` (`index.html`)
- `GET http://localhost:18080/nginx-health` → `200 OK`

## 4. CI/CD & Terraform Validation (Run in GitLab CI — `terraform` not installed locally)
1. Push branch & open MR → verify `preflight`, `infra:validate`, and `infra:plan` (confirm zero unexpected destroys).
2. Merge to `main` → run `build-image` → run `infra:apply` (Pass 1) → read `frontend_service_url`.
3. Set `TF_VAR_frontend_origin` to exact `frontend_service_url` → re-run pipeline → run `infra:apply` (Pass 2).
4. Ensure enabled versions exist for `tarun-session-key` and `tarun-accounts` (via `add-username-password-accounts`).
5. Run manual `migrate-db` job → verify exit `0`.
6. Verify `GET <frontend_service_url>/api/health` returns `app_env: "development"`.
