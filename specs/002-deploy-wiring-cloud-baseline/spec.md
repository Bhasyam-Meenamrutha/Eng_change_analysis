# Feature Specification: Containerization, CI/CD & Cloud Deployment Wiring (BL-002)

**Feature Branch**: `002-deploy-wiring-cloud-baseline`

**Created**: 2026-12-27

**Status**: Draft

**Input**: User description: "Implement BL-002: Containerization, CI/CD & Cloud Deployment Wiring matching existing infra/ and .gitlab-ci.yml"

## Clarifications

### Session 2026-12-27

- Q: How should `AUTH_SESSION_SECRET` be supplied on Cloud Run in `APP_ENV=development`? → A: Reference the existing `google_secret_manager_secret.session` (`tarun-session-key`, version `latest`) via Cloud Run `value_source.secret_key_ref` (zero new IAM/resources needed; add an enabled random version before testing cloud login).
- Q: How should the subnet/Shared-VPC drift between `infra/README.md` and `infra/cloud_sql.tf` / `infra/variables.tf` be resolved? → A: Do NOT touch `prevent_destroy` resources in `infra/cloud_sql.tf`; update `infra/README.md` to match the existing `.tf` definitions and record `DB_PASSWORD` Secret Manager migration and `storage_test.tf` removal as explicit CloudOps-approved follow-up notes.
- Q: Should `APP_ENV` in `infra/cloud_run.tf` change from `"dev"` to `"development"`? → A: Yes — change both `backend` service and `migrate` job to `"development"` so Cloud Run fails closed to `tarun-accounts` and never enables dev sample logins.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Reproducible Service Packaging & Build Pipeline (Priority: P1)

As a platform engineer deploying through the existing GitLab CI/CD pipeline, I want reproducible container packaging and cloud build configuration for both the backend service and the frontend web service so that merging to `main` builds and publishes both artifacts without manual steps.

**Why this priority**: Without matching build definitions and ignore rules, the existing CI/CD pipeline cannot package or deploy Wave 1 (or any later wave).

**Independent Test**: Run local container builds for both services, verify both start cleanly on port `8080`, exclude secrets and local artifacts, and confirm the build pipeline configuration accepts the exact image substitution names referenced by `.gitlab-ci.yml`.

**Acceptance Scenarios**:

1. **Given** the repository is built by the existing CI/CD build job, **When** image build substitutions for backend and frontend are supplied, **Then** both service images are built from clean contexts and pushed to the configured artifact registry repository.
2. **Given** the backend image runs inside a container runtime, **When** launched with cloud-style environment variables, **Then** it serves requests on port `8080` as a non-root user and includes the database migration command entrypoint required by the existing migration job.
3. **Given** the frontend image runs inside a container runtime with the backend origin configured, **When** a browser requests application pages or `/api/*` paths on port `8080`, **Then** static SPA routes load cleanly (including direct refreshes on nested routes) and `/api/*` requests are forwarded to the backend origin preserving session cookies and request origin headers.
4. **Given** build context packaging runs, **When** ignore rules are applied, **Then** local secrets (`.env`), git history, virtual environments, node dependencies, build outputs, and Terraform state/plan files are never included inside built images.

---

### User Story 2 - Idempotent Database Migration Baseline (Priority: P1)

As a platform operator running database migrations inside the private cloud network, I want a versioned, idempotent migration baseline that prepares the target database for vector similarity search so that future RAG and workflow tables apply cleanly without manual database commands.

**Why this priority**: The existing cloud migration job invokes the database migration command on every release; it must succeed idempotently from an empty database before Wave 2 begins.

**Independent Test**: Verify the migration configuration loads database connection settings cleanly from environment variables (supporting both explicit URL override and `DB_HOST`/`DB_PORT`/`DB_NAME`/`DB_USER`/`DB_PASSWORD` fields), resolves a single clean migration head, and executes the initial vector-extension migration idempotently.

**Acceptance Scenarios**:

1. **Given** the existing migration job executes `alembic upgrade heads` inside the private cloud network, **When** run against an empty PostgreSQL 16 database (`ford_forge`), **Then** the migration enables the `vector` extension (`CREATE EXTENSION IF NOT EXISTS vector;`) and completes cleanly with exit status `0`.
2. **Given** the same migration job runs a second time against an already migrated database, **When** executed, **Then** it performs zero destructive actions and exits `0`.
3. **Given** database credentials are missing during migration startup, **When** invoked, **Then** startup fails clearly with a readable message without printing password values.

---

### User Story 3 - Safe Cloud Run Configuration & Infra Drift Reconciliation (Priority: P2)

As a cloud operator reviewing infrastructure merge requests, I want documented drift between the existing infrastructure README and Terraform definitions reconciled carefully — without touching protected stateful resources — so that cloud deployments enforce production-safe authentication settings and follow a clear two-step rollout runbook.

**Why this priority**: Existing infrastructure currently configures `APP_ENV=dev` in Cloud Run and contains minor naming/VPC documentation mismatches that could cause confusion or unsafe cloud auth behavior if left undocumented.

**Independent Test**: Review the updated infrastructure files and rollout runbook to verify: (a) cloud runtime `APP_ENV` is aligned with `development` mode (no dev sample login fallback), (b) protected stateful resources remain completely unaltered, (c) known README/Terraform discrepancies are explicitly documented and reconciled without modifying protected resource identities, and (d) the two-step origin rollout + secret seeding sequence is documented step-by-step.

**Acceptance Scenarios**:

1. **Given** the backend and migration cloud runtime configurations, **When** reviewed, **Then** `APP_ENV` is set to `development` (ensuring cloud deployments fail closed to the managed account secret and never accept local sample accounts).
2. **Given** protected stateful infrastructure (database instance, database, subnet, peering connection, managed storage folders), **When** changes are proposed, **Then** zero destructive changes or identity changes are introduced.
3. **Given** a greenfield or Wave 1 operator follows the deployment runbook, **When** performing rollout pass 1 (placeholder origin) → setting the exact `TF_VAR_frontend_origin` → rollout pass 2 → running database migration → seeding Argon2id accounts, **Then** every required variable, CI job name, and verification check is explicitly listed.
4. **Given** the open CloudOps review items (authoritative subnet name, Shared VPC doc wording, optional Secret Manager migration for `DB_PASSWORD`, and removal timing for temporary smoke-test bucket), **When** inspected, **Then** each item is cleanly resolved or explicitly called out with safe recommendations in the runbook/README.

---

### Edge Cases

