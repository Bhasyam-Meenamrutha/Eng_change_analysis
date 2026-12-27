# Agentic Engineering Change Impact Analyzer — Product Backlog

**Project Type:** Agentic AI-powered Engineering Change Impact Analyzer (`engineering-change-analysis`)
**Development Methodology:** Spec-Driven Development (SDD)
**Deployment Target:** GCP Cloud Run + Cloud SQL PostgreSQL (`pgvector`) + GCS + BigQuery + Vertex AI (existing [infra/](../infra) & [.gitlab-ci.yml](../.gitlab-ci.yml))

Detailed per-item specs live in `backlog/wave<N>/BL-XXX-<slug>.md`.

**11 items across 5 compact, deployable waves.** Zero standalone scaffold-only tickets — every wave delivers a complete, working, deployable feature slice end-to-end:

- **Wave 1 (`BL-001`, `BL-002`):** Interactive Login Page (provided CSS theme), `APP_ENV` (`dev` ↔ `development`) username/password auth + `tarun-accounts` Secret Manager, role-based shell with Design Engineer upload landing dashboard, **and** full Docker / Cloud Build / CI-CD deploy wiring so Wave 1 runs live on Cloud Run.
- **Wave 2 (`BL-003`, `BL-004`):** ECR, BOM, CAD, and reference document upload into GCS managed folders, PostgreSQL `pgvector` + 768-dim Vertex AI Embeddings, BigQuery `tarun_chat.messages` logging, and **shared RAG Chat UI for all 3 roles** to understand existing car BOM/details and help modify ECR documents.
- **Wave 3 (`BL-005`, `BL-006`):** Reproducible `cad_engine/` (CadQuery / OpenCASCADE) for the 6 in-scope parts, true B-Rep clash & minimum-distance heatmap, automated fix suggestions, and interactive **Babylon.js (Apache 2.0)** 3D web viewer.
- **Wave 4 (`BL-007`, `BL-008`):** Google ADK + Vertex AI (`gemini-3-flash-preview`) 5-agent pipeline — Role 1 (`Change Request` with ECR update guidance, `CAD/BOM`, **re-upload revisions & preliminary technical risk score**, HITL fix acceptance, submit to Manager) and Role 2 (`Supplier` Tier 1/2 & PPAP, `Manufacturing` without *"Coordinate with relevant department owners."*, `Cost & Risk` with `HOLD`/`PROCEED`, **Manager comments + Send Back to Design Engineer OR approve/submit to CCB**).
- **Wave 5 (`BL-009` – `BL-011`):** Role 3 (`chief_engineer`) full-document review (with **car 3D model in UI**), **editable comments**, **send-back choice to either Design Engineer OR Engineering Manager**, consolidated PDF/MD report export to `reports/`, and end-to-end security + deployed Cloud Run verification.

---

## Decomposition Rules

1. **No unnecessary scaffold tickets:** Project setup, Dockerfiles, and DB migrations live directly inside the first real feature/deploy wave (`Wave 1`) so every wave ships usable functionality.
2. **Deploy-ready per wave:** Every wave compiles, passes tests, passes `alembic upgrade heads`, and works cleanly with the existing Terraform scripts in `infra/` and pipelines in `.gitlab-ci.yml`.
3. **Exact scope — 6 parts only:** *Air Intake Duct, Rear Spoiler, Front Splitter, Splash Shield, Front Grille, Side Skirt*.
4. **Role rules enforced:**
   - **Role 1 — Design Engineer (`design_engineer`):** Dedicated ECR status dashboard (click ECR to open details) with upload & **re-upload revision loop**; runs **Change Request Agent** (report + what ECR changes to make) & **CAD/BOM Agent** (affected parts + **preliminary CAD/BOM risk score** to decide revise vs submit to Manager); HITL fix-suggestion approval; **car 3D model in UI**.
   - **Role 2 — Engineering Manager / Lead Reviewer (`engineering_manager`):** Dedicated ECR status dashboard (click ECR to open details); runs **Supplier Agent** (Tier 1 & Tier 2, PPAP), **Manufacturing Agent** (*excludes "Coordinate with relevant department owners."*), and **Cost & Risk Agent** (financial cost, full risk score, `HOLD` / `PROCEED`); **comments + Send Back to Design Engineer OR approve/submit to Chief Engineer / CCB**; **car 3D model in UI**.
   - **Role 3 — Chief Engineer / CCB Approver (`chief_engineer`):** Dedicated ECR status dashboard (click ECR to open details); views **entire consolidated document** (all 5 agents + **car 3D model in UI**); **add/update comments after review**; **choice to send back to either Design Engineer OR Engineering Manager** (or Approve / Hold / Reject).
   - **All 3 Roles:** Shared **RAG Chat** interface to query BOM, CAD, and related files (and help draft/edit ECR docs), plus **interactive car design 3D model visible in all 3 role UIs**.
   - **Mocked POC Data:** Cohesive mock dataset covering **Tier 1 & Tier 2 suppliers, BOM hierarchy, CAD design & details, and sample ECRs** across the 6 in-scope parts.
