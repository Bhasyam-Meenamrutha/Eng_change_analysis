---

description: "Task list for BL-001: Interactive Login UI, APP_ENV Auth & Role Shell"
---

# Tasks: Interactive Login, Environment-Switched Auth & Role Shell (BL-001)

**Input**: Design documents from `/specs/001-auth-login-role-shell/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/openapi.yaml`, `quickstart.md`

**Tests**: Included per Constitution Principle V (mandatory automated tests for config switching, Argon2id, throttling, Origin CSRF, RBAC, upload validation, and UI routes).

**Organization**: Tasks are grouped by user story (`US1`–`US4`) from `spec.md` for independent implementation and verification.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: Maps task to user story (`US1`, `US2`, `US3`, `US4`)
- Every task includes exact repository-relative file path(s).

## Path Conventions

- Backend: `backend/app/...`, `backend/tests/...` (Python 3.12 via `C:\ProgramData\chocolatey\bin\python3.12.exe`)
- Frontend: `frontend/src/...`, `frontend/tests/...` (React 18 + Vite + AntD v5 + Tailwind v3)
- Root config: `.gitignore`, `.env.example`, `.env`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Environment config files, Python/Node manifests, and frontend build/styling skeleton.

- [X] T001 Populate `.gitignore`, `.env.example` (placeholder-only values), and local `.env` (`APP_ENV=dev`, 3 sample accounts for `design_engineer`, `engineering_manager`, `chief_engineer`, and cloud placeholder keys) per `plan.md`
- [X] T002 [P] Create `backend/requirements.txt` and `backend/requirements-dev.txt` (`fastapi`, `uvicorn[standard]`, `pydantic>=2`, `pydantic-settings`, `argon2-cffi`, `itsdangerous`, `google-cloud-secret-manager`, `python-dotenv`, `pytest`, `httpx`)
- [X] T003 [P] Create `frontend/package.json`, `frontend/vite.config.js` (`/api` proxy to `http://localhost:8080` + Vitest jsdom config), `frontend/postcss.config.js`, and `frontend/index.html` (Montserrat Google Font `100..900`)
- [X] T004 [P] Create `frontend/tailwind.config.js` (`#0F2942` primary, `#1677FF` secondary, `border`, `background2`, `background3`, `muted`, `white`) and `frontend/src/index.css` porting the provided CSS reference (normalized Montserrat weight `800`/`900`, single `.ant-switch-checked` rule using `primary.DEFAULT`, scoped list-style rules)
- [X] T005 [P] Create `frontend/src/constants/domain.js` defining the 6 canonical parts (`data-model.md` `InScopePart.part_id`, `InScopePart.part_name`), role metadata, allowed upload rules, and clearly labeled Wave 1 preview ECR rows

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core backend configuration, role enum, security primitives, and FastAPI app factory required before all user stories.

**CRITICAL**: No user story work begins until Phase 2 is complete.

- [X] T006 Create `backend/app/__init__.py`, `backend/app/core/__init__.py`, `backend/app/schemas/__init__.py`, `backend/app/services/__init__.py`, `backend/app/routes/__init__.py`, and `backend/tests/__init__.py`
- [X] T007 Implement `backend/app/core/roles.py` defining canonical roles and permissions mapping per `data-model.md` (`Role` enum, `UserProfile.username`, `UserProfile.display_name`, `UserProfile.role`, `UserProfile.role_label`, `UserProfile.landing_route`, `UserProfile.permissions`)
- [X] T008 Implement `backend/app/core/config.py` with Pydantic Settings supporting `APP_ENV=dev|development`, rejecting invalid values, and failing closed when `APP_ENV=development` lacks `AUTH_ACCOUNT_SECRET_VERSION` or `AUTH_ALLOWED_ORIGIN`
- [X] T009 Implement `backend/app/core/security.py` with Argon2id verifier (`data-model.md` `AccountRecord.password_hash`), signed `HttpOnly` / `SameSite=Lax` (`Secure` in `development`) session cookies (`data-model.md` `SessionToken.jti`, `SessionToken.sub`, `SessionToken.role`, `SessionToken.iat`, `SessionToken.exp`), logout revocation set, `Origin` CSRF validation helper (in `development`, require matching `Origin` or `Referer` origin and reject missing/mismatched with `403`; in `dev`, validate when `Origin` is present), and sliding-window login throttler (`data-model.md` `LoginAttemptWindow`: 5 failures in 300s → 60s cooldown)
- [X] T010 Create `backend/app/schemas/auth.py` matching `contracts/openapi.yaml` (`Role`, `DevRoleHint`, `HealthResponse`, `LoginRequest`, `UserProfile`, `LoginResponse`, `AuthMeResponse`)
- [X] T011 [P] Create `frontend/src/services/apiClient.js` (`VITE_API_BASE_URL=/api`, `credentials: "include"`, structured error parsing) and `frontend/src/services/authApi.js` wrapping `/health`, `/auth/login`, `/auth/logout`, `/auth/me`
- [X] T012 [P] Create `frontend/src/components/HomeLoader.jsx` (`.homeloader`) and `frontend/src/components/TypingIndicator.jsx` (`.typing-indicator`)

