# Implementation Plan: Role-Aware RAG Engine & Shared BOM/ECR Chat UI (BL-004)

**Branch**: `004-rag-bom-ecr-chat` | **Date**: 2026-12-27 | **Spec**: [spec.md](./spec.md)

## Summary

Deliver the centralized, role-aware RAG indexing/retrieval engine, BigQuery chat audit logger (`tarun_chat.messages`), and persistent shared **BOM & ECR Chat Drawer** across all 3 role dashboards. Controlled solely by `APP_ENV`:
- `APP_ENV=dev` → **100% local offline**: deterministic 768-dim `LocalEmbeddingProvider`, portable SQLite JSON vector store with exact cosine similarity, grounded local answer & `ecr_assist` diff synthesizer, and no-op audit logger.
- `APP_ENV=development` → **100% GCP / Terraform**: `VertexAIEmbeddingProvider` (`gemini-embedding-001`, explicit `output_dimensionality=768`, `RETRIEVAL_DOCUMENT` / `RETRIEVAL_QUERY`), `PgVectorStore` (`VECTOR(768)` on Cloud SQL PostgreSQL 16 `ford_forge`), Gemini `gemini-3-flash-preview` generation (`google-genai`), and best-effort BigQuery inserts into `tarun_chat.messages`.

Exposes `RagContextPort.retrieve(query, role, filters)` cleanly for Wave 4 agents (`BL-007`, `BL-008`) and a pluggable `VectorStoreProvider` interface for future Vertex AI Vector Search scale-out.

## Technical Context

**Language/Version**: Python 3.12 (`backend/.venv` via `uv`), React 18 + Vite + Ant Design v5 + Tailwind v3 (`frontend/`).

**Primary Dependencies** (additions to `backend/requirements.txt`):
- `google-genai>=1.0.0,<2.0.0` (Vertex AI Gemini generation + `gemini-embedding-001` 768-dim embeddings with explicit task types; lazy import only in `APP_ENV=development`)
- `google-cloud-bigquery>=3.25.0,<4.0.0` (lazy import only in `APP_ENV=development`)
- `pgvector>=0.3.5,<1.0.0` (SQLAlchemy `Vector(768)` on PostgreSQL; portable `JSON` column in SQLite/dev)

**Storage**:
- Alembic revision `0003_rag_chunks_and_chat` (on top of `0002_documents_bom_suppliers`): creates `document_chunks`, `chat_conversations`, `chat_messages`.
  - On PostgreSQL (`ford_forge`), `document_chunks.embedding` uses `VECTOR(768)` with cosine similarity (`<=>`) and HNSW index (`vector_cosine_ops`); on SQLite (`APP_ENV=dev`), stores 768-float JSON array and computes exact cosine similarity in Python.

**Testing**: `pytest` + `httpx` verifying exact `output_dimensionality=768` + `RETRIEVAL_DOCUMENT`/`RETRIEVAL_QUERY` kwargs, atomic re-index chunk replacement, role-filter ACL isolation, `ask` & `ecr_assist` modes, `403` patch-apply guard for non-`design_engineer`, BigQuery 6-column schema + fault tolerance, and owner-only conversation history; `vitest` tests for `RagChatDrawer` & `EcrPatchDiffCard`.

**Target Platform**: Local `APP_ENV=dev` (zero GCP required) and GCP Cloud Run (`APP_ENV=development`, unchanged `infra/` and `.gitlab-ci.yml`).

**Constraints**:
- Zero changes to `infra/` or `.gitlab-ci.yml` required.
- Always filter by `allowed_roles`, `is_deleted=False`, and `ingestion_status="INDEXED"` **before** generation.
- Never silently mutate ECR documents — `ecr_assist` returns reviewable Before/After diffs only; only `design_engineer` can apply via `POST /api/chat/ecr-patch/apply`.

## Constitution Check

