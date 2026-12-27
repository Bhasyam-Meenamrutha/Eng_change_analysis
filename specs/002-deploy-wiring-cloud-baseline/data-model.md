# Data Model: BL-002 (Deployment & Migration Baseline)

## 1. `DatabaseConfig` (`backend/app/db/session.py`)

| Field / Env Var | Type | Required | Notes |
| --- | --- | --- | --- |
| `DATABASE_URL` | `str \| None` | optional | Explicit override for local SQLite/Postgres testing |
| `DB_HOST` | `str` | required if no `DATABASE_URL` | Cloud SQL private IP in Cloud Run |
| `DB_PORT` | `int` | default `5432` | TCP port (`1..65535`) |
| `DB_NAME` | `str` | required (`ford_forge`) | Target PostgreSQL database |
| `DB_USER` | `str` | required (`postgres`) | Database user |
| `DB_PASSWORD` | `str` | required | URL-encoded via `sqlalchemy.engine.URL.create`; NEVER logged |

## 2. `alembic_version` / Revision `0001_enable_pgvector`

- **Revision ID**: `0001_enable_pgvector`
- **Down Revision**: `None` (root baseline revision)
- **Upgrade Action**: `CREATE EXTENSION IF NOT EXISTS vector;`
- **Downgrade Action**: intentional no-op (dropping `vector` extension is destructive to downstream tables)
- **Idempotency**: Running `alembic upgrade heads` multiple times exits `0` with no errors or side effects.

## 3. Cloud Run Container Contracts

| Artifact | Substitution | Container Port | Runtime User | Required Runtime Env |
| --- | --- | --- | --- | --- |
| Backend Service | `_BACKEND_IMAGE` | `8080` | `appuser` (non-root) | `APP_ENV=development`, `DB_*`, `AUTH_ACCOUNT_SECRET_VERSION`, `AUTH_SESSION_SECRET` (`tarun-session-key`), `AUTH_ALLOWED_ORIGIN`, `GCS_BUCKET`, `VERTEX_AI_*` |
| Migrate Job | `_BACKEND_IMAGE` | N/A (CLI `alembic upgrade heads`) | `appuser` (non-root) | `APP_ENV=development`, `DB_*` |
| Frontend Service | `_FRONTEND_IMAGE` | `8080` | `nginx` (non-root) | `BACKEND_ORIGIN` (`https://...` backend URI) |
