# Feature Specification: Role 1 Pipeline — Change Request & CAD/BOM Agents

**Feature Branch**: `007-role1-change-request-cad-bom-agents`

**Created**: 2026-12-27

**Status**: Draft

**Input**: User description: "BL-007: Role 1 Pipeline — Change Request & CAD/BOM Agents. Implements the shared ECR workflow lifecycle, Change Request Agent (explaining what the Design Engineer needs to do and recommended ECR updates), CAD/BOM Agent (affected BOM/variants, exact clash/clearance metrics, HITL fix suggestions, and deterministic preliminary technical risk score), revision re-upload loop, and dedicated Role 1 status dashboard + click-to-detail view with embedded car 3D model and submit-to-manager gate."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Create ECR and Run Role 1 Analysis Pipeline (Priority: P1)

A Design Engineer uploads or selects an ECR record in draft or returned state and triggers Role 1 analysis. The system sequentially evaluates the change request (classifying the target part, change type, parameter deltas, vehicle variants, missing specification flags, compliance triggers, and concrete recommended ECR updates) and then evaluates CAD/BOM impact (identifying affected BOM assemblies/variants from indexed engineering documents, pulling exact deterministic clash/minimum-distance metrics and automated fix suggestions from the 3D CAD engine, and computing a deterministic preliminary technical risk score with a `REVISE` or `READY_TO_SUBMIT` indicator).

**Why this priority**: This is the core value of BL-007: turning raw ECR documents into structured, accurate, actionable Role 1 engineering assessments so the Design Engineer understands what to adjust before escalating to the Engineering Manager.

**Independent Test**: Can be fully tested by creating a draft ECR for one of the 6 in-scope parts (e.g., Front Splitter `+15mm` leading-edge extension), running Role 1 analysis, and verifying that both agent outputs are stored immutably with valid structure, exact CAD metrics match the CAD engine verbatim, and a deterministic preliminary risk score and guidance list are produced.

**Acceptance Scenarios**:

1. **Given** an uploaded ECR record in `DRAFT` or `RETURNED_TO_DESIGN_ENGINEER` state, **When** a Design Engineer runs Role 1 analysis, **Then** the Change Request analysis executes before the CAD/BOM analysis, both immutable input snapshots and validated structured outputs (including `recommended_ecr_updates`, `affected_parts`, `preliminary_risk_score`, `risk_level`, and `readiness_indicator`) are recorded along with latency and token usage, and the ECR moves to `ROLE1_READY`.
2. **Given** an ECR requesting a change to a part outside the 6 in-scope parts (Air Intake Duct, Rear Spoiler, Front Splitter, Splash Shield, Front Grille, Side Skirt), **When** analyzed by the Change Request Agent, **Then** it explicitly classifies the ECR as `OUT_OF_SCOPE` instead of inventing part data or BOM relationships.
3. **Given** an ECR missing critical dimensions, target clearances, or variant specifications, **When** analyzed, **Then** `missing_information_flags` clearly list every gap and `recommended_ecr_updates` provide concrete instructions explaining what the Design Engineer should add.
4. **Given** the CAD engine reports clash volume, minimum distance, analysis identifier, and candidate fix suggestions, **When** the CAD/BOM Agent synthesizes its report, **Then** every numeric CAD metric matches the CAD engine output verbatim without rounding/fabrication, and the deterministic preliminary risk score incorporates clash severity, affected part count, and missing specification count.

---

### User Story 2 - Revise & Re-upload ECR, Apply HITL Fix Suggestions, and Re-run Analysis (Priority: P2)

After reviewing the Role 1 report, recommended ECR updates, and 3D CAD clash/clearance evidence, the Design Engineer can revise the ECR—either by uploading a new revised ECR file, applying a confirmed patch from the RAG Chat assistant, or accepting/modifying/rejecting an automated fix suggestion from the 3D CAD analysis. Each revision increments the revision counter while keeping prior revisions immutable for audit, and re-running Role 1 recalculates affected parts and the preliminary risk score cleanly.