5. **Fixed `Type` taxonomy:** `feature` | `devops` | `testing`.
6. **Note on existing infra ticket references:** `infra/README.md` and `.gitlab-ci.yml` mention legacy IDs (`BL-003` for `cad_engine`, `BL-006` for embeddings, `BL-009` for deploy wiring, `BL-010` for `tarun-accounts`). Those exact capabilities are mapped directly in the table below.

---

## 1. Summary Table

| ID | Title | Type | Domain | Short Description | Wave | Depends On | Infra Ref |
|---|---|---|---|---|---|---|---|
| BL-001 | Interactive Login UI, `APP_ENV` Auth & Role Shell | feature | Identity & Access | React + AntD/Tailwind login page from provided CSS reference, `.env` 3 sample accounts switched by `APP_ENV` (`dev`/`development`), Secret Manager `tarun-accounts` Argon2id auth, role guards & Design Engineer upload dashboard. | 1 | None | `tarun-accounts`, `AUTH_*` |
| BL-002 | Containerization, CI/CD & Cloud Deployment Wiring | devops | Platform & Deployment | `backend/Dockerfile`, `frontend/Dockerfile`, root `cloudbuild.yaml`, Alembic baseline (`ford_forge` + `pgvector`), two-step `TF_VAR_frontend_origin` rollout, and infra doc/drift alignment so Wave 1+ deploys cleanly on Cloud Run. | 1 | BL-001 | `cloud_run.tf`, `cloud_sql.tf`, `.gitlab-ci.yml` |
| BL-003 | ECR, BOM & Reference Upload with GCS Storage | feature | Documents & Data | Real multipart upload (ECR/BOM/CAD/reference/knowledge), role-checked GCS managed folders, structured BOM & Tier 1/2 supplier ingestion into PostgreSQL, and Design Engineer upload library UI. | 2 | BL-001, BL-002 | `product_storage.tf`, `ford_forge` |
| BL-004 | Role-Aware RAG Engine & Shared BOM/ECR Chat UI | feature | RAG & Chat | Vertex AI Embeddings (768-dim, `RETRIEVAL_DOCUMENT`/`RETRIEVAL_QUERY`) + `pgvector` (Vector Search adapter), BigQuery `tarun_chat.messages` logging, and Chat Drawer for all 3 roles to query BOM & draft ECR edits. | 2 | BL-003 | `cloud_sql.tf`, `tarun_chat.messages` |
| BL-005 | CadQuery/OpenCASCADE 3D CAD Engine, B-Rep Clash & Fix Suggestions | feature | 3D CAD Engine | `cad_engine/` (`Dockerfile` + `cloudbuild.yaml` for `verify-cad-engine`), parametric models for 6 parts, true B-Rep clash & min-distance heatmap, verified automated fix suggestions, GLB export & CAD API. | 3 | BL-002 | `.gitlab-ci.yml` (`verify-cad-engine`) |
| BL-006 | Interactive Babylon.js 3D Viewer & Heatmap UI | feature | 3D Visualization | Babylon.js (Apache 2.0) web viewer with shaded/wireframe/X-ray/heatmap modes, mm legend, witness-point clash focus, part tree for 6 parts, parameter tweaks, and one-click preview of automated fixes. | 3 | BL-005 | `frontend` Cloud Run |
| BL-007 | Role 1 Pipeline: Change Request & CAD/BOM Agents | feature | AI Agents (Role 1) | Google ADK + Vertex AI (`gemini-3-flash-preview`) orchestrator, ECR workflow state machine, **Change Request Agent** (report + ECR update guidance) & **CAD/BOM Agent** (affected parts + **preliminary risk score**), **re-upload new ECR revisions**, HITL fix approval, Role 1 dashboard & click-to-detail view, submit to Manager. | 4 | BL-003, BL-004, BL-005, BL-006 | `VERTEX_AI_*`, `aiplatform.user` |
| BL-008 | Role 2 Pipeline: Supplier, Manufacturing & Cost/Risk Agents | feature | AI Agents (Role 2) | **Supplier Agent** (Tier 1/2, single-source, PPAP), **Manufacturing Agent** (*excludes "Coordinate with relevant department owners."*), **Cost & Risk Agent** (cost, full risk score, `HOLD`/`PROCEED`), **Manager comments + Send Back to Design Engineer OR submit to CCB**, Role 2 dashboard & click-to-detail view. | 4 | BL-007 | `VERTEX_AI_*`, `aiplatform.user` |
| BL-009 | Role 3 CCB Full-Document Review, Comments & Routing | feature | CCB Review & Workflow | Chief Engineer unified full-document view (all 5 agents + 3D evidence), **editable review comments with audit trail**, **send-back choice to either Design Engineer OR Engineering Manager**, Approve/Hold/Reject & rework timeline. | 5 | BL-006, BL-008 | `ford_forge` |
| BL-010 | Consolidated Impact Report Export (`reports/`) | feature | Reporting | Deterministic PDF & Markdown consolidated impact dossier covering all 5 agents, clash/fix summary, cost breakdown, CCB comments & decision history, versioned under GCS `reports/`. | 5 | BL-009 | `product_storage.tf` (`reports/`) |
| BL-011 | E2E Integration, Security & Deployed Cloud Run Verification | testing | Release & QA | Full RBAC/origin/GCS-folder security checks, CI/CD + `migrate-db` + `tarun-accounts` live rollout validation, negative check for excluded Role 2 phrase, and 3-role E2E acceptance suite. | 5 | BL-002, BL-004, BL-006, BL-008, BL-010 | All `infra/` & `.gitlab-ci.yml` |

