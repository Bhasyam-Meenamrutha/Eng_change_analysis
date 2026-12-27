---

description: "Task list for BL-004: Role-Aware RAG Engine & Shared BOM/ECR Chat UI"
---

# Tasks: Role-Aware RAG Engine & Shared BOM/ECR Chat UI (BL-004)

**Input**: Design documents from `/specs/004-rag-bom-ecr-chat/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/openapi.yaml`, `quickstart.md`

**Tests**: Included per Constitution Principle V (`output_dimensionality=768` + `RETRIEVAL_DOCUMENT`/`RETRIEVAL_QUERY` kwargs, role ACL isolation, `ecr_assist` patch `403` guard, BigQuery 6-column schema + fault tolerance, and Chat Drawer UI).

## Phase 1: Setup & Configuration

- [X] T001 [P] Update `backend/requirements.txt` adding `google-genai>=1.0.0,<2.0.0`, `google-cloud-bigquery>=3.25.0,<4.0.0`, and `pgvector>=0.3.5,<1.0.0`
- [X] T002 [P] Update `backend/app/core/config.py` adding `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION` (`global`), `VERTEX_AI_LOCATION` (`global`), `VERTEX_EMBEDDING_MODEL` (`gemini-embedding-001`), `RAG_GENERATION_MODEL` (`gemini-3-flash-preview`), `BIGQUERY_CHAT_TABLE`
- [X] T003 [P] Update `.env.example` documenting `VERTEX_EMBEDDING_MODEL=gemini-embedding-001` and `BIGQUERY_CHAT_TABLE=`

---

## Phase 2: Foundational (Models, Alembic `0003` & Schemas)

- [X] T004 Create `backend/app/models/chunk.py` (`data-model.md` `document_chunks.id`, `document_id`, `chunk_index`, `content`, `metadata_json`, `embedding`, `token_count`, `created_at` — `Vector(768)` on PostgreSQL, `JSON` on SQLite) and `backend/app/models/chat.py` (`chat_conversations.*`, `chat_messages.*`); register in `backend/app/models/__init__.py`
- [X] T005 Create Alembic migration `backend/alembic/versions/0003_rag_chunks_and_chat.py` (`down_revision = "0002_documents_bom_suppliers"`, creates `document_chunks` with `VECTOR(768)` + cosine HNSW index on PostgreSQL, `chat_conversations`, `chat_messages`)
- [X] T006 [P] Create `backend/app/schemas/chat.py` matching `contracts/openapi.yaml` (`ChatMessageRequest`, `ChatMessageResponse`, `Citation`, `EcrPatchSuggestion`, `ApplyEcrPatchRequest`, `ConversationSummary`, `ConversationDetailResponse`, `ReindexResponse`)

---

## Phase 3: User Story 1 - Chunking, 768-Dim Embeddings, Vector Store & Hybrid Retrieval (Priority: P1)

- [X] T007 [US1] Implement `backend/app/services/chunker.py` (section/row-aware chunking with overlap + metadata preserving `filename`, `folder_prefix`, `part_tags`, `allowed_roles`, `location_label`, and `part_number`)
- [X] T008 [US1] Implement `backend/app/services/embeddings.py` (`EmbeddingProvider`, `VertexAIEmbeddingProvider` explicitly passing `output_dimensionality=768` + `task_type="RETRIEVAL_DOCUMENT"` / `"RETRIEVAL_QUERY"` to `google-genai`, and deterministic normalized 768-dim `LocalEmbeddingProvider` for `APP_ENV=dev`)
- [X] T009 [US1] Implement `backend/app/services/vector_store.py` (`VectorStoreProvider` abstract protocol ready for Vertex AI Vector Search, `PgVectorStore` for PostgreSQL `VECTOR(768)`, `LocalJsonVectorStore` exact cosine similarity for SQLite)
- [X] T010 [US1] Implement `backend/app/services/indexing_service.py` (atomic delete-and-replace chunk indexing for documents + BOM/supplier rows; registers `on_document_uploaded` listener from `BL-003`)
- [X] T011 [US1] Implement `backend/app/services/rag_retriever.py` (hybrid semantic + exact part-number/BOM/supplier SQL retrieval enforcing `allowed_roles`, `is_deleted=False`, `ingestion_status="INDEXED"` pre-generation, exposing `RagContextPort.retrieve(query, role, filters)`)
- [X] T012 [P] [US1] Write `backend/tests/test_embeddings_and_indexing.py` asserting exact `output_dimensionality=768` and `RETRIEVAL_DOCUMENT` vs `RETRIEVAL_QUERY` kwargs on mocked Vertex client, deterministic local 768-dim vectors, atomic re-index replacement (zero duplicates), and chunker bounds

