# Implementation Plan: Interactive Login, Environment-Switched Auth & Role Shell (BL-001)

**Branch**: `001-auth-login-role-shell` | **Date**: 2026-12-27 | **Spec**: [spec.md](./spec.md)

## Summary

Deliver the complete authentication, design-system, and role-based application shell slice (`BL-001`) using a FastAPI backend (`backend/`) and React + Vite + Ant Design v5 + Tailwind CSS frontend (`frontend/`). Authentication supports username/password only with Argon2id verification, signed `HttpOnly` session cookies, `Origin` validation against `AUTH_ALLOWED_ORIGIN`, and temporary throttling (5 failed attempts / 5 min → 60s cooldown). Credential loading switches cleanly on `APP_ENV` between `dev` (`.env` sample accounts: `design_engineer`, `engineering_manager`, `chief_engineer`) and `development` (GCP Secret Manager `tarun-accounts`, failing closed if required config is missing). The UI applies the project's CSS reference tokens (`#0F2942` primary, `#1677FF` secondary, Montserrat font) and routes `design_engineer` directly to a dashboard featuring the ECR upload dropzone restricted to the 6 in-scope parts.

## Technical Context

**Language/Version**: Python 3.12 (`C:\ProgramData\chocolatey\bin\python3.12.exe` locally; Linux Python 3.12 container in `BL-002`); Node.js 24 (`v24.14.0`, npm `10.8.3`), React 18 / JSX/ESM.

**Primary Dependencies**:
- Backend: `fastapi`, `uvicorn[standard]`, `pydantic>=2`, `pydantic-settings`, `argon2-cffi`, `itsdangerous`, `google-cloud-secret-manager` (loaded lazily only when `APP_ENV=development`), `python-dotenv`.
- Frontend: `react`, `react-dom`, `react-router-dom`, `antd` (v5), `@ant-design/icons`, `tailwindcss` (v3), `postcss`, `autoprefixer`, `vite`, `@vitejs/plugin-react`.

**Storage**: In-memory signed session metadata + TTL-cached account directory in Wave 1 (no database required yet; `BL-002` adds Alembic/Cloud SQL `ford_forge` baseline). Wave 1 upload preview receipts live in client state behind a swappable `uploadService` adapter wired to GCS/PostgreSQL in `BL-003`.

**Testing**: `pytest` + `httpx` (FastAPI `TestClient`) for backend unit/security/config tests; `vitest` + `@testing-library/react` + `jsdom` (plus `npm run build` check) for frontend component/route/validation tests.

**Target Platform**: Local Windows/Linux development (`http://localhost:5173` proxying `/api` → `http://localhost:8080`) and GCP Cloud Run Linux containers (port `8080`, wired in `BL-002`).

**Project Type**: Full-stack web application (`backend/` + `frontend/`).

**Performance Goals**: Login response under 2s locally (Argon2id verification ~50–150ms, Secret Manager directory cached 300s); frontend renders smoothly at standard laptop/desktop viewports (`1280×720`, `1920×1080`).

**Constraints**:
- Zero passwords committed to Git or embedded in frontend bundles.
- Must expose `VITE_API_BASE_URL=/api` compatible with both Vite dev proxy and `BL-002` nginx proxy.
- Must preserve compatibility with `infra/backend_app.tf` (`tarun-accounts` schema) and `infra/cloud_run.tf` (`AUTH_ACCOUNT_SECRET_VERSION`, `AUTH_ALLOWED_ORIGIN`, `AUTH_SECRET_CACHE_TTL_SECONDS`, `AUTH_SESSION_TTL_SECONDS`, `APP_ENV`).
- Strictly exclude Google OAuth and limit part selectors to the 6 in-scope parts.

**Scale/Scope**: 3 roles, 6 parts, 1 login screen, 1 unauthorized screen, 3 role dashboard shells (with ECR upload dropzone on Design Engineer landing), 3 clickable detail placeholder views, 4 backend endpoints (`/api/health`, `/api/auth/login`, `/api/auth/logout`, `/api/auth/me`).

## Constitution Check

*GATE: Checked pre-Phase 0 and re-verified post-Phase 1.*

| Principle / Rule | Status | How This Plan Complies |
| --- | --- | --- |
| I. Product Scope (6 parts only, no future scope) | PASS | Part dropdowns and sample ECR rows strictly limited to Air Intake Duct, Rear Spoiler, Front Splitter, Splash Shield, Front Grille, Side Skirt. |
| II. `APP_ENV` Auth & Security (no OAuth, fail closed, `401`/`403`, CSRF origin, no secret leaks) | PASS | `EnvDevAccountProvider` active only in `APP_ENV=dev`; `SecretManagerAccountProvider` active only in `APP_ENV=development` with fail-closed startup validation, Argon2id verification, `HttpOnly`/`SameSite=Lax` (`Secure` in `development`) cookies, `Origin` check on mutating routes, 5-attempt/5-min → 60s throttling, `.env` gitignored. |
| III. Role Hierarchy & Dedicated Dashboards | PASS | Dedicated `/design-engineer/dashboard`, `/manager/dashboard`, `/ccb/dashboard` with clickable detail placeholder views, persistent RAG Chat trigger slot, and car 3D model panel slot in all 3 role UIs; upload dropzone only on Design Engineer landing. |
| IV. Deterministic Accuracy & Anti-Hallucination | PASS | N/A for LLM logic in Wave 1 (no LLM calls); sample Wave 1 table entries clearly labeled as preview data. |
| V. Spec-Driven Delivery & Testing Discipline | PASS | Minimal modular layout scoped strictly to `BL-001`; automated tests for config switching, Argon2id, throttling, origin CSRF, RBAC, upload validation, and frontend build/routes. |
| Tech Stack & Existing Infra Compatibility | PASS | React/Vite/AntD/Tailwind/Montserrat + FastAPI; exact `tarun-accounts` JSON shape & `AUTH_*` env vars from `infra/cloud_run.tf`. |
| Design System Rules | PASS | Provided CSS reference ported with `#0F2942` primary / `#1677FF` secondary, normalized Montserrat weight (`100..900`, replacing `1500` with `800`/`900`), single `.ant-switch-checked` rule (`primary.DEFAULT`), scoped list rules. |

