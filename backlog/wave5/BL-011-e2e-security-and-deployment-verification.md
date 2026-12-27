# BL-011: E2E Integration, Security & Deployed Cloud Run Verification

| Field | Value |
|---|---|
| **Number** | BL-011 |
| **Title** | E2E Integration, Security & Deployed Cloud Run Verification |
| **Type** | testing |
| **Domain** | Release & QA |
| **Wave** | 5 |
| **Depends On** | BL-002, BL-004, BL-006, BL-008, BL-010 |

## Description

Final end-to-end verification and security hardening pass against the live GCP environment deployed through `infra/` and `.gitlab-ci.yml`. Validates all 3 roles, `APP_ENV=development` (`tarun-accounts` Secret Manager), exact `TF_VAR_frontend_origin` CSRF protection, `pgvector` + 768-dim Vertex AI Embeddings, GCS managed folder RBAC (critical because runtime SA holds `roles/storage.objectUser` on the whole bucket), BigQuery `tarun_chat.messages` logging, `verify-cad-engine`, all 5 agents, CCB comment editing + dual send-back routing, and PDF/MD report export.

## User Story

As the project team preparing the POC release, we want automated and verified proof that every core feature, role rule, security control, and CI/CD step works reliably on the deployed Cloud Run environment.

## Acceptance Criteria

- Given the deployed `frontend_service_url` running with `APP_ENV=development`:
  1. Unauthenticated requests to every `/api/*` endpoint (except `/api/health` and `/api/auth/login`) return `401`.
  2. Spoofed `Origin` headers on state-changing requests return `403`.
  3. Cross-role calls (Role 1 → Role 2/3, Role 2 → Role 1/3, Role 3 unauthorized draft mutation) return `403`.
  4. Restricted RAG documents never leak to unauthorized roles.
  5. Path-traversal uploads/downloads and disallowed MIME types are blocked.
- Given the full 3-role E2E journey runs on one of the 6 in-scope parts (e.g., **Front Splitter**):
  1. `design_engineer` logs in → opens dedicated status dashboard → uploads ECR + BOM → asks **RAG Chat** a BOM question (cited) & drafts an ECR edit diff → runs **Change Request** (sees ECR update guidance) + **CAD/BOM** (sees affected parts & **preliminary risk score**) → inspects **Babylon.js car 3D model** heatmap & reviews **HITL fix suggestion** → **re-uploads revised ECR (v2)** & verifies updated risk score → submits to Manager.
  2. `engineering_manager` logs in → opens dedicated status dashboard & clicks ECR → views **car 3D model** + uses **RAG Chat** → runs **Supplier** (Tier 1/2), **Manufacturing** (verified **absent**: *"Coordinate with relevant department owners."*), and **Cost & Risk** (`HOLD`/`PROCEED`) → adds Manager comment & tests **Send Back to Design Engineer** → re-submitted → **approves & submits to CCB**.
  3. `chief_engineer` logs in → opens dedicated status dashboard & clicks ECR → views **entire consolidated document + car 3D model** → adds comment → **edits comment** → **sends back to Manager** → re-submitted → **sends back to Design Engineer** → re-submitted → **approves** → exports PDF & Markdown to `reports/`.
- Given live GCP observability checks run after E2E:
  1. `migrate-db` Cloud Run Job passes idempotently.
  2. BigQuery `tarun_chat.messages` contains chat entries matching exact 6-column schema.
  3. GCS managed folders (`ecr/`, `bom/`, `cad/`, `reference/`, `knowledge/`, `reports/`) contain expected versioned artifacts.
  4. Zero secrets, session cookies, or passwords appear in CI logs, Cloud Logging, or frontend bundles.
  5. `verify-cad-engine` passes on GitLab CI (`_RUN_REPRO_CHECK=true`).

## Definition of Done

- [ ] Automated RBAC, CSRF origin, RAG ACL, path-traversal, and excluded-phrase security test suite passes (`pytest`).
- [ ] Dependency scans (`pip-audit`, `npm audit`) show no critical/high unmitigated vulnerabilities.
- [ ] Live Cloud Run Playwright E2E smoke suite passes for all 3 roles + 3D + Chat + Report Export.
- [ ] Structured JSON logging verified in Cloud Logging (request ID, ECR ID, agent latency/model, zero secrets).
- [ ] Sign-off summary records passing GitLab pipeline URL, `frontend_service_url`, sample exported PDF/MD report, and confirmation that `infra/storage_test.tf` cleanup status is tracked.

## Out of Scope

- Load/stress testing for multi-region scale.
- Vertex AI Vector Search cutover and future-scope features (sub-assemblies, email alerts, extra parts).

## Open Questions / Assumptions

- Requires CloudOps variables (`WIF_*`, `TF_VAR_*`, masked `AUTH_USERNAME_PASSWORD_SECRET_JSON`) configured in GitLab CI/CD before live checks.

## Additional Notes

- Double-check `infra/cloud_run.tf` exposes `APP_ENV=development` (not `dev`) and exact `TF_VAR_frontend_origin` before signing off.

## Technical Requirements

**Tests:** `tests/e2e/test_full_ecr_flow.py` (or Playwright spec), `tests/security/test_rbac_and_origin.py`.

**Infra / CI:** `.gitlab-ci.yml` (`build-image`, `infra:plan`, `infra:apply`, `migrate-db`, `add-username-password-accounts`, `verify-cad-engine`).

## Isolation Notes

Cross-cutting verification wave; validates the integrated system end-to-end without introducing new feature scope.