---

## Phase 4: User Story 2 & 3 - Chat Generator, BigQuery Audit & Chat API (Priority: P1)

- [X] T013 [US2] [US3] Implement `backend/app/services/chat_generator.py` (`VertexGeminiGenerator` using `gemini-3-flash-preview` with strict citation + honest "not found" system prompt and structured `ecr_assist` patch output; `LocalGroundedGenerator` for offline `APP_ENV=dev` with real chunk citations + Before/After diff generation)
- [X] T014 [P] [US2] Implement `backend/app/services/bigquery_audit.py` (best-effort async/safe writer matching `infra/backend_app.tf` `tarun_chat.messages` exact 6 columns: `created_at`, `username`, `question`, `answer`, `conversation_id`, `session_id`; no-op in `APP_ENV=dev`; failures logged without dropping chat response)
- [X] T015 [US2] [US3] Implement `backend/app/routes/chat.py` (`POST /api/chat/messages`, `GET /api/chat/conversations`, `GET /api/chat/conversations/{id}`, `POST /api/chat/ecr-patch/apply` restricted to `design_engineer`, `POST /api/documents/{id}/reindex`), enforcing auth (`401`), `Origin` CSRF (`403`), owner-only history (`403`/`404`), and empty-message validation (`422`)
- [X] T016 [US1] [US2] Wire `embedding_provider`, `vector_store`, `rag_retriever` (`RagContextPort`), `chat_generator`, `bigquery_audit`, `on_document_uploaded` indexing hook, and `chat.router` in `backend/app/main.py` (including auto-indexing seeded docs in `APP_ENV=dev`)
- [X] T017 [P] [US2] [US3] Write `backend/tests/test_rag_chat_and_audit.py` covering BOM/supplier Q&A citations, out-of-scope "not found" disclaimer, strict role-ACL isolation (restricted doc never leaks), owner-only history `403`, `ecr_assist` diff creation without mutation, `403` patch apply for Roles 2 & 3, `design_engineer` patch apply creating `v2` & re-indexing, BigQuery 6-column schema + simulated outage resilience

---

## Phase 5: User Story 4 - Shared Persistent Chat Drawer UI (Priority: P2)

- [X] T018 [P] [US4] Create `frontend/src/services/chatApi.js` (`sendChatMessage`, `listConversations`, `getConversation`, `applyEcrPatch`, `reindexDocument`)
- [X] T019 [P] [US4] Create `frontend/src/components/EcrPatchDiffCard.jsx` (inline Before vs After diff, Copy Suggestion, and **Apply to Draft ECR** button enabled only for `design_engineer`)
- [X] T020 [US4] Create `frontend/src/components/RagChatDrawer.jsx` (mode tabs `BOM & Docs Q&A` / `ECR Edit Assistant`, folder & 6-part filter chips, starter prompts, `.typing-indicator`, `.markdown-style`, clickable expandable citation pills, conversation history selector, and `EcrPatchDiffCard`)
- [X] T021 [US4] Update `frontend/src/components/ChatAssistantSlot.jsx` to mount the live `RagChatDrawer` across all 3 role dashboards
- [X] T022 [P] [US4] Write `frontend/tests/RagChatDrawer.test.jsx` covering mode toggle, typing indicator, citation expansion, and `design_engineer` vs `engineering_manager` diff-card button gating

---

## Phase 6: Verification & Polish

- [X] T023 Update `backend/tests/test_db_migration.py` to assert single Alembic head is `0003_rag_chunks_and_chat` (keeping `CREATE EXTENSION IF NOT EXISTS vector`, `CREATE TABLE documents`, and adding `CREATE TABLE document_chunks` check in offline SQL)
- [X] T024 Install new backend deps via `uv`, run `pytest backend/tests -v`, `npm test`, `npm run build`, and mark all 24 tasks `[X]` in `tasks.md`
