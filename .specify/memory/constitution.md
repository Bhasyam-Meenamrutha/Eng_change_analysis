<!--
Sync Impact Report
- Version change: template (unversioned) -> 1.0.0 (initial ratification)
- Modified principles:
  - [PRINCIPLE_1_NAME] -> I. Product Scope & Boundaries (NON-NEGOTIABLE)
  - [PRINCIPLE_2_NAME] -> II. Environment, Authentication & Security
  - [PRINCIPLE_3_NAME] -> III. Role Hierarchy, Dedicated Dashboards & Mandatory Workflow
  - [PRINCIPLE_4_NAME] -> IV. Deterministic Accuracy & Anti-Hallucination
  - [PRINCIPLE_5_NAME] -> V. Spec-Driven Delivery & Testing Discipline
- Added sections:
  - Authoritative Technology Stack & Infrastructure Constraints
  - Security, Design System & Delivery Workflow
- Removed sections: None (all template placeholder tokens replaced)
- Follow-up TODOs: None (Tailwind hex values for `primary.DEFAULT` / `secondary.DEFAULT` and `infra/README.md` vs `infra/cloud_sql.tf` drift reconciliation are tracked operationally in `backlog/wave1/BL-001` and `BL-002`)
-->

# Agentic Engineering Change Impact Analyzer Constitution

This constitution governs the **Agentic Engineering Change Impact Analyzer** (`engineering-change-analysis`). Every rule below is non-negotiable across all specifications, plans, tasks, reviews, and implementations.

## Core Principles

### I. Product Scope & Boundaries (NON-NEGOTIABLE)

- ECR support, parametric CAD models, clash fixtures, and seeded mock datasets MUST be strictly limited to these 6 automotive parts only: **Air Intake Duct**, **Rear Spoiler**, **Front Splitter**, **Splash Shield**, **Front Grille**, and **Side Skirt**.
- Seeded mock datasets MUST cover Tier 1 and Tier 2 suppliers, BOM hierarchy, CAD design & details, and sample ECRs consistently aligned by `part_id`.
- Future-scope capabilities MUST NOT be implemented in the current release: detailed internal CAD sub-assemblies, automated email phase alerts, extra parts beyond the 6 listed, and full cutover to Vertex AI Vector Search (an adapter interface only is permitted).

### II. Environment, Authentication & Security (NON-NEGOTIABLE)

- Environment switching MUST use `APP_ENV`:
  - `APP_ENV=dev`: Local development mode using the 3 sample accounts (`design_engineer`, `engineering_manager`, `chief_engineer`) from `.env` (never committed; `.env.example` holds placeholders only).
  - `APP_ENV=development`: Cloud-backed mode authenticating exclusively against GCP Secret Manager `tarun-accounts` (`AUTH_ACCOUNT_SECRET_VERSION`) using Argon2id JSON `{"accounts":[{"username":"...","password_hash":"...","role":"..."}]}` cached for `AUTH_SECRET_CACHE_TTL_SECONDS` (`300s`). Startup MUST fail closed if the secret reference or `AUTH_ALLOWED_ORIGIN` is missing, and `.env` `DEV_USER_*` variables MUST be ignored.
- Authentication MUST use username/password with signed `HttpOnly`, `SameSite=Lax` (`Secure` in `development`) session cookies only. Google OAuth MUST NOT be introduced.
- Because `infra/cloud_run.tf` exposes `roles/run.invoker` to `allUsers` and `infra/product_storage.tf` grants `roles/storage.objectUser` on the entire bucket:
  - Every API endpoint except `/api/health` and `/api/auth/login` MUST enforce authentication (`401`).
  - Every mutating endpoint (`POST`, `PUT`, `PATCH`, `DELETE`) MUST enforce `Origin` validation against `AUTH_ALLOWED_ORIGIN` (`403`).
  - Backend RBAC MUST strictly enforce both endpoint permissions and GCS managed-folder permissions (`403`).
  - Uploads and downloads MUST block path traversal, disallowed extensions, and oversized payloads (`413`/`415`).
  - Passwords, session keys, `.env`, Terraform state files, plan files, and service account keys MUST NOT be logged, committed, or exposed in frontend bundles.

### III. Role Hierarchy, Dedicated Dashboards & Mandatory Workflow (NON-NEGOTIABLE)

- All 3 roles (`design_engineer`, `engineering_manager`, `chief_engineer`) MUST have:
  - A dedicated ECR status-management dashboard where clicking any ECR opens its role-scoped detail view.
  - Access to the shared RAG Chat interface to query BOM, CAD, and related files and assist with drafting or updating ECRs as reviewable Before/After diffs requiring explicit user confirmation (never silently overwriting records).
  - The interactive Babylon.js car design 3D model visible directly inside their role UI (editable parameters and HITL controls for Role 1; read-only inspection and heatmap for Roles 2 and 3).