**Why this priority**: Real engineering change review is iterative; Design Engineers need a closed revise-and-recheck loop before submitting to management.

**Independent Test**: Can be tested by taking a `ROLE1_READY` ECR with a clash, recording a HITL fix decision (Accept / Modify / Reject), uploading a revised ECR document (`v1 -> v2`), verifying `v1` remains accessible and unchanged, and re-running Role 1 to confirm recalculated risk and clash metrics.

**Acceptance Scenarios**:

1. **Given** an ECR at revision `v1` with a Role 1 report and fix suggestions, **When** the Design Engineer accepts, modifies, or rejects a fix suggestion, **Then** the decision, actor, timestamp, and any modified parameter values are recorded (HITL-only; no silent auto-application).
2. **Given** a Design Engineer accepts a fix suggestion or uploads a revised ECR document (`v2`), **When** the revision is saved, **Then** the revision increments (`v1 -> v2`), prior revision snapshots remain immutable for audit, and the ECR is ready for Role 1 re-analysis.
3. **Given** a Design Engineer uses the shared RAG Chat assistant (`ecr_assist` mode) to draft a change card on a draft or returned ECR, **When** they explicitly confirm applying the patch, **Then** the patch creates a new immutable ECR revision cleanly without overwriting the prior revision.
4. **Given** a revised ECR (`v2`) resolving a previously detected clash, **When** Role 1 analysis is re-run, **Then** the preliminary risk score and `readiness_indicator` reflect the updated CAD metrics cleanly and prior `v1` analysis runs remain preserved.

---

### User Story 3 - Enforce Workflow State Machine and Submit to Engineering Manager (Priority: P1)

The platform governs every ECR through a strict lifecycle state machine shared across Roles 1, 2, and 3. A Design Engineer may submit an ECR to the Engineering Manager only when Role 1 analysis has succeeded (`ROLE1_READY`). Illegal transitions (such as Role 1 approving an ECR or skipping directly to CCB) or unauthorized role actions are blocked with explicit errors, and every valid transition records the actor, timestamp, from/to state, and comment.

**Why this priority**: Guarantees governance integrity, auditability, and clean handoff into Role 2 (BL-008) and Role 3 (BL-009).

**Independent Test**: Can be tested by running a transition-matrix test across all valid and invalid state jumps and verifying role enforcement and transition audit entries.

**Acceptance Scenarios**:

1. **Given** an ECR in `ROLE1_READY`, **When** a Design Engineer submits it to the Engineering Manager with an optional comment, **Then** status transitions to `SUBMITTED_TO_MANAGER` and an immutable transition audit entry records actor, timestamp, from/to status, and comment.
2. **Given** an ECR in `DRAFT` or `ROLE1_RUNNING`, **When** a Design Engineer attempts to submit to the Engineering Manager, **Then** the system rejects the action with a conflict error.
3. **Given** a Design Engineer attempts an illegal jump (e.g., `APPROVED`, `SUBMITTED_TO_CCB`, or `ROLE2_READY`), **When** submitted, **Then** the system rejects it with a forbidden/conflict error.
4. **Given** an Engineering Manager or Chief Engineer attempts to trigger Role 1 analysis, upload a Role 1 revision, record a HITL fix decision, or submit on behalf of Role 1, **When** requested, **Then** the system rejects the request as unauthorized.

---

### User Story 4 - Dedicated Role 1 Dashboard and Click-to-Detail Experience (Priority: P2)

The Design Engineer lands on a live ECR status dashboard listing all ECR records with status badge, part tag, revision, preliminary risk score, readiness indicator, and last updated timestamp, plus a control to create a new ECR. Clicking any ECR row opens its full Role 1 detail view containing status and return-comment banner (if returned by Manager or CCB), revision history, embedded interactive car design 3D model, tabbed Change Request and CAD/BOM reports, recommended ECR updates, preliminary risk score badge, re-upload revised ECR control, HITL fix approval buttons, and the Submit to Engineering Manager button (disabled until Role 1 analysis succeeds).