**Checkpoint**: Foundation ready — user stories can now be implemented in priority order.

---

## Phase 3: User Story 1 - Sign In & Role-Based Routing (Priority: P1) MVP

**Goal**: Username/password login, session persistence on reload, logout revocation, and strict role-based routing (`design_engineer` → `/design-engineer/dashboard`, `engineering_manager` → `/manager/dashboard`, `chief_engineer` → `/ccb/dashboard`, unauthorized → `/unauthorized`).

**Independent Test**: Sign in with each of the 3 accounts, reload page to verify persisted session, hit another role's route to verify `/unauthorized`, test invalid login generic `401` and 5-attempt `429` cooldown, and verify logout clears session.

### Implementation for User Story 1

- [X] T013 [US1] Implement `AccountProvider` protocol and `EnvDevAccountProvider` in `backend/app/services/account_provider.py` loading the 3 `.env` sample accounts and hashing with Argon2id in memory (`data-model.md` `AccountRecord.username`, `AccountRecord.password_hash`, `AccountRecord.role`, `AccountRecord.display_name`)
- [X] T014 [US1] Implement `backend/app/routes/auth.py` (`POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`) plus `get_current_user` and `require_roles(...)` FastAPI dependencies matching `contracts/openapi.yaml`
- [X] T015 [US1] Implement `backend/app/routes/health.py` (`GET /api/health`) returning `status`, `app_env`, `auth_provider`, and `dev_role_hints` (usernames/labels only in `dev`, empty list in `development`)
- [X] T016 [US1] Wire FastAPI app factory, routers, generic error handlers, and `Origin` validation in `backend/app/main.py`
- [X] T017 [US1] Create `frontend/src/context/AuthContext.jsx` handling session bootstrap (`/api/auth/me`), `login`, `logout`, and 401 session-expiry redirect notice
- [X] T018 [US1] Create `frontend/src/components/ProtectedRoute.jsx` (shows `HomeLoader` during bootstrap, redirects unauthenticated users to `/login`, redirects wrong-role users to `/unauthorized`)
- [X] T019 [US1] Create `frontend/src/pages/UnauthorizedPage.jsx` with 403 explanation and link back to the user's `landing_route`
- [X] T020 [P] [US1] Write `backend/tests/test_auth.py` covering login/logout/me, Argon2id verification, generic `401` (no user enumeration), 5-attempt/5-min → 60s `429` cooldown, and `Origin` CSRF `403`
- [X] T021 [P] [US1] Write `backend/tests/test_rbac.py` covering unauthenticated `401` and `require_roles(...)` `403` checks across all 3 roles

**Checkpoint**: User Story 1 MVP is fully functional and verifiable independently via API and tests.

---

## Phase 4: User Story 2 - Environment-Switched Credential Sources (Priority: P1)

**Goal**: Clean `APP_ENV=dev` vs `APP_ENV=development` switching with GCP Secret Manager `tarun-accounts` Argon2id JSON provider, 300s TTL caching, strict role validation, and fail-closed startup.

