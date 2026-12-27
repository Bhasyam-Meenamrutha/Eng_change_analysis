# Quickstart Validation Guide: BL-001

Reference [contracts/openapi.yaml](./contracts/openapi.yaml) and [data-model.md](./data-model.md) for exact schemas and rules.

## Prerequisites
- Python 3.12 (`C:\ProgramData\chocolatey\bin\python3.12.exe` on Windows — do not use Python 3.7.4)
- Node.js 18+ (`v24.14.0` installed) and npm (`10.8.3` installed)

## 1. Backend Setup & Tests (`APP_ENV=dev`)
```powershell
& 'C:\ProgramData\chocolatey\bin\python3.12.exe' -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt -r backend\requirements-dev.txt
backend\.venv\Scripts\pytest.exe backend\tests
```
Expected: All config, Argon2id, throttling (5 attempts/5 min → 60s), Origin CSRF, and RBAC tests pass.

## 2. Run Backend Locally
```powershell
backend\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --host 0.0.0.0 --port 8080 --reload
```
Verify health: `GET http://localhost:8080/api/health` → `app_env: "dev"`, `auth_provider: "env_dev"`, `dev_role_hints` has 3 usernames (no passwords).

## 3. Frontend Setup, Tests & Build
```powershell
Push-Location frontend
npm install
npm test
npm run build
npm run dev
Pop-Location
```
Open `http://localhost:5173`.

## 4. End-to-End Manual Validation Scenarios
1. Unauthenticated access to `/design-engineer/dashboard` redirects to `/login`.
2. On `/login`, confirm Montserrat font, `#0F2942` / `#1677FF` theme tokens, 6-part badge strip, `.trapezoid` role preview, and `dev` role-hint chips (clicking fills username only and focuses password).
3. Submit 5 invalid passwords → confirm generic `401` messages followed by `429` 60-second cooldown notification.
4. Sign in as `design_engineer` → lands directly on `/design-engineer/dashboard` with ECR upload dropzone, 6-part selector, valid file chip creation, and invalid extension error rejection.
5. Reload browser → `.homeloader` appears briefly and user remains authenticated on `/design-engineer/dashboard`.
6. Visit `/ccb/dashboard` as `design_engineer` → redirected to `/unauthorized` with link back to own dashboard.
7. Click Logout → redirected to `/login`; sign in as `engineering_manager` (`/manager/dashboard`) and `chief_engineer` (`/ccb/dashboard`) → confirm dedicated queues, clickable detail views, persistent RAG Chat slot, car 3D model slot, and NO creator upload panel on Roles 2 & 3.
8. Set `APP_ENV=development` without `AUTH_ACCOUNT_SECRET_VERSION` → verify backend refuses to start (fail-closed) and ignores `.env` `DEV_USER_*` variables.