**Why this priority**: Provides the complete interactive user workflow required by Design Engineers for daily ECR management.

**Independent Test**: Can be tested by opening the Design Engineer dashboard, creating a new ECR, clicking the row to open its detail view, running Role 1 analysis, inspecting both report tabs and the 3D model, recording a fix decision, uploading a revision, and submitting to the Engineering Manager.

**Acceptance Scenarios**:

1. **Given** an authenticated Design Engineer views the dashboard, **When** rendered, **Then** live ECR records from the database appear (replacing static preview rows) with status, part, revision, preliminary risk score, and readiness columns, and clicking any row opens `/design-engineer/ecrs/:id`.
2. **Given** an ECR was returned by the Manager or CCB (`RETURNED_TO_DESIGN_ENGINEER`), **When** the Design Engineer opens its detail view, **Then** a prominent return-comment banner displays who returned it, when, and the mandatory return reason, and the engineer can revise and re-run Role 1.
3. **Given** an ECR has not yet completed Role 1 analysis (`DRAFT`), **When** viewed on the detail page, **Then** the Submit to Engineering Manager button is disabled with clear guidance to run Role 1 analysis first.
4. **Given** an ECR has completed Role 1 analysis with `ROLE1_READY`, **When** viewed on the detail page, **Then** tabbed Change Request and CAD/BOM reports, recommended ECR updates, risk score breakdown, interactive 3D car model, HITL fix controls, and an enabled Submit to Engineering Manager button are visible.

---

### Edge Cases

