# Phase 0 Research & Decisions: BL-004

## 1. Vertex AI 768-Dim Embeddings & Explicit Task Types (`BL-006` requirement)
- **Decision**: Use `google-genai` SDK (`genai.Client(vertexai=True, project=..., location=...)`) calling `client.models.embed_content(model=VERTEX_EMBEDDING_MODEL, contents=..., config=EmbedContentConfig(task_type=..., output_dimensionality=768))` where:
  - Indexing uses `task_type="RETRIEVAL_DOCUMENT"`
  - Querying uses `task_type="RETRIEVAL_QUERY"`
  - Default `VERTEX_EMBEDDING_MODEL="gemini-embedding-001"` (overridable via env var).
- **Rationale**: Directly fulfills `infra/README.md` (`BL-006`) and Constitution stack rule. Lazy import guarantees zero GCP dependency during local `APP_ENV=dev` runs.

## 2. Portable `VectorStoreProvider` (`pgvector` POC + SQLite dev + Future Vector Search)
- **Decision**: Define `VectorStoreProvider` protocol (`upsert_chunks`, `similarity_search`, `delete_by_document`).
  - `PgVectorStore`: uses `pgvector` `VECTOR(768)` column + cosine distance operator `<=>` and HNSW index on Cloud SQL PostgreSQL 16 (`ford_forge`).
  - `LocalJsonVectorStore`: stores 768-float list inside SQLAlchemy `JSON` column in `APP_ENV=dev` SQLite and computes exact cosine similarity in Python.
  - Future **Vertex AI Vector Search** scale-out simply implements `VectorStoreProvider` with zero retriever/chat changes.

## 3. Dual Answer Generator (`APP_ENV` Single Switch)
- **Decision**:
  - `APP_ENV=development`: Calls `google-genai` `models.generate_content(model=RAG_GENERATION_MODEL, ...)` (`gemini-3-flash-preview`) with strict grounding system prompt requiring citations (`[filename ...]`), honest *"not found"* responses, and structured JSON patch output in `ecr_assist` mode.
  - `APP_ENV=dev`: Uses `LocalGroundedGenerator` — formats crisp Markdown summaries directly from retrieved BOM/supplier/ECR chunks with exact citations and generates deterministic Before/After `suggested_ecr_patch` diffs from user edit intent (e.g., numeric/dimension deltas). Zero external keys needed locally!

## 4. BigQuery Audit Schema (`infra/backend_app.tf`)
- **Decision**: Match `tarun_chat.messages` **verbatim**:
  `{ created_at, username, question, answer, conversation_id, session_id }`.
- Derive dataset/table from `BIGQUERY_CHAT_TABLE` (default `<project>.tarun_chat.messages` when `GOOGLE_CLOUD_PROJECT` is set). Run insert inside `try/except` with warning log so BigQuery failures never drop the user's chat reply.

## 5. `ecr_assist` Patch Confirmation Flow
- **Decision**: `POST /api/chat/ecr-patch/apply` is restricted strictly to `design_engineer` (`403` for Roles 2 & 3). Applies confirmed patch onto target `ecr/` document (or creates a new versioned Markdown file inside `ecr/` via `BL-003` storage/DB), increments `version`, and immediately re-indexes chunks via `indexing_service`.
