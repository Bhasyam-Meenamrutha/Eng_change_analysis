# Data Model: BL-004 (`document_chunks`, `chat_conversations`, `chat_messages`)

## 1. `document_chunks`

| Field | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `String(36)` | PK | UUIDv4 |
| `document_id` | `String(36)` | FK → `documents.id`, indexed | Parent active document |
| `chunk_index` | `Integer` | NOT NULL | Sequential slice index within document |
| `content` | `Text` | NOT NULL | Grounded chunk text / formatted BOM row |
| `metadata_json` | `JSON` | NOT NULL | `{ filename, folder_prefix, part_tags, allowed_roles, location_label, part_number? }` |
| `embedding` | `Vector(768)` (PG) / `JSON` (SQLite) | NOT NULL | Always length `768` |
| `token_count` | `Integer` | NOT NULL | Approximate token count |
| `created_at` | `DateTime(tz)` | NOT NULL | UTC |

- On PostgreSQL (`0003_rag_chunks_and_chat`): creates `VECTOR(768)` column + cosine HNSW index `ix_document_chunks_embedding_cosine`.

## 2. `chat_conversations`

| Field | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `conversation_id` | `String(36)` | PK | UUIDv4 |
| `session_id` | `String(64)` | NOT NULL | Session identifier for BigQuery audit correlation |
| `username` | `String(128)` | NOT NULL, indexed | Owner (enforced on read) |
| `role` | `String(32)` | NOT NULL | Owner role at creation |
| `title` | `String(200)` | NOT NULL | Derived from first user message |
| `created_at` | `DateTime(tz)` | NOT NULL | UTC |
| `updated_at` | `DateTime(tz)` | NOT NULL | UTC |

## 3. `chat_messages`

| Field | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `String(36)` | PK | UUIDv4 |
| `conversation_id` | `String(36)` | FK → `chat_conversations.conversation_id`, indexed | |
| `direction` | `String(16)` | NOT NULL | `user` \| `assistant` |
| `mode` | `String(16)` | NOT NULL | `ask` \| `ecr_assist` |
| `content` | `Text` | NOT NULL | Markdown message content |
| `citations_json` | `JSON` | NOT NULL, default `[]` | `[{ document_id, filename, folder_prefix, location_label, excerpt, score }]` |
| `suggested_ecr_patch_json` | `JSON` | NULL | `{ target_document_id?, section, before, after, rationale }` |
| `created_at` | `DateTime(tz)` | NOT NULL | UTC |

## 4. BigQuery Audit Row (`tarun_chat.messages` — `infra/backend_app.tf`)

| Column | Type |
| --- | --- |
| `created_at` | `TIMESTAMP` (ISO-8601 UTC) |
| `username` | `STRING` |
| `question` | `STRING` |
| `answer` | `STRING` |
| `conversation_id` | `STRING` |
| `session_id` | `STRING` |
