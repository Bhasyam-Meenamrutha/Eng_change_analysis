# BL-001: Interactive Login UI, `APP_ENV` Auth & Role Shell

| Field | Value |
|---|---|
| **Number** | BL-001 |
| **Title** | Interactive Login UI, `APP_ENV` Auth & Role Shell |
| **Type** | feature |
| **Domain** | Identity & Access |
| **Wave** | 1 |
| **Depends On** | None |

## Description

Delivers the complete authentication, design system, and role-based application shell in one vertical slice. Uses the **provided CSS reference** (Montserrat Google Font, Tailwind semantic tokens `primary`, `secondary`, `border`, `background2`, `background3`, `muted`, Ant Design overrides, `.typing-indicator`, `.trapezoid`/`.trapezoidd`, `.homeloader`, `.custom-table-style`, upload chips, and notification icons).

Credentials are controlled by **`APP_ENV`**:
- `APP_ENV=dev`: Loads the 3 sample accounts (`design_engineer`, `engineering_manager`, `chief_engineer`) from `.env` for local testing.
- `APP_ENV=development`: Disables `.env` sample fallback and authenticates exclusively against GCP Secret Manager `tarun-accounts` (`AUTH_ACCOUNT_SECRET_VERSION`, Argon2id JSON schema) with strict `AUTH_ALLOWED_ORIGIN` enforcement.

Once logged in, **`design_engineer` lands directly on the Design Engineer Dashboard featuring the ECR upload zone**.

## User Story

As an engineering team member (`design_engineer`, `engineering_manager`, or `chief_engineer`), I want a clean, interactive login page that routes me directly to my role workspace (with the upload dashboard for Design Engineer), while cleanly switching between local `.env` accounts and Secret Manager accounts via `APP_ENV`.

## Acceptance Criteria

- Given `APP_ENV=dev` and `.env` populated with the 3 sample accounts, when signing in as `design_engineer`, `engineering_manager`, or `chief_engineer`, then login succeeds with an `HttpOnly`, `SameSite=Lax` session cookie and redirects to `/design-engineer/dashboard`, `/manager/dashboard`, or `/ccb/dashboard` respectively.
- Given `APP_ENV=development`, when the backend starts without a valid `AUTH_ACCOUNT_SECRET_VERSION` or `AUTH_ALLOWED_ORIGIN`, then startup fails loudly; `.env` `DEV_USER_*` variables are strictly ignored.
- Given the Secret Manager `tarun-accounts` payload `{"accounts":[{"username":"...","password_hash":"<Argon2id>","role":"..."}]}`, when a user signs in in `APP_ENV=development`, then the backend verifies the Argon2id hash, caches the payload for `AUTH_SECRET_CACHE_TTL_SECONDS` (`300s`), and rejects invalid passwords with a generic `401`.
- Given the login page, when rendered, then it applies Montserrat typography, provided AntD input/password focus borders (`secondary.DEFAULT`), `.typing-indicator` feedback during submit, `.trapezoid`/`.trapezoidd` 3-role workflow preview, styled error notifications (`.errorcustomNotificationIcon`), and shows role-hint chips **only** when `APP_ENV=dev` (never embedding passwords in frontend code).
- Given `design_engineer` logs in, when redirected to `/design-engineer/dashboard`, then the dashboard immediately displays the ECR/file upload dropzone (`.ant-upload-drag`) restricted to the 6 in-scope parts (*Air Intake Duct, Rear Spoiler, Front Splitter, Splash Shield, Front Grille, Side Skirt*) and a recent ECRs table styled with `.custom-table-style`.
- Given an authenticated user visits a route belonging to another role or an unauthenticated user visits any protected route, then they are redirected to `/unauthorized` or `/login` respectively, and backend APIs enforce `401`/`403`.
- Given all 3 roles are signed in, when viewing the top shell/header or their dedicated role dashboard (`/design-engineer/dashboard`, `/manager/dashboard`, `/ccb/dashboard`), then each role has a dedicated ECR status-management dashboard shell (clicking an ECR opens its role-scoped detail view), a **car design 3D model panel slot** visible in all 3 role UIs (wired in `BL-006`), and a persistent **"BOM & ECR Assistant"** chat trigger button slot (wired in `BL-004`).

## Definition of Done

- [ ] Config: `.gitignore`, `.env.example`, and local `.env` populated with `APP_ENV=dev`, 3 sample credentials, and cloud placeholder keys (`AUTH_ACCOUNT_SECRET_VERSION`, `DB_*`, `GCS_BUCKET`, `VERTEX_AI_*`). `.env` is ignored by Git.
- [ ] FE: `frontend/package.json`, `frontend/index.html` (Montserrat), `frontend/tailwind.config.js`, `frontend/src/index.css` (full CSS reference ported; `font-weight: 1500` normalized to valid `800`/`900`; duplicate `.ant-switch-checked` consolidated), interactive Login Page, route guards, collapsible sidebar (`.sidebar-transition`), header with logout, and Design Engineer upload landing dashboard.
- [ ] BE: FastAPI app (`backend/app/main.py`) with `GET /api/health`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, Argon2id verification, `Origin` CSRF validation against `AUTH_ALLOWED_ORIGIN`, rate limiting on failed logins, and `EnvDevAccountProvider` / `SecretManagerAccountProvider` switched by `APP_ENV`.
- [ ] Tests: Pytest covering `APP_ENV=dev` vs `APP_ENV=development` fail-closed behavior, Argon2id verification, CSRF origin check, RBAC guards; frontend build (`npm run build`) and login/redirect smoke test passing.

## Out of Scope

- Live GCS file persistence, `pgvector` indexing, and RAG chat responses — `BL-003` & `BL-004` (Wave 2).
- Container Dockerfiles and Cloud Run deployment wiring — `BL-002` (Wave 1).

## Open Questions / Assumptions

- Provided CSS references `.ant-switch-checked` twice (once `secondary.DEFAULT`, once `primary.DEFAULT`); default to `primary.DEFAULT` unless brand palette specifies otherwise.
- Choose final hex values for `primary.DEFAULT` and `secondary.DEFAULT` in `frontend/tailwind.config.js` (e.g., automotive navy/slate primary + crisp accent blue/orange secondary).

## Additional Notes

- Because `infra/cloud_run.tf` grants `roles/run.invoker` to `allUsers`, session authentication + CSRF origin validation in FastAPI is mandatory on every protected endpoint.
- Keep `VITE_API_BASE_URL=/api` compatible with both Vite local dev proxy and production nginx proxy (`BL-002`).

## Technical Requirements

**Frontend:** `frontend/index.html`, `frontend/package.json`, `frontend/tailwind.config.js`, `frontend/src/index.css`, `frontend/src/pages/LoginPage.*`, `frontend/src/layouts/AppShell.*`, `frontend/src/pages/DesignEngineerDashboard.*`, `frontend/src/components/ProtectedRoute.*`, `frontend/src/services/authApi.*`.

**Backend:** `backend/app/main.py`, `backend/app/core/config.py` (`APP_ENV` switch), `backend/app/core/security.py` (Argon2id + signed session cookies + origin check), `backend/app/services/account_provider.py`, `backend/app/routes/auth.py`, `backend/app/routes/health.py`.

**Infra / Env:** `.env`, `.env.example`, `.gitignore`, `infra/backend_app.tf` (`tarun-accounts`), `infra/cloud_run.tf` (`AUTH_*` env vars).

## Isolation Notes

Owns authentication, session cookies, design-system CSS tokens, and role shell routing. All downstream waves plug directly into `require_roles(...)` on the backend and `AppShell` routes on the frontend.