| Principle / Rule | Status | How This Plan Complies |
| --- | --- | --- |
| I. Product Scope (6 parts) | PASS | Out-of-scope queries explicitly disclaim missing data and list the 6 parts. |
| II. Auth, `APP_ENV` & Security | PASS | Single `APP_ENV` switch; all chat/reindex endpoints require auth (`401`), `Origin` CSRF (`403`), owner-only history (`403`/`404`), and `design_engineer`-only patch apply (`403`). |
| III. Shared Chat for All 3 Roles | PASS | Replaces `ChatAssistantSlot` in `AppShell` with live `RagChatDrawer` across all 3 role dashboards. |
| IV. Deterministic Accuracy & Citations | PASS | Exact part-number/BOM/supplier SQL hybrid search, mandatory `[filename ...]` citations, honest *"not found"* responses, `data_gaps` transparency. |
| V. Adapter Ports & Testing | PASS | `EmbeddingProvider`, `VectorStoreProvider`, `RagContextPort` cleanly defined; comprehensive pytest + Vitest coverage. |
| Tech Stack & Infra | PASS | `gemini-embedding-001` (768-dim, `RETRIEVAL_DOCUMENT`/`RETRIEVAL_QUERY`), `pgvector` `VECTOR(768)`, `gemini-3-flash-preview`, BigQuery `tarun_chat.messages` 6-column schema matching `infra/backend_app.tf`. |

## Project Structure

### Documentation (this feature)

```text
specs/004-rag-bom-ecr-chat/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── openapi.yaml
├── checklists/
│   └── requirements.md
└── tasks.md
```

### Source Code

```text
backend/
├── requirements.txt                         # + google-genai, google-cloud-bigquery, pgvector
├── alembic/versions/
│   └── 0003_rag_chunks_and_chat.py          # Creates document_chunks, chat_conversations, chat_messages
├── app/
│   ├── core/config.py                       # + VERTEX_EMBEDDING_MODEL, RAG_GENERATION_MODEL, BIGQUERY_CHAT_TABLE, GOOGLE_CLOUD_*
│   ├── models/
│   │   ├── chunk.py                         # DocumentChunk (Vector(768) on PG, JSON on SQLite)
│   │   ├── chat.py                          # ChatConversation, ChatMessage
│   │   └── __init__.py
│   ├── schemas/chat.py                      # ChatMessageRequest/Response, Citation, EcrPatch, Conversation*
│   ├── services/
│   │   ├── chunker.py                       # Section/row-aware chunking with overlap + metadata
│   │   ├── embeddings.py                    # EmbeddingProvider, VertexAIEmbeddingProvider (768 + task_type), LocalEmbeddingProvider
│   │   ├── vector_store.py                  # VectorStoreProvider, PgVectorStore, LocalJsonVectorStore
│   │   ├── rag_retriever.py                 # Hybrid retriever + RagContextPort.retrieve(query, role, filters)
│   │   ├── chat_generator.py                # VertexGeminiGenerator (gemini-3-flash-preview) & LocalGroundedGenerator
│   │   ├── bigquery_audit.py                # Best-effort writer for tarun_chat.messages (6 columns)
│   │   └── indexing_service.py              # Re-index + BL-003 on_document_uploaded listener
│   ├── routes/chat.py                       # /api/chat/* + /api/documents/{id}/reindex
│   └── main.py                              # Register listener, wire RAG providers, mount chat router
└── tests/
    ├── test_embeddings_and_indexing.py      # 768-dim + task_type kwargs, atomic re-index, chunker
    └── test_rag_chat_and_audit.py           # Hybrid ACL isolation, ask/ecr_assist, 403 patch apply, BigQuery schema & fault tolerance

frontend/src/
├── services/chatApi.js                      # sendMessage, listConversations, getConversation, applyEcrPatch, reindexDocument
├── components/
│   ├── EcrPatchDiffCard.jsx                 # Before/After diff card, Copy + design_engineer-only Apply to Draft ECR
│   ├── RagChatDrawer.jsx                    # Mode tabs, folder/6-part chips, .typing-indicator, citation popovers, history
│   └── ChatAssistantSlot.jsx                # Mounts live RagChatDrawer across all 3 roles
└── tests/
    └── RagChatDrawer.test.jsx               # Modes, typing indicator, citations, diff card role gating
```

## Complexity Tracking

No constitution violations — section intentionally empty.