- What happens when an ECR references a part outside the 6 in-scope automotive parts? The Change Request Agent flags `OUT_OF_SCOPE`, skips fabricated CAD clashes, records an informational CAD/BOM gap notice, and recommends verifying scope or updating the ECR to target one of the 6 supported parts.
- What happens when an ECR has no uploaded document or empty extracted text? Creation/analysis gracefully validates input and populates `missing_information_flags` without crashing.
- What happens when the AI model returns malformed structured output? The orchestrator automatically retries validation up to a bounded retry count and, if still invalid, transitions the ECR back to its prior editable state (`DRAFT` or `RETURNED_TO_DESIGN_ENGINEER`) with an error log in the failed agent run record rather than getting stuck in `ROLE1_RUNNING`.
- What happens when a user submits a modified parameter value in a HITL fix decision that exceeds safe numeric bounds? The system rejects invalid parameter input with a clear validation error without altering the ECR or revision history.
- What happens when an ECR is already `SUBMITTED_TO_MANAGER` or beyond? Role 1 cannot overwrite it, upload a revision, or re-run Role 1 until it is explicitly returned to `RETURNED_TO_DESIGN_ENGINEER`.
- What happens when multiple users or repeated clicks trigger Role 1 concurrently? The workflow state machine rejects a duplicate start when already `ROLE1_RUNNING` with a conflict response.
- What happens when a mutating request lacks a valid allowed `Origin` header? It is rejected as forbidden before modifying any state.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST persist ECR records with unique identifiers, human-readable ECR numbers, title, description, optional target part ID (constrained to the 6 in-scope parts when in scope), out-of-scope flag, linked source document reference, immutable revision counter (`v1`, `v2`, ...), full revision history metadata, workflow status, active CAD analysis identifier, preliminary risk score (`0–100`), risk level (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`), readiness indicator (`REVISE` or `READY_TO_SUBMIT`), latest return comment metadata, creator identity, and timestamps.
- **FR-002**: System MUST persist immutable agent execution runs capturing ECR ID, revision number, agent name, pipeline stage, immutable input snapshot, validated structured output, run status (`SUCCEEDED` or `FAILED`), error details if failed, model name, execution latency in milliseconds, token usage metadata, actor, and timestamp.
- **FR-003**: System MUST persist immutable workflow transition audit entries capturing ECR ID, revision number, source state, destination state, actor username, actor role, optional/mandatory comment, and timestamp.
- **FR-004**: System MUST enforce the complete shared ECR workflow state machine covering `DRAFT`, `ROLE1_RUNNING`, `ROLE1_READY`, `SUBMITTED_TO_MANAGER`, `ROLE2_RUNNING`, `ROLE2_READY`, `SUBMITTED_TO_CCB`, `RETURNED_TO_DESIGN_ENGINEER`, `RETURNED_TO_MANAGER`, `APPROVED`, `ON_HOLD`, and `REJECTED`, rejecting any illegal state jump or unauthorized role action.
- **FR-005**: System MUST support creating a new ECR linked to an uploaded or newly provided document, listing ECRs visible to the authenticated user's role, and retrieving full ECR detail including revision history, latest Role 1 agent runs, HITL fix decisions, and transition history.
- **FR-006**: System MUST allow only the Design Engineer to trigger sequential Role 1 execution (Change Request Agent followed by CAD/BOM Agent) on `DRAFT`, `ROLE1_READY`, or `RETURNED_TO_DESIGN_ENGINEER` records.
- **FR-007**: The Change Request Agent MUST produce a validated structured report containing: scope classification (`IN_SCOPE` or `OUT_OF_SCOPE`), target part ID/name, change type, proposed parameter deltas, affected vehicle variants, missing information flags, compliance/validation triggers, detailed Design Engineer action summary explaining what the engineer needs to do, and `recommended_ecr_updates` listing concrete editable updates with rationale and priority.
- **FR-008**: The CAD/BOM Agent MUST consume the Change Request output, query authorized BOM/supplier/ECR context via the existing RAG retrieval port, query exact geometry clash/minimum-distance metrics and automated fix suggestions via the existing CAD analysis port, copy all numeric CAD metrics verbatim without modification, list affected BOM items/variants and data gaps with source citations, and compute a deterministic `preliminary_risk_score` (`0–100`), `risk_level` (`LOW`/`MEDIUM`/`HIGH`/`CRITICAL`), and `readiness_indicator` (`REVISE`/`READY_TO_SUBMIT`).
- **FR-009**: The deterministic `preliminary_risk_score` formula MUST combine clash/clearance severity, affected BOM part/variant count, and missing specification count transparently with a breakdown dictionary so engineers can inspect how the score was derived.
- **FR-010**: System MUST validate all agent outputs against strict schemas, automatically retry on validation failure up to a bounded limit, and recover cleanly out of `ROLE1_RUNNING` if execution fails.
- **FR-011**: System MUST allow only the Design Engineer to record HITL fix decisions (`ACCEPT`, `MODIFY`, `REJECT`) with optional modified parameter values and rationale comment on an ECR's CAD fix suggestions; accepting or modifying a fix re-validates geometry through the CAD engine and records the decision audit entry without silently modifying the ECR outside the engineer's control.
- **FR-012**: System MUST allow only the Design Engineer to upload a revised ECR document (`v1 -> v2 -> ...`) on `DRAFT`, `ROLE1_READY`, or `RETURNED_TO_DESIGN_ENGINEER` records while preserving all previous revisions immutably in storage and revision history, resetting readiness appropriately so re-running Role 1 evaluates the new revision.
- **FR-013**: System MUST enable confirmed RAG Chat (`ecr_assist`) patch applications to attach cleanly as a new revision when linked to a `DRAFT`, `ROLE1_READY`, or `RETURNED_TO_DESIGN_ENGINEER` ECR record while preserving immutable prior revisions.
- **FR-014**: System MUST allow only the Design Engineer to submit a `ROLE1_READY` ECR to the Engineering Manager (`SUBMITTED_TO_MANAGER`), logging actor, timestamp, and comment in the transition audit table.
- **FR-015**: System MUST strictly exclude the phrase `"Coordinate with relevant department owners."` from all prompts, schemas, outputs, fixtures, and UI copy across the codebase.
- **FR-016**: System MUST enforce authentication on all endpoints, Origin validation on all mutating endpoints, and strict role-based authorization (Role 1 write actions restricted solely to `design_engineer`).
- **FR-017**: The Design Engineer dashboard MUST display the live ECR status queue backed by real persisted records, provide a Create ECR flow, and navigate on row click to `/design-engineer/ecrs/:id`.
- **FR-018**: The Role 1 ECR detail view MUST render: status badge, revision selector/history, return-comment banner when returned, embedded interactive car design 3D model, tabbed Change Request and CAD/BOM reports, `recommended_ecr_updates` checklist/cards, deterministic `preliminary_risk_score` badge with breakdown, Re-upload Revised ECR action, HITL fix Accept/Modify/Reject controls, and Submit to Engineering Manager button (disabled until Role 1 succeeds).
- **FR-019**: Seeded sample data in local development mode MUST include at least one cohesive draft/ready ECR record linked to the seeded Front Splitter ECR document so the live Role 1 dashboard is immediately demonstrable.

### Key Entities *(include if feature involves data)*

- **ECR Record (`ecr_records`)**: Core tracked engineering change request containing identifier, title, description, scope classification, target part reference, linked active document, revision number, immutable revision history list, workflow status, latest CAD analysis ID, preliminary risk score/level/readiness, latest risk breakdown, HITL fix decisions list, return comment banner payload, creator, and timestamps.
- **Agent Run (`agent_runs`)**: Immutable execution log for each AI agent invocation tied to an ECR record and revision number, capturing agent identifier, pipeline stage, immutable input snapshot, validated structured output, status, error message, model identifier, latency, token counts, actor, and timestamp.
- **Workflow Transition (`workflow_transitions`)**: Immutable audit log of every state change on an ECR record, recording from-status, to-status, revision number, actor username, actor role, comment, and timestamp.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of in-scope Role 1 runs execute Change Request Agent followed by CAD/BOM Agent sequentially and persist immutable input snapshots, validated structured outputs, latency, and token usage.
- **SC-002**: 100% of numeric CAD metrics (`clash_volume_mm3`, `min_distance_mm`, `analysis_id`) appearing in CAD/BOM Agent reports match the CAD engine's computed outputs with zero drift (`0.0` difference).
- **SC-003**: 100% of out-of-scope ECR evaluation cases are explicitly flagged `OUT_OF_SCOPE` with zero fabricated part IDs or supplier claims.
- **SC-004**: 100% of illegal state-machine jumps and unauthorized cross-role mutations are rejected with explicit error responses (`403`/`409`).
- **SC-005**: Design Engineers can complete the full loop—create ECR, run Role 1 analysis, inspect 3D clash and recommended updates, record a HITL fix decision or upload revision `v2`, re-run Role 1, and submit to the Engineering Manager—end-to-end from the Role 1 dashboard and detail view.
- **SC-006**: Deterministic `preliminary_risk_score` recalculations produce identical scores for identical inputs across repeated runs.
- **SC-007**: Zero occurrences of the prohibited phrase `"Coordinate with relevant department owners."` exist in any prompt, schema, output, seed, or UI file added or updated by this feature.

## Assumptions

- Local development mode (`APP_ENV=dev`) runs offline without requiring live Vertex AI credentials by providing deterministic local Role 1 agent adapters conforming to the exact same Pydantic schemas and orchestrator pipeline used by Google ADK + Vertex AI in `APP_ENV=development`.
- Existing Wave 1–3 components—authentication & Origin CSRF middleware, `StorageProvider`, `RagContextPort` (`HybridRagRetriever`), `CadService` (`CadAnalysisPort`), `BabylonCadViewer` (`CarModelSlot`), and `Document` uploads—are reused directly without duplicating their storage or geometry logic.
- Role 2 agents (`Supplier`, `Manufacturing`, `Cost & Risk`) and Role 3 CCB decision/comment-editing/export workflows are out of scope for BL-007 (`BL-008`, `BL-009`, `BL-010`), though the shared state machine and database tables support them without breaking migrations.
- Database migrations run cleanly on both PostgreSQL (production/Cloud SQL) and SQLite (local `APP_ENV=dev` and fast unit tests).
