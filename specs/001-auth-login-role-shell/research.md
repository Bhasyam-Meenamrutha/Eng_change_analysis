# Phase 0 Research & Decisions: BL-001

## 1. Python Runtime Selection on Local Machine
- **Decision**: Use Python 3.12 (`C:\ProgramData\chocolatey\bin\python3.12.exe`) to create `backend/.venv`.
- **Rationale**: Default `python` on PATH resolves to Python 3.7.4 (end-of-life, incompatible with modern FastAPI, Pydantic v2, and `google-cloud-secret-manager`).
- **Alternatives considered**: Python 3.7.4 (rejected — unsupported by required packages).

## 2. Password Hashing & Session Strategy
- **Decision**: Use `argon2-cffi` (`PasswordHasher`) for Argon2id verification + `itsdangerous.URLSafeTimedSerializer` signed `HttpOnly`, `SameSite=Lax` (`Secure` in `APP_ENV=development`) session cookies, paired with an in-memory revocation set for logout.
- **Rationale**: Directly matches `infra/README.md` (`tarun-accounts` stores Argon2id hashes), requires zero database tables in Wave 1, works identically behind Vite proxy and nginx proxy on Cloud Run (`max_instance_count = 1` in `infra/cloud_run.tf`), and protects against XSS cookie theft and CSRF (`Origin` check + `SameSite=Lax`).
- **Alternatives considered**: JWT in `localStorage` (rejected — vulnerable to XSS and violates constitution cookie mandate); PostgreSQL session table (deferred until `BL-002` adds DB migrations if multi-instance scaling is needed).

## 3. Dual `APP_ENV` Account Providers
- **Decision**: Abstract behind `AccountProvider` protocol with two implementations:
  - `EnvDevAccountProvider` (`APP_ENV=dev`): reads `DEV_USER_DESIGN_ENGINEER_*`, `DEV_USER_ENGINEERING_MANAGER_*`, `DEV_USER_CHIEF_ENGINEER_*` from `.env`, hashes passwords in memory with Argon2id on startup.
  - `SecretManagerAccountProvider` (`APP_ENV=development`): lazily imports `google.cloud.secretmanager`, reads `AUTH_ACCOUNT_SECRET_VERSION`, parses `{"accounts":[{"username","password_hash","role"}]}`, validates roles strictly, and caches for `AUTH_SECRET_CACHE_TTL_SECONDS` (`300s`). Missing env var or invalid payload aborts startup immediately (fail-closed).
- **Rationale**: Zero GCP dependency required for local `dev` testing while strictly enforcing fail-closed behavior and exact `infra/README.md` schema in cloud `development`.
- **Alternatives considered**: Falling back to `.env` when Secret Manager fails (rejected — violates Constitution Principle II).

## 4. Login Throttling Strategy
- **Decision**: In-memory sliding-window throttler keyed by `(normalized_username, client_ip)`: 5 failed attempts within 300s trigger a 60s cooldown returning `429 Too Many Requests` with generic message `"Too many failed attempts. Please try again shortly."`. Successful login clears the failure counter for that key.
- **Rationale**: Matches clarified spec exactly (`FR-005`), requires zero Redis/external cache, and uses generic messaging to prevent account enumeration.
- **Alternatives considered**: Per-IP only (could block shared office NAT); Redis (unnecessary infra not present in `infra/`).

## 5. Frontend Styling & CSS Reference Normalization
- **Decision**: Tailwind CSS v3 + Ant Design v5 (`ConfigProvider` token alignment with `#0F2942` primary and `#1677FF` secondary) + full provided CSS reference ported into `frontend/src/index.css`.
  - Normalize `.montserrat-font` `font-weight: 1500` → `800` (within Montserrat variable font `100..900` range).
  - Consolidate duplicate `.ant-switch-checked` rules to `theme('colors.primary.DEFAULT')`.
  - Scope `ol, ul, menu { list-style: disc !important; }` to `.markdown-style` / prose containers so AntD menus, tabs, and breadcrumbs render cleanly.
- **Rationale**: Preserves the exact visual identity of the provided CSS while eliminating invalid CSS weight and AntD layout bugs.
- **Alternatives considered**: Tailwind v4 (rejected — `theme('colors.secondary.DEFAULT')` CSS syntax in the provided reference is Tailwind v3 native).

## 6. `dev`-Mode Role-Hint Chips Without Password Leakage
- **Decision**: Backend `GET /api/health` returns `app_env` and optional `dev_role_hints` list (usernames + display titles only, **never passwords**) exclusively when `APP_ENV=dev`. When `APP_ENV=development`, `dev_role_hints` is omitted/`[]` and frontend never renders chips.
- **Rationale**: Keeps zero hardcoded credentials in frontend source/bundles while giving local testers one-click username fill + password focus.
- **Alternatives considered**: Hardcoding sample usernames inside frontend (rejected — leaks `dev` hints in `development` builds unless toggled anyway; backend-driven flag guarantees single source of truth).