- **Role 1 — Design Engineer (`design_engineer`):**
  - MUST land on a dashboard with ECR upload and revision re-upload capability (`v1 -> v2 -> ...`).
  - MUST have access to the Change Request Agent (classifies ECR, flags missing specs / `OUT_OF_SCOPE`, returns actionable `recommended_ecr_updates[]` telling the engineer what to update) and the CAD/BOM Agent (affected parts, BOM dependencies, exact OpenCASCADE clash/heatmap metrics, and deterministic `preliminary_risk_score`).
  - Automated fix suggestions MUST be strictly Human-in-the-Loop (HITL): Accept / Modify / Reject before applying to a new ECR revision.
  - Design Engineer decides whether to revise/re-upload or submit to the Engineering Manager.
- **Role 2 — Engineering Manager / Lead Reviewer (`engineering_manager`):**
  - MUST have access to the Supplier Agent (Tier 1 & Tier 2 suppliers, single-source alerts, lead times, PPAP timelines), Manufacturing Agent (production lines, tooling, fixtures, validation requirements), and Cost & Risk Agent (cost breakdown, weighted risk score, `HOLD` or `PROCEED`).
  - **HARD EXCLUSION:** The phrase `"Coordinate with relevant department owners."` MUST NOT appear anywhere in Manufacturing Agent prompts, schemas, outputs, fixtures, UI copy, or reports. Automated negative-assertion tests MUST enforce this exclusion.
  - MUST have Manager comments and the explicit choice to either Send Back to Design Engineer (mandatory comment) OR Approve & Submit to Chief Engineer / CCB.
- **Role 3 — Chief Engineer / CCB Approver (`chief_engineer`):**
  - MUST view the entire consolidated document (all 5 agents, 3D evidence, cost/risk, comments, and revision/decision audit trail).
  - MUST be able to add and edit review comments after review (preserving `is_edited`, `updated_at`, and prior value in audit history).
  - MUST have the explicit choice to Send Back to EITHER Design Engineer OR Engineering Manager (mandatory comment), or issue Approve / Hold / Reject. Approving a `HOLD`-recommended or clashing ECR MUST require an explicit override acknowledgment and justification comment.

### IV. Deterministic Accuracy & Anti-Hallucination (NON-NEGOTIABLE)

- Geometry interference, `clash_volume_mm3`, `min_distance_mm`, and heatmap values MUST be computed exclusively by OpenCASCADE (`cad_engine/`) and MUST NOT be estimated or altered by an LLM.
- Every automated fix suggestion marked verified MUST be re-checked in OpenCASCADE (`clash_volume_mm3 == 0` and `min_distance_mm >= required_clearance_mm`).
- Financial totals (`total_one_time_cost_usd`), `preliminary_risk_score`, full `risk_score`, and forced-`HOLD` rules (unresolved clash or `risk_score >= 70`) MUST be computed deterministically in Python and MUST NOT be guessed by an LLM.
- RAG and agent responses MUST cite retrieved document sources (`[filename p.X / row Y]`) and explicitly flag missing information (`data_gaps[]` / `missing_information_flags[]`) instead of fabricating part numbers, suppliers, or timelines.

### V. Spec-Driven Delivery & Testing Discipline (NON-NEGOTIABLE)

- Implementation MUST follow `backlog/BACKLOG.md` wave by wave (`wave1/BL-001` through `wave5/BL-011`). Completing each wave MUST leave a complete, working, deployable feature slice.
- Code MUST remain clean, minimal, modular, and scoped to ticket boundaries. No unrequested scaffold bloat or speculative abstractions are permitted beyond the explicit adapter ports (`StorageProvider`, `EmbeddingProvider`, `VectorStoreProvider`, `CadAnalysisPort`, `RagContextPort`).
- Every ticket MUST include verifiable automated tests covering happy paths, RBAC (`401`/`403`), origin/CSRF checks, deterministic math/geometry accuracy, excluded-phrase negative assertions, and state-machine invariants before completion.

## Authoritative Technology Stack & Infrastructure Constraints

