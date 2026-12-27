# BL-004: Role-Aware RAG Engine & Shared BOM/ECR Chat UI

| Field | Value |
|---|---|
| **Number** | BL-004 |
| **Title** | Role-Aware RAG Engine & Shared BOM/ECR Chat UI |
| **Type** | feature |
| **Domain** | RAG & Chat |
| **Wave** | 2 |
| **Depends On** | BL-003 |

## Description

Delivers the centralized, role-aware **RAG pipeline and interactive Chat Interface available to all 3 roles**. Indexes uploaded ECR, BOM, CAD metadata, reference, and knowledge documents into PostgreSQL `pgvector` (`VECTOR(768)`) using Vertex AI Embeddings (**explicitly requesting 768 dimensions and `RETRIEVAL_DOCUMENT` / `RETRIEVAL_QUERY` task types** as required by `infra/README.md`). Uses a pluggable `VectorStoreProvider` interface so scaling from `pgvector` (POC) to Vertex AI Vector Search (scale) requires only a new adapter.

Chat helps **all 3 users**:
1. Understand the existing car BOM, part hierarchy, suppliers, and engineering documents (with cited answers).
2. Draft or propose structured edits to ECR documents (returned as reviewable **Before vs After** diffs, never silently overwriting approved ECRs).

Logs chat activity to BigQuery `tarun_chat.messages` (`infra/backend_app.tf`) when `APP_ENV=development`.

## User Story

As any authenticated user (`design_engineer`, `engineering_manager`, or `chief_engineer`), I want a chat drawer to ask questions about our car BOM and engineering files and get help drafting/modifying ECR documents, with grounded citations and safe diff previews.

## Acceptance Criteria

- Given a document is uploaded via `BL-003`, when indexed, then text/rows are chunked and embedded via `EmbeddingProvider` explicitly passing **`output_dimensionality=768`** and **`task_type="RETRIEVAL_DOCUMENT"`** (and `task_type="RETRIEVAL_QUERY"` at query time); unit tests assert these exact kwargs.
- Given a user queries the RAG Chat (e.g., *"Which Tier 1 & Tier 2 suppliers supply Front Splitter?"* or *"Explain the Air Intake Duct BOM hierarchy"*), when retrieval executes, then hybrid search (`pgvector` cosine similarity + exact part-number/SQL lookup over `bom_items`/`suppliers`) filters strictly by caller's `allowed_roles` **before** calling `RAG_GENERATION_MODEL` (`gemini-3-flash-preview`).
- Given the user switches chat to **ECR Edit Assistant** mode and asks to modify an ECR (e.g., *"Change Front Splitter extension from 15mm to 30mm and note fastener impact"*), when answered, then the API returns both a grounded narrative and a structured `suggested_ecr_patch` (`section`, `before`, `after`, `rationale`) rendered as an interactive diff card; applying a patch requires an explicit confirmation call (`POST /api/chat/ecr-patch/apply`) with role & draft-status checks.
- Given answers are generated, when displayed in the UI, then every factual claim cites retrieved sources (`[filename p.X / row Y]`) expandable inline, and missing facts trigger an honest *"not found in uploaded files"* statement.
- Given `APP_ENV=development`, when a chat turn completes, then a best-effort async insert writes `{ created_at, username, question, answer, conversation_id, session_id }` to BigQuery `tarun_chat.messages` matching `infra/backend_app.tf` verbatim; BigQuery errors never drop the chat response.
- Given the Chat Drawer UI, when opened from any of the 3 role dashboards, then it uses the provided CSS classes (`.typing-indicator`, `.ant-drawer-header`, `.markdown-style`, `.custom-tag-style`), folder/part filter chips, mode tabs, starter prompts, and conversation history selector.

## Definition of Done

- [ ] DB: Alembic migration creating `document_chunks` (`embedding VECTOR(768)` + cosine index), `chat_conversations`, and `chat_messages`.
- [ ] BE: `EmbeddingProvider` (Vertex AI 768-dim + local deterministic fallback for `APP_ENV=dev` offline tests), `VectorStoreProvider` (`PgVectorStore` + abstract interface for Vertex AI Vector Search), hybrid retriever, BigQuery `tarun_chat.messages` audit writer, and endpoints `POST /api/chat/messages`, `GET /api/chat/conversations`, `GET /api/chat/conversations/{id}`, `POST /api/chat/ecr-patch/apply`, `POST /api/documents/{id}/reindex`.
- [ ] FE: Persistent `RagChatDrawer` mounted in `BL-001` `AppShell` (accessible to all 3 roles) with `BOM & Docs Q&A` / `ECR Edit Assistant` modes, `.typing-indicator`, citation popovers, ECR diff preview card, and history picker.
- [ ] Tests: Unit tests asserting `output_dimensionality=768` + `RETRIEVAL_DOCUMENT`/`RETRIEVAL_QUERY`, role-filter ACL isolation, ECR patch confirmation guard, BigQuery row schema match, and end-to-end local upload → index → cited chat test.

## Out of Scope

- Full cutover to Vertex AI Vector Search (adapter interface only in POC).
- Multi-agent orchestration (`BL-007`, `BL-008`).

## Open Questions / Assumptions

- Confirm exact Vertex AI embedding model identifier enabled in the GCP project (e.g., `text-embedding-005` or `gemini-embedding-001` supporting 768 dims + task types) via env var `VERTEX_EMBEDDING_MODEL`.

## Additional Notes

- Exposes `RagContextPort.retrieve(query, role, filters)` reused directly by all 5 agents in Wave 4.

## Technical Requirements

**Frontend:** `frontend/src/components/RagChatDrawer.*`, `frontend/src/components/EcrPatchDiffCard.*`, `frontend/src/services/chatApi.*`.

**Backend:** `backend/app/routes/chat.py`, `backend/app/services/embeddings.py`, `backend/app/services/vector_store.py`, `backend/app/services/rag_retriever.py`, `backend/app/services/bigquery_audit.py`, `backend/app/models/{chunk,chat}.py`.

**Database / Infra:** `ford_forge` (`pgvector` `VECTOR(768)`), `infra/backend_app.tf` (`tarun_chat.messages`), `infra/cloud_run.tf` (`RAG_GENERATION_MODEL=gemini-3-flash-preview`, `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

## Isolation Notes

Owns RAG indexing, vector search abstraction, BigQuery chat logging, and the shared Chat Drawer UI. Zero changes required to Wave 1 login/auth logic.