**Independent Test**: Verify `APP_ENV=development` fails startup when `AUTH_ACCOUNT_SECRET_VERSION` or `AUTH_ALLOWED_ORIGIN` is missing, ignores `.env` `DEV_USER_*` variables, parses mocked `tarun-accounts` JSON, caches reads for 300s, and hides `dev_role_hints`.

### Implementation for User Story 2

- [X] T022 [US2] Add `SecretManagerAccountProvider` to `backend/app/services/account_provider.py` (lazy `google.cloud.secretmanager` import, `tarun-accounts` JSON validation matching `data-model.md` `AccountRecord.username`, `AccountRecord.password_hash`, `AccountRecord.role`, `AccountRecord.display_name`, `AUTH_SECRET_CACHE_TTL_SECONDS` caching, fail-closed errors)
- [X] T023 [US2] Update `backend/app/main.py` lifespan to eagerly load/validate the active `AccountProvider` selected by `APP_ENV` and ensure `GET /api/health` returns `dev_role_hints: []` when `APP_ENV=development`
- [X] T024 [P] [US2] Write `backend/tests/test_config.py` covering `APP_ENV=dev`, invalid `APP_ENV`, `APP_ENV=development` missing secret/origin fail-closed startup, ignored `DEV_USER_*` fallback, mocked Secret Manager JSON schema validation, invalid role rejection, and 300s TTL cache behavior

**Checkpoint**: Dual environment auth switching works and fails closed safely.

---

## Phase 5: User Story 3 - Design System Login Experience & Role Shell (Priority: P2)

**Goal**: Split-panel interactive login page faithful to the CSS reference (`#0F2942` / `#1677FF`, Montserrat, 6-part badge strip, `.trapezoid`/`.trapezoidd` workflow preview, `dev`-only username-fill role-hint chips) plus collapsible `AppShell`, dedicated queue dashboards for all 3 roles, clickable detail placeholders, RAG chat trigger slot, and car 3D model panel slot.

**Independent Test**: Render login page and all 3 role shells, confirm `dev` chip fills username only and focuses password, confirm chips vanish when `app_env === "development"`, verify sidebar collapse, clickable ECR detail navigation, and presence of chat + 3D slots on all 3 dashboards.

### Implementation for User Story 3

- [X] T025 [US3] Create `frontend/src/pages/LoginPage.jsx` (split-panel responsive white canvas, 6-part strip, `.trapezoid`/`.trapezoidd` 3-stage preview, `APP_ENV` badge, AntD `Form` with `Input.Password` toggle, `TypingIndicator`, `.errorcustomNotificationIcon` feedback, and `dev`-only clickable chips filling username + focusing password)
- [X] T026 [P] [US3] Create `frontend/src/components/CarModelSlot.jsx` (Babylon.js Wave 3 slot rendered in all 3 role UIs, role-aware caption) and `frontend/src/components/ChatAssistantSlot.jsx` (persistent "BOM & ECR Assistant" trigger slot for all 3 roles)
- [X] T027 [US3] Create `frontend/src/layouts/AppShell.jsx` (collapsible sidebar with `.sidebar-transition`, top header with username, role badge, `APP_ENV` pill, `ChatAssistantSlot`, Logout button)
- [X] T028 [P] [US3] Create `frontend/src/pages/EngineeringManagerDashboard.jsx`, `frontend/src/pages/ChiefEngineerDashboard.jsx`, and `frontend/src/pages/EcrDetailPlaceholderPage.jsx` (sticky-header `.custom-table-style` `.compact-row` status queue with clickable rows + `CarModelSlot`, no creator upload panel)
- [X] T029 [US3] Create `frontend/src/App.jsx` and `frontend/src/main.jsx` wiring AntD `ConfigProvider` (`#0F2942` / `#1677FF`, Montserrat), `AuthProvider`, all role routes (`/login`, `/design-engineer/dashboard`, `/design-engineer/ecrs/:id`, `/manager/dashboard`, `/manager/ecrs/:id`, `/ccb/dashboard`, `/ccb/ecrs/:id`, `/unauthorized`), and unknown-route fallback (note: run after `T033` creates `DesignEngineerDashboard.jsx` or import stub first)
- [X] T030 [P] [US3] Write `frontend/tests/setup.js`, `frontend/tests/LoginPage.test.jsx` (valid submit, invalid error, password toggle, duplicate-submit prevention while in flight, `dev` chip fills username only & focuses password, chips hidden in `development`), and `frontend/tests/ProtectedRoute.test.jsx` (redirect unauthenticated, wrong-role `/unauthorized`, unknown-route fallback)