- **Frontend:** React.js (Vite, `VITE_API_BASE_URL=/api`), Ant Design v5, Tailwind CSS, Montserrat Google Font, Babylon.js (Apache 2.0) for interactive 3D viewing. No unapproved framework substitutions.
- **Backend:** Python FastAPI (container port `8080`), SQLAlchemy 2.x, Alembic (`alembic upgrade heads`).
- **AI / Agents:** Google ADK + Vertex AI (`gemini-3-flash-preview`, `GOOGLE_GENAI_USE_VERTEXAI=TRUE`, `GOOGLE_CLOUD_LOCATION=global`).
- **RAG & Vector Store:** Vertex AI Embeddings explicitly passing `output_dimensionality=768` and task types (`RETRIEVAL_DOCUMENT` for indexing, `RETRIEVAL_QUERY` for querying) + `pgvector` (`VECTOR(768)`) on Cloud SQL PostgreSQL 16 (`ford_forge`) behind a pluggable `VectorStoreProvider` interface for future Vertex AI Vector Search scale-out.
- **Storage:** Google Cloud Storage (`GCS_BUCKET`) using existing managed folders only: `ecr/`, `bom/`, `cad/`, `reference/`, `knowledge/`, and `reports/` (with local-disk fallback when `APP_ENV=dev`).
- **Chat Audit:** BigQuery `tarun_chat.messages` (`created_at`, `username`, `question`, `answer`, `conversation_id`, `session_id`) on cloud runs as best-effort logging (audit-write failures MUST NOT drop user chat responses).
- **3D CAD Engine:** CadQuery / OpenCASCADE (`cad_engine/`), deterministic B-Rep clash (`BRepAlgoAPI_Common`), exact minimum distance (`BRepExtrema_DistShapeShape`), per-vertex heatmap generation, GLB/glTF 2.0 export, and OCCT-verified automated fix suggestions.
- **Existing Terraform & CI/CD Compatibility:** Implementations MUST preserve and target the existing Terraform scripts in `infra/` and GitLab pipeline in `.gitlab-ci.yml` without inventing competing infrastructure stacks:
  - Root `cloudbuild.yaml` accepting `_BACKEND_IMAGE` and `_FRONTEND_IMAGE` substitutions; `backend/Dockerfile` and `frontend/Dockerfile` listening on port `8080`; frontend proxying `/api/*` to `${BACKEND_ORIGIN}`.
  - `cad_engine/Dockerfile` and `cad_engine/cloudbuild.yaml` matching `verify-cad-engine` (`_RUN_REPRO_CHECK`, Docker build context `.` = `cad_engine/`, no image push/deploy).
  - Alembic CLI entrypoint in the backend image for `engineering-change-analysis-migrate` (`alembic upgrade heads`).
  - Two-step `TF_VAR_frontend_origin` rollout and `tarun-accounts` Secret Manager seeding via `add-username-password-accounts`.
  - Stateful `prevent_destroy` Terraform resources (Cloud SQL, DB, PSA, subnet, GCS managed folders) MUST NOT be modified or destroyed without explicit CloudOps approval. Any doc/infra drift MUST be flagged explicitly rather than guessed.

## Security, Design System & Delivery Workflow

- **Frontend Design System:**
  - MUST follow the provided CSS design system: Montserrat Google Font (normalized valid variable weight `100..900`), Tailwind semantic tokens (`primary.DEFAULT`, `secondary.DEFAULT`, `border.DEFAULT`, `border.input`, `background2`, `background3`, `muted`, `white`), slim scrollbars, `.typing-indicator`, `.trapezoid`/`.trapezoidd`, `.homeloader`, `.sidebar-transition`, sticky-header compact AntD tables (`#f8f8f8` selected row), upload dragzone & file chips, and custom notification icons.
  - CSS conflicts MUST be resolved cleanly (single canonical `.ant-switch-checked` token rule; scoped list-style rules so AntD menus, tabs, and breadcrumbs remain unaffected).
  - Babylon.js `Engine` and `Scene` instances MUST be disposed properly on component unmount to prevent WebGL leaks.
- **Delivery & Verification Gates:**
  - All changes pass linting, build, unit/integration tests, and negative security/exclusion assertions before closing any ticket.
  - Cloud deployments MUST run through the existing GitLab CI/CD merge-request plan and manual `main` apply flow; local laptops MUST NOT run `terraform apply`.

## Governance

- This constitution supersedes conflicting conventions, templates, or informal shortcuts across all Spec Kit artifacts (`spec.md`, `plan.md`, `tasks.md`, checklists, and code).
- Amendments MUST be proposed explicitly with rationale, updated via `/speckit.constitution`, documented in the Sync Impact Report, and versioned semantically:
  - **MAJOR:** Backward-incompatible principle removals or redefinitions.
  - **MINOR:** New principles/sections or materially expanded mandatory guidance.
  - **PATCH:** Clarifications, wording, typo fixes, or non-semantic refinements.
- Every pull/merge request and Spec Kit `/speckit.analyze` or review check MUST verify compliance with all 5 Core Principles, authoritative stack rules, existing `infra/` & `.gitlab-ci.yml` contracts, and the Role 2 excluded-phrase check.
- Use `backlog/BACKLOG.md` and `backlog/wave<N>/BL-XXX-<slug>.md` as the authoritative runtime execution roadmap.

**Version**: 1.0.0 | **Ratified**: 2026-12-27 | **Last Amended**: 2026-12-27
