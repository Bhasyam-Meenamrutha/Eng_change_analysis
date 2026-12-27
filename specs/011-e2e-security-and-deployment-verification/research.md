# Phase 0 Research: E2E Integration, Security & Deployment Verification

## Decision 1: Dynamic Route Discovery for `401` Unauthenticated Probes
- **Decision**: Inspect `app.routes` in `test_rbac_and_origin.py` and iterate every `APIRoute` whose path starts with `/api/`, replacing path parameters (`{ecr_id}` etc.) with safe dummy IDs (`sample-id`), skipping only `/api/health` and `/api/auth/login`.
- **Rationale**: Eliminates blind spots — any newly added endpoint in future waves is automatically verified to enforce `401` without manual test-list upkeep.
- **Alternatives considered**: Hardcoded URL list — brittle and misses newly added routes.

## Decision 2: No Playwright / Chromium Installation (Clarification Q1)
- **Decision**: Run full-stack API E2E via FastAPI `TestClient` (isolated temp SQLite + temp disk) combined with existing Vitest UI tests, static infra/CI contract checks, bundle secret scanning, dependency audits, and `docs/RELEASE_VERIFICATION.md` live smoke runbook.
- **Rationale**: Directly implements Clarification Q1 (Option A); avoids downloading large headless browser binaries while live Cloud Run is unavailable in this environment.

## Decision 3: Static Deployment Contract Verification
- **Decision**: Parse/inspect `infra/cloud_run.tf`, `cloudbuild.yaml`, `cad_engine/cloudbuild.yaml`, `backend/Dockerfile`, `frontend/Dockerfile`, `.gitignore`, and `backend/app/services/bigquery_audit.py` directly inside `pytest`.
- **Rationale**: Catches configuration drift (e.g., accidental `APP_ENV="dev"` in Cloud Run TF or missing `_RUN_REPRO_CHECK`) deterministically offline even when Terraform CLI and Docker daemon are unavailable locally.

## Decision 4: Transparent Dependency Audit Reporting
- **Decision**: Run `npm audit --json` in `frontend/` and check `pip-audit` availability in `backend\.venv`. Record exact exit codes, counts, and mitigation notes in `docs/RELEASE_VERIFICATION.md` — never fabricating zero-vulnerability claims if a tool is missing or reports advisories.
- **Rationale**: Maintains audit integrity for POC release governance.

## Decision 5: Production Bundle Secret Hygiene
- **Decision**: Scan all JS/HTML/CSS assets inside `frontend/dist/` (plus `.env.example`) using regexes for actual `.env` dev passwords (loaded dynamically only if `.env` exists, never printing secret values!), `BEGIN PRIVATE KEY`, `AIza[0-9A-Za-z_-]{35}`, and `"private_key_id"`.
- **Rationale**: Guarantees compiled client bundles never accidentally inline `.env` values or GCP credentials.