---

## 2. Wave-by-Wave Breakdown

| Wave | Folder | Tickets | Deployable Feature Milestone |
|---|---|---|---|
| **Wave 1** | [`wave1/`](wave1/) | `BL-001`, `BL-002` | **Live Login & Role Shell:** Users log in with `.env` (`dev`) or Secret Manager `tarun-accounts` (`development`), Design Engineer lands on dashboard with upload panel; deploys cleanly on Cloud Run with Alembic `ford_forge` baseline. |
| **Wave 2** | [`wave2/`](wave2/) | `BL-003`, `BL-004` | **Live Docs & Shared RAG Chat:** Files upload to GCS managed folders, BOM/suppliers index into `pgvector` (768-dim), and all 3 roles chat with BOM/ECR files (logged to BigQuery `tarun_chat.messages`). |
| **Wave 3** | [`wave3/`](wave3/) | `BL-005`, `BL-006` | **Live 3D CAD Clash & Babylon.js Viewer:** OpenCASCADE computes true B-Rep clash, min-distance heatmap & verified fix suggestions for all 6 parts; Babylon.js renders them interactively. |
| **Wave 4** | [`wave4/`](wave4/) | `BL-007`, `BL-008` | **Live 5-Agent Pipeline (Role 1 + Role 2):** Design Engineer runs Agents 1–2 and submits; Manager runs Agents 3–5 (`HOLD`/`PROCEED`) and submits to CCB. |
| **Wave 5** | [`wave5/`](wave5/) | `BL-009`, `BL-010`, `BL-011` | **Full Product Live & Verified:** Chief Engineer reviews entire document, edits comments, routes back to Design Engineer **or** Manager, approves, exports PDF/MD reports, and full E2E/security passes on GCP. |

---

## 3. Dependency Graph

