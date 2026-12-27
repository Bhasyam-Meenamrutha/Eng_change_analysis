# Feature Specification: Role-Aware RAG Engine & Shared BOM/ECR Chat UI (BL-004)

**Feature Branch**: `004-rag-bom-ecr-chat`

**Created**: 2026-12-27

**Status**: Draft

**Input**: User description: "Implement BL-004: Role-Aware RAG Engine & Shared BOM/ECR Chat UI"

## Clarifications

### Session 2026-12-27

- Q: Which default Vertex AI embedding model should `VERTEX_EMBEDDING_MODEL` use in `APP_ENV=development`? → A: Option A — Default to `gemini-embedding-001` (explicit `output_dimensionality=768`, overridable via `VERTEX_EMBEDDING_MODEL`).
- Q: Who should be able to click **Apply to Draft ECR** when the chat's ECR Edit Assistant proposes a Before/After diff? → A: Option A — Only `design_engineer` can apply patches to `ecr/` drafts (creating a new version); Roles 2 & 3 can preview and copy suggestions.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Automatic Indexing & Role-Aware Hybrid Retrieval (Priority: P1)

As an engineering team member (or downstream AI agent in Wave 4), I want every uploaded engineering document, BOM row, and supplier record automatically chunked and indexed with role-based access boundaries so that searches always return relevant, grounded, authorized context.

**Why this priority**: Accurate, role-scoped retrieval is the foundation for both chat answers and all five Wave 4 AI agents.

**Independent Test**: Upload a document or re-index an existing seeded document, confirm chunks with 768-dimensional embeddings are stored (using document-indexing task type), query using query task type, and confirm exact part-number queries find matching BOM/supplier records while restricted documents never leak to unauthorized roles.

**Acceptance Scenarios**:

1. **Given** a document is uploaded via `BL-003` (or manually re-indexed), **When** indexing runs, **Then** extracted text and structured BOM/supplier rows are split into chunks, embedded at exactly **768 dimensions** with the **document retrieval task type**, and stored cleanly without duplicating prior chunks on re-index.
2. **Given** any authenticated user submits a query, **When** retrieval runs, **Then** the query is embedded at **768 dimensions** with the **query retrieval task type** and combined with exact part-number / BOM / supplier matching — strictly filtered by the caller's role permissions before generating any answer.
3. **Given** a document's allowed roles exclude the caller's role, **When** retrieval runs, **Then** zero chunks from that document appear in results or generated answers.
4. **Given** the single `APP_ENV` switch is `dev`, **When** running locally without GCP credentials, **Then** deterministic local 768-dim embeddings, local vector similarity search (SQLite-compatible), and grounded local response synthesis work seamlessly offline.
5. **Given** `APP_ENV` is `development`, **When** running against Terraform/CI infrastructure, **Then** real Vertex AI 768-dim Embeddings, Vertex AI generation (`gemini-3-flash-preview`), PostgreSQL `pgvector` (`VECTOR(768)`), and BigQuery audit logging (`tarun_chat.messages`) are used.

---

### User Story 2 - BOM, Supplier & Document Q&A With Citations (Priority: P1)

As any authenticated user (`design_engineer`, `engineering_manager`, or `chief_engineer`), I want to ask natural-language questions about the existing car BOM, Tier 1 / Tier 2 suppliers, CAD specs, and uploaded ECR/reference files and receive clear answers with expandable source citations.

**Why this priority**: Directly solves manual lookup across fragmented BOM, supplier, and ECR documents for all three roles.

**Independent Test**: Open the chat drawer from each of the three dashboards, ask *"Which Tier 1 & Tier 2 suppliers supply Front Splitter?"* and *"Explain the Air Intake Duct BOM hierarchy"*, verify accurate grounded answers with clickable citations; ask about an unsupported topic/part and verify an honest *"not found in uploaded files"* disclaimer.

**Acceptance Scenarios**:

1. **Given** an authenticated user sends a question in **BOM & Docs Q&A** mode, **When** matching chunks exist, **Then** the answer summarizes grounded facts with source citations (`[filename row/section]`) that users can click to inspect excerpts.
2. **Given** a user asks about a part outside the 6 in-scope parts or facts absent from uploaded files, **When** answered, **Then** the assistant honestly states the information was not found in uploaded files and lists the 6 supported parts when relevant (zero fabricated part numbers, suppliers, or lead times).
3. **Given** a user owns multiple conversations, **When** listing or reopening past conversations, **Then** only that user's own conversations and messages are accessible (`403`/`404` for other users' conversations).
4. **Given** `APP_ENV=development`, **When** a chat turn finishes, **Then** an audit row `{ created_at, username, question, answer, conversation_id, session_id }` is logged best-effort to BigQuery `tarun_chat.messages`; if audit logging fails, the user still receives their chat answer normally.

