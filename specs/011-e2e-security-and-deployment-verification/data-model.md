# Data Model: Release Verification Record (`BL-011`)

No database tables or migrations are added by `BL-011`. The primary output artifact is the structured release verification record in `docs/RELEASE_VERIFICATION.md`.

## `ReleaseVerificationRecord` (`docs/RELEASE_VERIFICATION.md`)

| Section / Field | Source | Status Semantics |
|---|---|---|
| `Local Automated Test Suites` | `pytest backend/tests` (incl. `security/` & `e2e/`), `npm test -- --run`, `npm run build` | `PASS` / `FAIL` with exact counts |
| `Security Matrix` | `test_rbac_and_origin.py` (dynamic `401`, spoofed `Origin` `403`, cross-role `403`, RAG ACL, path traversal, `413`/`415`, bundle secret scan, excluded phrase) | `PASS` / `FAIL` |
| `Static Deployment Contracts` | `test_deployment_contracts.py` (`APP_ENV=development`, port `8080`, `tarun-session-key`, `cloudbuild.yaml`, `cad_engine/cloudbuild.yaml`, BigQuery 6-col schema, `.gitignore`) | `PASS` / `FAIL` |
| `Dependency Audits` | `npm audit`, `pip-audit` (or explicit `UNAVAILABLE` note) | Exact vulnerability counts by severity |
| `Live Cloud Run / GitLab CI Gates` | External GCP/CI (`build-image`, `verify-cad-engine`, `infra:validate`/`plan`/`apply`, `migrate-db`, `add-username-password-accounts`, `TF_VAR_frontend_origin`, BigQuery live rows, GCS 6 folders, Cloud Logging JSON, `infra/storage_test.tf` cleanup) | `PENDING` until executed in live CI/CloudOps |
| `Sign-Off Metadata` | `pipeline_url`, `frontend_service_url`, sample report keys (`reports/...`), `storage_test.tf` status | Blank placeholders for CloudOps sign-off |
