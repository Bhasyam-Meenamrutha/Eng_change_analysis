# Research & Architecture Decisions: BL-007

## 1. Google ADK + Vertex AI Integration Pattern

- **Decision**: Implement `ChangeRequestAgent` and `CadBomAgent` behind a small `ModelRunner` protocol inside `backend/app/agents/`. In `APP_ENV=development`, use Google ADK (`LlmAgent` + `InMemoryRunner`) configured with `GOOGLE_GENAI_USE_VERTEXAI=TRUE`, `VERTEX_AI_MODEL` (`gemini-3-flash-preview`), `GOOGLE_CLOUD_PROJECT`, and `VERTEX_AI_LOCATION=global` (lazy import so unit tests and offline dev runs require no GCP credentials). In `APP_ENV=dev`, use deterministic local structured-output runners that parse the real ECR text, BOM rows, supplier context, and live `CadService` outputs.
- **Rationale**: Matches `infra/cloud_run.tf` environment variables verbatim, avoids breaking `APP_ENV=dev` offline development or CI unit tests, and guarantees every output passes the exact same Pydantic v2 validator and orchestrator persistence path.
- **Schema Retry Strategy**: Wrap LLM invocation in a bounded retry loop (default `max_retries=2`). On `ValidationError` or JSON parse error, append the concise validation error feedback to the retry prompt. If retries are exhausted, record a `FAILED` `agent_runs` row with the error message and restore the ECR status from `ROLE1_RUNNING` back to its prior editable status (`DRAFT` or `RETURNED_TO_DESIGN_ENGINEER`).

## 2. Verbatim Numeric CAD Fidelity

- **Decision**: The `CadBomAgent` NEVER asks the LLM to compute or rewrite `clash_volume_mm3`, `min_distance_mm`, `required_clearance_mm`, `analysis_id`, or `fix_suggestions`. Instead, Python pulls them directly from `CadService.run_analysis(...)`, injects them directly into `CadBomOutput.cad_metrics`, and only uses the LLM/narrative builder for qualitative engineering explanation grounded in those numbers.
- **Rationale**: Enforces Constitution Principle IV (Deterministic Accuracy & Anti-Hallucination) by construction rather than relying solely on prompt instructions.

## 3. Shared 12-State Workflow Machine for BL-007 / BL-008 / BL-009

- **Decision**: Define all 12 workflow states and the full allowed transition matrix in `backend/app/services/workflow_service.py` now, even though BL-007 exposes Role 1 endpoints only.
- **Rationale**: Prevents schema churn or breaking state-machine migrations when BL-008 (Role 2) and BL-009 (Role 3) extend the same `ecr_records`, `agent_runs`, and `workflow_transitions` tables.

## 4. Revision Immutability & RAG Chat Patch Compatibility

- **Decision**: Store revision history snapshots as an append-only JSON list on `ecr_records.revision_history_json`, while each uploaded revised file creates a brand new immutable `documents` row (`version` incremented, new `storage_uri` in `ecr/`). Updating `POST /api/chat/ecr-patch/apply` with optional `ecr_id` keeps full backward compatibility with Wave 2 callers while cleanly attaching confirmed patches as a new immutable revision on editable ECR records.

## 5. HITL Automated Fix Decisions

- **Decision**: `POST /api/ecrs/{id}/fix-decisions` accepts `{ analysis_id, suggestion_id, decision: ACCEPT|MODIFY|REJECT, modified_parameters?, comment? }`.
  - `ACCEPT`: validates and re-runs `CadService.apply_fix(...)` to confirm OCCT geometry, stores the new `analysis_id` + decision record, and creates a concise revision note on the ECR (never silently overwriting `description` or prior document bytes).
  - `MODIFY`: validates numeric bounds against the part's parametric spec before calling `CadService.run_analysis(...)` with the user-modified parameters.
  - `REJECT`: records the rejection and rationale without modifying geometry or parameters.