- SPA client-side deep-link refresh (e.g., refreshing `/design-engineer/dashboard` or `/login`) must serve `index.html` instead of a 404 from the web server.
- Backend origin containing an HTTPS scheme with or without trailing slash must be proxied cleanly without double slashes or broken `Host`/`Origin` headers (including SNI for Cloud Run HTTPS origins).
- Missing `BACKEND_ORIGIN` on frontend container startup should fail cleanly with a readable error instead of starting a broken proxy.
- Secrets (`DB_PASSWORD`, `AUTH_SESSION_SECRET`, `.env`) must never be baked into Docker layers, echoed in build logs, or printed in migration errors.
- Local environments without Terraform CLI installed must still clearly document exact CI validation steps rather than fabricating validation results.
- Wave 1 `APP_ENV=development` cloud deploys require `AUTH_SESSION_SECRET` (or documented secret/env binding) in addition to `AUTH_ACCOUNT_SECRET_VERSION` and `AUTH_ALLOWED_ORIGIN` — catch and align this gap cleanly!

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST provide container build definitions for both the backend service and the frontend web service, each listening on port `8080` and running with least-privilege (non-root) execution where supported by the runtime image.
- **FR-002**: System MUST provide a root cloud build configuration matching `.gitlab-ci.yml`'s exact build command and image substitution names (`_BACKEND_IMAGE`, `_FRONTEND_IMAGE`).
- **FR-003**: System MUST provide a `.dockerignore` excluding local secrets (`.env`, `.env.*`), version control data, virtual environments, node modules, build caches, backlog docs, and Terraform state/plan files.
- **FR-004**: The frontend container MUST bake the API base prefix (`/api`) at build time, serve static assets with SPA history fallback, and reverse-proxy `/api/*` requests to `${BACKEND_ORIGIN}` while forwarding `Cookie`, `Origin`, `Referer`, and HTTPS SNI headers accurately.
- **FR-005**: The backend container MUST expose the FastAPI application on port `8080` and include database migration tooling executable via `alembic upgrade heads` (matching the existing migration job).
- **FR-006**: System MUST provide a clean database session helper and versioned initial migration enabling the PostgreSQL `vector` extension (`CREATE EXTENSION IF NOT EXISTS vector;`) idempotently, loading `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD` safely (without logging credentials).
- **FR-007**: System MUST align the cloud runtime `APP_ENV` setting with `development` mode (no local sample login fallback) AND ensure `AUTH_SESSION_SECRET` is properly satisfied in cloud runtime configuration (without hardcoding secrets in Terraform or Git!).
- **FR-008**: System MUST reconcile or clearly document every known infrastructure drift item (`infra/README.md` subnet name vs `infra/cloud_sql.tf`, Shared VPC wording vs `infra/variables.tf`, `DB_PASSWORD` Secret Manager evaluation, and `infra/storage_test.tf` removal plan) without altering any `prevent_destroy` resource identities.
- **FR-009**: System MUST include a concise deployment runbook covering the two-step `TF_VAR_frontend_origin` rollout, `migrate-db` execution, `add-username-password-accounts` seeding, health check, and rollback/retry guidance.

### Key Entities *(include if feature involves data)*

- **Container Build Artifact**: Backend service image and frontend static+proxy image tagged by commit SHA and pushed to the project's artifact registry repository.
- **Database Migration Revision (`0001_enable_pgvector`)**: Initial idempotent schema revision preparing the `ford_forge` PostgreSQL 16 database for `pgvector` embeddings in Wave 2.
- **Deployment Rollout Record (Runbook)**: Ordered CI/CD variables, manual job gates, and verification checks tying `infra/` and `.gitlab-ci.yml` together.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Backend and frontend container images build cleanly with zero secret files inside either build context or final image layer.
- **SC-002**: When running the built frontend container pointed at the built backend container on port `8080`, `GET /api/health` returns `200`, SPA deep-link refreshes return `200` (`index.html`), and session cookies propagate cleanly across login and session check.
- **SC-003**: Database migration resolves a single clean head revision, passes dry-run/offline SQL generation and unit tests without printing credentials, and executes idempotently when run against PostgreSQL 16 + `pgvector`.
- **SC-004**: 100% of `.gitlab-ci.yml` referenced root files (`backend/Dockerfile`, `frontend/Dockerfile`, `cloudbuild.yaml`, `.dockerignore`) exist and match every substitution/command contract verbatim.
- **SC-005**: 0 `prevent_destroy` Terraform resources are modified, renamed, or destroyed.

## Assumptions

- **Cloud Session Key Binding**: `infra/backend_app.tf` already provisions `google_secret_manager_secret.session` (`tarun-session-key`) with runtime `secretAccessor` IAM! Binding `AUTH_SESSION_SECRET` to that existing secret (via Cloud Run `value_source.secret_key_ref`) is the cleanest, zero-new-resource way to satisfy `BL-001`'s fail-closed `APP_ENV=development` requirement — or documenting the exact secret version requirement!
- **Terraform CLI Availability**: Terraform is not installed on the local development laptop; formatting/validation checks will be executed carefully by inspection locally and officially in GitLab CI (`infra:validate` / `infra:plan`).
- **`cad_engine/` Scope**: `cad_engine/Dockerfile` and `cad_engine/cloudbuild.yaml` belong to `BL-005` (Wave 3) and are explicitly excluded here.
- **Non-Root Nginx**: Use `nginxinc/nginx-unprivileged:1.27-alpine` (listens natively on port `8080` as non-root `nginx` user) to satisfy least-privilege container execution cleanly.