Post-Phase 1 Re-Check: **PASS** — zero violations, zero unjustified complexity.

## Project Structure

### Documentation (this feature)

```text
specs/001-auth-login-role-shell/
├── spec.md              # Feature specification (clarified)
├── plan.md              # This file
├── research.md          # Phase 0 technical decisions
├── data-model.md        # Phase 1 entities & state rules
├── quickstart.md        # Phase 1 runnable validation guide
├── contracts/
│   └── openapi.yaml     # Phase 1 backend REST API contract
└── checklists/
    └── requirements.md  # Spec quality checklist
```

### Source Code (repository root)

```text
.env.example             # Placeholder env template (committed)
.env                     # Local dev values (gitignored, APP_ENV=dev)
.gitignore               # Excludes .env, venv, node_modules, dist, tfstate, etc.

backend/
├── requirements.txt
├── requirements-dev.txt
├── app/
│   ├── __init__.py
│   ├── main.py                  # FastAPI app factory, routers, exception handlers, CORS/origin middleware
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py            # Pydantic Settings with APP_ENV=dev|development fail-closed validation
│   │   ├── roles.py             # Approved roles enum, landing routes, permissions matrix
│   │   └── security.py          # Argon2id verifier, signed cookie sessions, Origin CSRF, login throttler
│   ├── schemas/
│   │   ├── __init__.py
│   │   └── auth.py              # LoginRequest, UserProfile, LoginResponse, HealthResponse
│   ├── services/
│   │   ├── __init__.py
│   │   └── account_provider.py  # EnvDevAccountProvider & SecretManagerAccountProvider (TTL cache)
│   └── routes/
│       ├── __init__.py
│       ├── health.py            # GET /api/health
│       └── auth.py              # POST /api/auth/login, POST /api/auth/logout, GET /api/auth/me
└── tests/
    ├── __init__.py
    ├── test_config.py           # APP_ENV=dev vs development fail-closed tests
    ├── test_auth.py             # Login/logout/me, Argon2id, throttling, CSRF origin, secret schema
    └── test_rbac.py             # Role guard dependencies & unauthenticated 401 checks

frontend/
├── index.html                   # Loads Montserrat Google Font (100..900)
├── package.json                 # React 18, Vite, AntD v5, Tailwind v3, Router, Vitest
├── vite.config.js               # /api proxy -> http://localhost:8080 + Vitest config
├── postcss.config.js
├── tailwind.config.js           # Semantic tokens (#0F2942 primary, #1677FF secondary, borders, bgs, muted)
├── src/
│   ├── main.jsx
│   ├── index.css                # Full provided CSS reference (normalized)
│   ├── App.jsx                  # Router, ConfigProvider theme, AuthProvider
│   ├── constants/
│   │   └── domain.js            # 6 in-scope parts, roles metadata, allowed file rules, sample ECR rows
│   ├── context/
│   │   └── AuthContext.jsx      # Session bootstrap (/api/auth/me), login, logout, expiry handling
│   ├── services/
│   │   ├── apiClient.js         # Fetch wrapper using VITE_API_BASE_URL=/api + credentials: include
│   │   ├── authApi.js           # health, login, logout, me
│   │   └── uploadService.js     # Swappable Wave 1 local-preview adapter (wired to API in BL-003)
│   ├── components/
│   │   ├── ProtectedRoute.jsx   # Auth & role route guards + .homeloader bootstrap
│   │   ├── HomeLoader.jsx       # Full-screen loader styled with .homeloader
│   │   ├── TypingIndicator.jsx  # .typing-indicator 3-dot component
│   │   ├── CarModelSlot.jsx     # Placeholder card for Wave 3 Babylon.js 3D car viewer
│   │   ├── ChatAssistantSlot.jsx# Persistent button/drawer placeholder for Wave 2 RAG Chat
│   │   └── EcrUploadPanel.jsx   # AntD Upload.Dragger, 6-part selector, validation, removable file chips
│   ├── layouts/
│   │   └── AppShell.jsx         # Collapsible sidebar (.sidebar-transition), header, role pill, logout
│   └── pages/
│       ├── LoginPage.jsx        # Split-panel interactive login with .trapezoid workflow & dev chips
│       ├── DesignEngineerDashboard.jsx    # Upload zone + KPI cards + ECR status queue
│       ├── EngineeringManagerDashboard.jsx# Role 2 queue shell + car 3D & chat slots
│       ├── ChiefEngineerDashboard.jsx     # Role 3 queue shell + car 3D & chat slots
│       ├── EcrDetailPlaceholderPage.jsx   # Click-to-detail view scoped to caller role
│       └── UnauthorizedPage.jsx           # 403 view with link back to own role dashboard
└── tests/
    ├── setup.js
    ├── LoginPage.test.jsx
    ├── ProtectedRoute.test.jsx
    └── EcrUploadPanel.test.jsx
```

**Structure Decision**: Dual `backend/` + `frontend/` web app layout matching `infra/cloud_run.tf` (two Cloud Run services) and `.gitlab-ci.yml` (`backend/Dockerfile`, `frontend/Dockerfile` added in `BL-002`). Minimal, flat modules aligned strictly to `BL-001`.

## Complexity Tracking

No constitution violations — section intentionally empty.