```mermaid
flowchart LR
    subgraph W1["Wave 1 — Auth UI & Deploy"]
        BL001["BL-001 Login UI, APP_ENV Auth & Role Shell"]
        BL002["BL-002 Docker, CI/CD & Cloud Deploy"]
    end

    subgraph W2["Wave 2 — Docs & RAG Chat"]
        BL003["BL-003 Upload, GCS & BOM/Supplier Data"]
        BL004["BL-004 pgvector RAG & Shared Chat UI"]
    end

    subgraph W3["Wave 3 — 3D CAD & Babylon.js"]
        BL005["BL-005 OpenCASCADE Engine & Fix API"]
        BL006["BL-006 Babylon.js 3D Viewer"]
    end

    subgraph W4["Wave 4 — 5-Agent Pipeline"]
        BL007["BL-007 Role 1: CR & CAD/BOM Agents"]
        BL008["BL-008 Role 2: Supplier, Mfg & Cost/Risk"]
    end

    subgraph W5["Wave 5 — CCB, Reports & QA"]
        BL009["BL-009 Role 3 CCB, Comments & Routing"]
        BL010["BL-010 Consolidated PDF/MD Report"]
        BL011["BL-011 E2E Security & Live Verify"]
    end

    BL001 --> BL002
    BL001 --> BL003
    BL002 --> BL003
    BL003 --> BL004
    BL002 --> BL005
    BL005 --> BL006
    BL003 --> BL007
    BL004 --> BL007
    BL005 --> BL007
    BL006 --> BL007
    BL007 --> BL008
    BL006 --> BL009
    BL008 --> BL009
    BL009 --> BL010
    BL002 --> BL011
    BL004 --> BL011
    BL006 --> BL011
    BL008 --> BL011
    BL010 --> BL011
```

---

## 4. Tech Stack & Existing Infra Alignment

| Layer | Technology | Terraform / CI Binding |
|---|---|---|
| Frontend | React.js (Vite, `VITE_API_BASE_URL=/api`), Ant Design, Tailwind CSS, Montserrat font, Babylon.js (Apache 2.0) | `engineering-change-analysis-frontend` (port `8080`, `BACKEND_ORIGIN`) |
| Backend | Python FastAPI, SQLAlchemy, Alembic (`alembic upgrade heads`) | `engineering-change-analysis-backend` (port `8080`) & `engineering-change-analysis-migrate` job |
| AI / Agents | Google ADK, Vertex AI (`gemini-3-flash-preview`, `GOOGLE_GENAI_USE_VERTEXAI=TRUE`, `GOOGLE_CLOUD_LOCATION=global`) | `infra/cloud_run.tf`, `roles/aiplatform.user` |
| Vector / RAG | Vertex AI Embeddings (`768` dims, `RETRIEVAL_DOCUMENT` / `RETRIEVAL_QUERY`) + `pgvector` on Cloud SQL PostgreSQL 16 (`ford_forge`) → pluggable adapter for Vertex AI Vector Search | `infra/cloud_sql.tf` (`tarun-postgres`) |
| Storage | GCS existing bucket (`GCS_BUCKET`), managed folders `ecr/`, `bom/`, `cad/`, `reference/`, `knowledge/`, `reports/` | `infra/product_storage.tf` (`roles/storage.objectUser` → backend enforces role scoping) |
| Chat Audit | BigQuery `tarun_chat.messages` (`created_at`, `username`, `question`, `answer`, `conversation_id`, `session_id`) | `infra/backend_app.tf` |
| Auth & Secrets | `.env` sample accounts (`APP_ENV=dev`) ↔ Secret Manager `tarun-accounts` Argon2id JSON (`APP_ENV=development`) | `infra/backend_app.tf`, `.gitlab-ci.yml` (`add-username-password-accounts`) |
| 3D CAD | CadQuery / OpenCASCADE (`cad_engine/`) | `.gitlab-ci.yml` (`verify-cad-engine`) |

---

## 5. Future Scope (Out of Current Waves)

- Detailed internal CAD sub-assemblies beyond the 6 exterior/aerodynamic parts
- Email alerting when a workflow phase completes
- Expanding ECR support beyond the 6 initial parts
- Cutover from `pgvector` (POC) to Vertex AI Vector Search (scale) using Wave 2's adapter interface