---

### User Story 3 - ECR Edit Assistant With Safe Diff Preview (Priority: P1)

As a user working on an Engineering Change Request, I want an **ECR Edit Assistant** mode in the chat drawer that helps draft or revise ECR text as a reviewable **Before vs After** change card requiring explicit confirmation before saving — never silently overwriting records.

**Why this priority**: Helps Design Engineers iteratively update their ECR documents (and helps reviewers draft structured guidance) safely with human-in-the-loop control.

**Independent Test**: Switch chat to **ECR Edit Assistant** mode, request an edit (e.g., *"Change Front Splitter extension from 15mm to 30mm and note fastener impact"*), verify a structured diff card (`section`, `before`, `after`, `rationale`) renders, verify nothing changes until explicitly confirmed, and verify unauthorized roles cannot apply draft ECR edits.

**Acceptance Scenarios**:

1. **Given** a user selects **ECR Edit Assistant** mode and requests a change, **When** answered, **Then** the response includes both a grounded explanation and a structured patch preview (`section`, `before`, `after`, `rationale`).
2. **Given** a patch preview is returned, **When** the user has NOT clicked apply/confirm, **Then** the underlying ECR document remains completely unchanged.
3. **Given** a `design_engineer` explicitly confirms a patch on a draft ECR document, **When** submitted, **Then** a new versioned draft artifact is recorded cleanly (with audit metadata) and re-indexed; if a non-creator role attempts to apply a creator draft patch, the request is denied (`403`).

---

### User Story 4 - Persistent Shared Chat Drawer UI (All 3 Roles) (Priority: P2)

As any authenticated user on any role dashboard, I want a persistent, responsive chat drawer styled with the project's design system that opens without losing my current page state, shows an animated typing indicator, supports folder/part filter chips, starter prompts, and conversation history.

**Why this priority**: Replaces Wave 1's placeholder chat slot with a polished, daily-use assistant available across every workspace.

**Independent Test**: Open the chat drawer from all 3 dashboards (`/design-engineer/dashboard`, `/manager/dashboard`, `/ccb/dashboard`), toggle modes, apply a part/folder filter, click a starter prompt, observe the typing indicator, expand a citation excerpt, and switch between past conversations.

**Acceptance Scenarios**:

1. **Given** any signed-in role clicks **BOM & ECR Assistant**, **When** the drawer opens, **Then** it preserves dashboard state, displays mode tabs (**BOM & Docs Q&A** / **ECR Edit Assistant**), folder & 6-part filter chips, starter prompts, and conversation history selector.
2. **Given** a message is in flight, **When** waiting for a reply, **Then** the animated 3-dot typing indicator is visible and disappears once the response or error arrives.
3. **Given** a reply includes citations or an ECR patch suggestion, **When** rendered, **Then** citations expand inline on click and the patch renders as a clean Before vs After diff card with copy and role-gated **Apply to Draft ECR** controls.

---

### Edge Cases