**Checkpoint**: Full visual login experience and all 3 role workspace shells render cleanly.

---

## Phase 6: User Story 4 - Design Engineer Upload Landing Dashboard (Priority: P2)

**Goal**: Landing immediately on `/design-engineer/dashboard` displays the ECR/file upload dropzone (`.ant-upload-drag`) limited to the 6 in-scope parts, client-side validation, removable chips, and preview receipts table backed by a swappable `uploadService` adapter.

**Independent Test**: Sign in as `design_engineer`, upload valid file for an in-scope part, confirm removable chip + preview receipt row appear, reject unsupported extension/oversized file with styled error notification, and confirm Roles 2 & 3 do not show this panel.

### Implementation for User Story 4

- [X] T031 [US4] Create `frontend/src/services/uploadService.js` implementing the swappable Wave 1 local-preview adapter returning `LocalUploadReceipt` (`data-model.md` `LocalUploadReceipt.id`, `file_name`, `size_bytes`, `category`, `part_id`, `part_name`, `uploaded_at`, `status`)
- [X] T032 [US4] Create `frontend/src/components/EcrUploadPanel.jsx` (AntD `Upload.Dragger` styled with `.ant-upload-drag`, category selector, 6-part selector, client-side extension/size validation with `.errorcustomNotificationIcon`, removable chips using `.files-div-sty`, `.files-main-div`, `.doc-main-style`)
- [X] T033 [US4] Create `frontend/src/pages/DesignEngineerDashboard.jsx` (KPI `ant-statistic-content-value` row, prominent `EcrUploadPanel`, `CarModelSlot`, and clickable `.custom-table-style` recent ECRs/preview receipts table)
- [X] T034 [P] [US4] Write `frontend/tests/EcrUploadPanel.test.jsx` verifying exact 6-part options, valid file chip addition/removal, and unsupported extension/oversized rejection

**Checkpoint**: All 4 user stories work independently and together end-to-end.

---

## Phase 7: Polish & Cross-Cutting Verification

**Purpose**: Full test pass, production build verification, and end-to-end smoke validation per `quickstart.md`.

- [X] T035 Install backend Python 3.12 virtualenv (`backend\.venv`) and frontend dependencies (`frontend/node_modules`) (may run immediately after `T002`/`T003` for incremental testing), then run `backend\.venv\Scripts\pytest.exe backend\tests`, `frontend npm test`, and `frontend npm run build`
- [X] T036 Verify `.env` is ignored by Git (`git status` check), scan frontend build/source to confirm zero passwords embedded, and record quickstart smoke verification summary

---

## Dependencies & Execution Order

- **Setup (Phase 1)** → **Foundational (Phase 2)** → blocks all user stories.
- **US1 (Phase 3)** → core login/session/RBAC MVP.
- **US2 (Phase 4)** → extends `account_provider.py` and `main.py` lifespan (after US1).
- **US3 (Phase 5)** → builds full visual login & 3 role shells (depends on US1/US2 API contract).
- **US4 (Phase 6)** → builds Design Engineer upload panel & dashboard (plugs into US3 `AppShell` and `CarModelSlot`).
- **Polish (Phase 7)** → runs full test suite, build, and security verification across everything.

### Parallel Opportunities

- Phase 1: `T002`, `T003`, `T004`, `T005` run in parallel.
- Phase 2: `T011` and `T012` run in parallel alongside backend `T007`–`T010`.
- Phase 3: `T020` and `T021` run in parallel with/after routes.
- Phase 5: `T026`, `T028`, and `T030` run in parallel.

### Suggested MVP Scope

- Complete Phases 1–3 (`T001`–`T021`) first for a working, tested auth/RBAC API & session layer; immediately follow with Phases 4–7 (`T022`–`T036`) to finish all of `BL-001`.