- Sending an empty/whitespace-only message is rejected with clear validation feedback (`422` server-side and disabled submit client-side).
- Re-indexing a document replaces all prior chunks atomically so duplicate excerpts never pollute search results.
- Asking about a document that failed extraction (`FAILED`) or was soft-deleted (`is_deleted=True`) never surfaces stale content.
- Very long documents chunk cleanly with bounded overlap so retrieval preserves context across row/section boundaries.
- A downstream AI/embedding outage in `development` mode returns a readable, retryable error without leaking credentials or stack traces.
- BigQuery audit failures in `development` mode log cleanly without failing the chat response.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST automatically chunk and index uploaded/seeded documents via `BL-003`'s `on_document_uploaded` hook and expose a manual re-index action (`POST /api/documents/{id}/reindex`), replacing prior chunks atomically.
- **FR-002**: Embedding calls MUST explicitly specify **`output_dimensionality=768`** and task type **`RETRIEVAL_DOCUMENT`** when indexing chunks and **`RETRIEVAL_QUERY`** when embedding queries.
- **FR-003**: Vector storage MUST sit behind a pluggable adapter interface (`VectorStoreProvider`) with a `pgvector` (`VECTOR(768)`) implementation for Cloud SQL PostgreSQL 16 (and portable local SQLite vector search in `APP_ENV=dev`), keeping future Vertex AI Vector Search scale-out isolated to a new adapter class.
- **FR-004**: Hybrid retrieval MUST combine vector similarity with exact part-number / BOM / supplier SQL matching, filtering strictly by `allowed_roles`, active (`is_deleted=False`), `INDEXED` status, and optional folder/part filters **before** response generation.
- **FR-005**: System MUST expose `RagContextPort.retrieve(query, role, filters)` cleanly for direct reuse by all five Wave 4 AI agents.
- **FR-006**: System MUST support two chat modes for all 3 roles: **`ask`** (BOM/docs Q&A with inline citations and honest *"not found"* responses) and **`ecr_assist`** (returns narrative + reviewable `suggested_ecr_patch` Before/After diff).
- **FR-007**: Applying an `ecr_assist` patch MUST require an explicit confirmation call (`POST /api/chat/ecr-patch/apply`) restricted exclusively to `design_engineer` (Roles 2 & 3 can preview/copy diffs but receive `403` on apply; never silently mutating files).
- **FR-008**: System MUST persist per-user conversations and messages and enforce owner-only access to conversation history (`403`/`404` for other users).
- **FR-009**: In `APP_ENV=development`, completed chat turns MUST log `{ created_at, username, question, answer, conversation_id, session_id }` best-effort to BigQuery `tarun_chat.messages` without failing the chat response on audit errors.
- **FR-010**: System MUST follow the single `APP_ENV` switch: `APP_ENV=dev` runs 100% locally offline (deterministic 768-dim local embedder, local vector search, grounded local answer synthesizer, no-op audit logger); `APP_ENV=development` uses Vertex AI Embeddings, Gemini (`gemini-3-flash-preview`), Cloud SQL `pgvector`, and BigQuery audit logging.
- **FR-011**: System MUST replace Wave 1's placeholder chat slot with the live, persistent `RagChatDrawer` across all 3 role dashboards using the project's CSS reference (`.typing-indicator`, `.ant-drawer-header`, `.markdown-style`, `.custom-tag-style`).

### Key Entities *(include if feature involves data)*

- **DocumentChunk**: Indexed text/table slice (`id`, `document_id`, `chunk_index`, `content`, `metadata_json`, `embedding` 768-dim, `token_count`, `created_at`).
- **ChatConversation**: Per-user conversation thread (`conversation_id`, `session_id`, `username`, `role`, `title`, `created_at`, `updated_at`).
- **ChatMessage**: Single turn (`id`, `conversation_id`, `direction` `user|assistant`, `mode` `ask|ecr_assist`, `content`, `citations_json`, `suggested_ecr_patch_json`, `created_at`).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of embedding calls explicitly pass `output_dimensionality=768` and the correct task type (`RETRIEVAL_DOCUMENT` for indexing, `RETRIEVAL_QUERY` for querying), verified by automated unit tests.
- **SC-002**: 100% of restricted-role document tests confirm zero unauthorized chunk leakage in retrieval or generated answers.
- **SC-003**: Exact part-number and BOM/supplier queries across all 6 in-scope parts return accurate, cited answers referencing real seeded filenames/rows.
- **SC-004**: 100% of `ecr_assist` suggestions require explicit confirmation before writing any change, and unauthorized roles receive `403`.
- **SC-005**: BigQuery audit payload matches `infra/backend_app.tf` exact 6-column schema, and simulated BigQuery failure never breaks chat delivery.
- **SC-006**: All 3 role dashboards open and use the live Chat Drawer with typing indicator, filters, citations, diff preview, and history cleanly.

## Assumptions

- **Vertex Embedding Model**: Defaults to `gemini-embedding-001` (explicit `output_dimensionality=768` + `RETRIEVAL_DOCUMENT`/`RETRIEVAL_QUERY` task types), overridable anytime via env var `VERTEX_EMBEDDING_MODEL`.
- **Local `APP_ENV=dev` Synthesizer**: Without GCP credentials in local `dev`, the local grounded responder builds crisp, deterministic Markdown answers directly from the highest-scoring retrieved BOM/supplier/ECR chunks (with real citations and structured `suggested_ecr_patch` diffs) so full chat + citations + diff UI works immediately offline!
- **Draft ECR Patch Target**: Since formal `ecr_records` workflow table arrives in `BL-007` (Wave 4), `POST /api/chat/ecr-patch/apply` in `BL-004` applies confirmed patches cleanly as a new versioned Markdown/text revision inside `ecr/` (`BL-003` storage + `documents` table) and exposes a hook ready for `BL-007` record sync.
