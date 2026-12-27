# Feature Specification: Role 3 CCB Full-Document Review, Comments & Routing

**Feature Branch**: `009-role3-ccb-review-routing`

**Created**: 2026-12-28

**Status**: Draft

**Input**: User description: "BL-009: Role 3 CCB Full-Document Review, Comments & Routing. Delivers the complete Chief Engineer / CCB Approver review experience with a dedicated ECR status dashboard, unified 7-section consolidated impact document including read-only interactive 3D car design view, ability to add and update review comments with edit audit history, explicit send-back routing to either Design Engineer or Engineering Manager, and Approve / Hold / Reject dispositions with override safeguards."

## Clarifications

### Session 2026-12-28

- Q: After the Chief Engineer records a decision on the active revision (`ON_HOLD`, `APPROVED`, or `REJECTED`), should review comments on that active revision remain editable? → A: Editable on the active revision even after `ON_HOLD`, `APPROVED`, or `REJECTED`; locked only when a new revision starts (preserving every prior value in audit history).
- Q: Which CCB review comments should Design Engineers and Engineering Managers be allowed to see in read-only mode? → A: All CCB comments (section-specific and overall, current wording only) are visible read-only to Design Engineer and Engineering Manager; full prior-value edit history remains restricted to Chief Engineer.
- Q: Which engineering change requests should appear in the Chief Engineer's CCB dashboard? → A: All engineering change requests across the pipeline are accessible from the CCB dashboard, defaulting to the "Awaiting CCB Action" filter (`SUBMITTED_TO_CCB` and `ON_HOLD`), with earlier-stage items viewable read-only and decision controls disabled until in CCB review.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Dedicated CCB Queue & Unified 7-Section Consolidated Review Document (Priority: P1)

A Chief Engineer / CCB Approver opens the dedicated CCB dashboard to see all engineering change requests awaiting final review (as well as previously held, approved, rejected, or returned items for traceability). Selecting any row opens a single unified review document that consolidates the complete engineering change package, including an interactive read-only view of the car design and affected-part clearance heatmap.

**Why this priority**: The Chief Engineer cannot make an informed final approval decision unless every upstream finding—change request details, geometry interference, BOM/supplier impacts, manufacturing requirements, cost and risk recommendation, and decision history—is visible in one cohesive place.

**Independent Test**: Sign in as the Chief Engineer, open the CCB dashboard, click a change request submitted to CCB, and confirm all 7 sections and the read-only 3D car model load with complete, consistent data from prior workflow stages and zero forbidden manufacturing wording.

**Acceptance Scenarios**:

1. **Given** a Chief Engineer views the CCB dashboard, **When** change requests exist in the system, **Then** the dashboard lists all pipeline requests (defaulting to the **Awaiting CCB Action** filter for `SUBMITTED_TO_CCB` and `ON_HOLD`) showing identifiers, target parts, current revision, current status, risk/recommendation indicators, and assigned owner, with tabs/filters for **Returned**, **Finalized**, and **All (incl. In Progress)**. Early-stage items open read-only with decision actions disabled.
2. **Given** a Chief Engineer selects any change request row from the dashboard, **When** the consolidated review document opens, **Then** all 7 sections are presented clearly with quick section navigation:
   1. Executive Summary (request metadata, current revision, status, assigned owner, headline risk score, total cost, and recommendation)
   2. Change Request Analysis (classification, scope status, summary, missing-information flags, and update recommendations)
   3. CAD/BOM & 3D Evidence (affected parts, BOM dependencies, exact clash volume and minimum-distance clearance metrics, embedded read-only interactive 3D car model with heatmap inspection, and human-in-the-loop fix suggestion decisions)
   4. Supplier Impact (Tier 1 and Tier 2 suppliers separated clearly, single-source alerts, lead times, PPAP timelines, and data gaps)
   5. Manufacturing Impact (production lines, tooling changes, fixture modifications, and validation requirements — strictly excluding the phrase *"Coordinate with relevant department owners."*)
   6. Cost & Risk Recommendation (itemized one-time cost breakdown, deterministic total, weighted risk score, risk factors, and `HOLD` or `PROCEED` recommendation)
   7. Decision & Revision Audit Timeline (chronological record of revisions, comments, workflow transitions, and prior decisions across all three roles)
3. **Given** the 3D car design view is open inside the CCB review document, **When** the Chief Engineer inspects parts and clearance heatmaps, **Then** interactive rotation, zoom, part selection, and display-mode switching work, while parameter-editing and fix-application controls remain hidden or disabled (read-only).

---

### User Story 2 - Add and Update Review Comments with Edit Audit History (Priority: P1)

During or after reviewing the consolidated document, the Chief Engineer can add overall or section-specific review comments and subsequently update those comments on the active revision. Every edit preserves full transparency by visibly flagging the comment as edited with its update timestamp and recording the previous wording in an immutable audit history.

**Why this priority**: Chief Engineers routinely refine review notes as they cross-check sections or follow up on cost/supplier questions; updating notes without losing what was previously written ensures accountable engineering governance.

**Independent Test**: Add a section-specific comment as Chief Engineer, edit its text, reload the page, and confirm the new text persists, an `Edited` badge and updated timestamp are shown, and the prior text is preserved in the comment's audit history.

**Acceptance Scenarios**:

1. **Given** a Chief Engineer views an active change request, **When** they add a non-empty overall comment or a comment tagged to one of the review sections, **Then** the comment is saved with author, timestamp, current revision tag, and section scope, and appears immediately after reload.
2. **Given** a Chief Engineer clicks **Edit** on one of their comments belonging to the active revision, **When** they save revised non-empty wording, **Then** the updated text replaces the displayed current text, an `Edited` indicator with update timestamp is displayed, and the prior comment text (plus editor and edit time) is retained in the comment's edit history.
3. **Given** a Chief Engineer attempts to submit a blank or whitespace-only comment during creation or editing, **When** submitted, **Then** the system rejects the action with a clear validation message and does not overwrite any existing comment.
4. **Given** a change request has moved to a newer revision after rework, **When** the Chief Engineer views comments from an earlier revision, **Then** those prior-revision comments remain clearly tagged to their original revision number and are read-only.

---

### User Story 3 - Explicit Send-Back Routing & Final Disposition with Override Safeguards (Priority: P1)

From a persistent decision bar on the consolidated review document, the Chief Engineer can issue a final disposition (**Approve**, **Hold**, or **Reject**) or **Send Back** the change request for rework. Choosing **Send Back** requires an explicit choice of target role—either **Design Engineer** or **Engineering Manager**—and a mandatory comment explaining what must change. Approving a change that carries a `HOLD` recommendation or an unresolved geometric clash requires an explicit override acknowledgment and written justification.

**Why this priority**: Unambiguous two-target routing prevents rework bouncing to the wrong owner, and the override safeguard stops high-risk or clashing changes from being approved accidentally.

**Independent Test**: Take two change requests in CCB review: send one back to Design Engineer and one back to Engineering Manager with comments, verifying each lands in the exact target role's queue with the return banner; then attempt to approve a `HOLD`-recommended request without override acknowledgment/justification (blocked), and approve it with both provided (succeeds and records the override in the audit trail).

**Acceptance Scenarios**:

1. **Given** a Chief Engineer selects **Send Back** on a change request awaiting CCB decision (or on hold), **When** the decision dialog opens, **Then** an explicit selector requires choosing **either**:
   - **Design Engineer** — transitions status to `RETURNED_TO_DESIGN_ENGINEER` and assigns ownership to the Design Engineer, **OR**
   - **Engineering Manager** — transitions status to `RETURNED_TO_MANAGER` and assigns ownership to the Engineering Manager.
   Submitting without selecting a target or without a non-empty comment is rejected.
2. **Given** a Chief Engineer issues **Hold** or **Reject**, **When** submitting without a non-empty comment, **Then** the action is rejected; **When** a non-empty comment is supplied, **Then** status updates to `ON_HOLD` or `REJECTED` respectively and an immutable decision record is added to the timeline.
3. **Given** a change request where Cost & Risk recommended `HOLD` OR an unresolved geometric clash exists, **When** the Chief Engineer chooses **Approve**, **Then** both the interface and server require an explicit override acknowledgment confirmation **and** a non-empty justification comment; approving without either is rejected, and approving with both succeeds while flagging the decision record as an override with justification.
4. **Given** a change request where Cost & Risk recommended `PROCEED` and no unresolved clash exists, **When** the Chief Engineer chooses **Approve**, **Then** the change request transitions to `APPROVED` (comment optional or recommended) and records the decision immutably in the timeline.

---

### User Story 4 - Role-Based Access Protection & Multi-Revision Rework Continuity (Priority: P2)

Only the Chief Engineer can add or edit CCB review comments or submit CCB decisions. When a returned change request is reworked and re-submitted by lower roles, its revision number increases and the Chief Engineer sees the updated findings alongside the clearly tagged comments and decisions from prior revisions.

**Why this priority**: Preserves strict approval governance across roles and ensures multi-round engineering review stays auditable.

**Independent Test**: Attempt to create/edit a CCB comment or submit a CCB decision while signed in as Design Engineer or Engineering Manager and verify all write attempts are denied; complete a send-back, rework, and re-submit cycle and verify earlier comments stay linked to the original revision while new active-revision comments can be added.

**Acceptance Scenarios**:

1. **Given** a Design Engineer or Engineering Manager attempts to create a CCB comment, edit a CCB comment, or submit a CCB decision, **When** the request is checked, **Then** the system denies the action as forbidden and makes no state change.
2. **Given** an unauthenticated visitor attempts to view the CCB queue, view a CCB document, modify comments, or submit decisions, **When** checked, **Then** access is denied.
3. **Given** a mutating CCB request originates from an untrusted source outside the allowed application origin, **When** checked, **Then** the request is rejected.
4. **Given** a change request returned to either Design Engineer or Engineering Manager is reworked and re-submitted to CCB, **When** the Chief Engineer opens it again, **Then** the incremented revision is displayed, previous revision comments remain visible and clearly labeled with their earlier revision number (read-only), and the Chief Engineer can add new comments and record a new decision for the current revision.

---

### Edge Cases

- **Missing or incomplete upstream section data**: If an earlier stage's data is absent (for example, legacy seed records or a partially completed analysis), the affected section displays a clear "Data unavailable / not yet generated" notice and explicit data-gap badge rather than crashing or inventing values.
- **Repeated edit of the same comment**: Editing a comment multiple times appends each prior version chronologically to the comment's audit history while updating the current display text, edited badge, and latest updated timestamp.
- **Attempt to edit a comment on an earlier revision**: Once a change request advances to a newer revision, attempts to modify comments tied to an older revision are rejected so historical review records cannot be altered retroactively.
- **Attempt to decide on a change request not in CCB scope**: Submitting a CCB disposition (Approve, Hold, Reject, Send Back) on a change request still in Draft, Role 1, or Role 2 states (or already terminally finalized) is rejected as an invalid state transition.
- **Non-existent change request or comment identifier**: Opening or updating a missing record returns a clear not-found response without exposing internal details.
- **Resolving an `ON_HOLD` item**: From `ON_HOLD`, the Chief Engineer may later transition to `APPROVED` (still subject to the override safeguard if `HOLD`-recommended or clashing), `REJECTED`, `RETURNED_TO_DESIGN_ENGINEER`, or `RETURNED_TO_MANAGER`.
- **Forbidden Manufacturing wording**: Even when displaying historical or freshly generated Manufacturing outputs, the excluded phrase *"Coordinate with relevant department owners."* must never appear anywhere in the CCB view, templates, fixtures, or automated copy.
- **Part scope consistency**: CCB review continues to cover only the 6 in-scope automotive parts (Air Intake Duct, Rear Spoiler, Front Splitter, Splash Shield, Front Grille, Side Skirt) and flags any out-of-scope submission explicitly in the Change Request section.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST provide a dedicated CCB ECR status-management dashboard displaying all engineering change requests across the pipeline with a default filter set to **Awaiting CCB Action** (`SUBMITTED_TO_CCB` and `ON_HOLD`) and filter options for **Returned**, **Finalized** (`APPROVED`, `REJECTED`), and **All (incl. In Progress)**. Selecting any row opens its consolidated review document; decision controls MUST remain disabled for items not in CCB review (`SUBMITTED_TO_CCB` or `ON_HOLD`).
- **FR-002**: System MUST render a single unified CCB review document containing all 7 mandatory sections with quick jump-navigation or collapsible panels: (1) Executive Summary, (2) Change Request Analysis, (3) CAD/BOM & 3D Evidence, (4) Supplier Impact (Tier 1 & Tier 2), (5) Manufacturing Impact, (6) Cost & Risk Recommendation, and (7) Decision & Revision Audit Timeline.
- **FR-003**: System MUST embed the interactive car design 3D model inside the CCB review document in read-only mode so the Chief Engineer can inspect affected parts and clearance heatmaps without being able to alter geometry parameters or apply automated fixes.
- **FR-004**: System MUST allow the Chief Engineer to add overall or section-specific review comments tagged to the active revision, persisting author identity, creation time, section scope, and revision number.
- **FR-005**: System MUST allow the Chief Engineer to edit existing comments on the active revision (including after `ON_HOLD`, `APPROVED`, or `REJECTED` dispositions), setting an edited indicator and updated timestamp while preserving every prior comment value, editor identity, and edit timestamp in an immutable audit history. Active-revision comments lock as read-only only when a new revision starts after rework.
- **FR-006**: System MUST keep comments from previous revisions visible, clearly tagged with their original revision number, and read-only once a newer revision exists.
- **FR-007**: System MUST reject blank or whitespace-only text when creating or editing CCB comments, and when comments are mandatory for a disposition.
- **FR-008**: System MUST provide an explicit **Send Back** decision control requiring the Chief Engineer to choose **either** Design Engineer (setting status to `RETURNED_TO_DESIGN_ENGINEER` and ownership to Design Engineer) **or** Engineering Manager (setting status to `RETURNED_TO_MANAGER` and ownership to Engineering Manager), accompanied by a mandatory non-empty comment.
- **FR-009**: System MUST allow the Chief Engineer to issue **Approve**, **Hold**, or **Reject** dispositions from `SUBMITTED_TO_CCB` (and resolve `ON_HOLD` to **Approve**, **Reject**, or either **Send Back** target), recording each decision immutably with actor, role, timestamp, revision, comment, and transition details.
- **FR-010**: System MUST require a non-empty comment for **Hold**, **Reject**, **Send Back to Design Engineer**, and **Send Back to Engineering Manager** decisions.
- **FR-011**: System MUST enforce an override safeguard whenever the Chief Engineer selects **Approve** on a change request whose Cost & Risk recommendation is `HOLD` or that has an unresolved geometric clash (`clash_volume_mm3 > 0`): both the user interface and server MUST require an explicit override acknowledgment flag and a non-empty justification comment, and record the override details in the decision record.
- **FR-012**: System MUST restrict CCB comment creation, CCB comment editing, and CCB decision submission strictly to the Chief Engineer role, denying Design Engineers and Engineering Managers as forbidden and denying unauthenticated or invalid-origin requests.
- **FR-013**: System MUST surface the Chief Engineer's return comment clearly in the receiving role's workspace (Design Engineer or Engineering Manager) immediately after a **Send Back** decision, ensuring the change request appears in the chosen role's active queue, and MUST expose the current wording of all CCB comments (section-specific and overall) read-only to Design Engineers and Engineering Managers while restricting prior-value edit history to the Chief Engineer.
- **FR-014**: System MUST never include the excluded phrase *"Coordinate with relevant department owners."* anywhere in Manufacturing section display, copy, prompts, outputs, or test fixtures shown within the CCB review flow.
- **FR-015**: System MUST support the existing shared assistant chat panel and status-aligned design language from the Chief Engineer's dashboard and review document so the Chief Engineer can ask questions across BOM, CAD, supplier, and ECR documents while reviewing.
- **FR-016**: System MUST expose the complete CCB review state (comments, edit histories, decisions, override flags, and latest disposition) in a structured form ready for downstream consolidated report export.

### Key Entities *(include if feature involves data)*

- **CCB Review Comment**: A review note authored by the Chief Engineer for a specific change request and revision, optionally linked to one of the 7 document sections; tracks current text, edited status, creation time, last updated time, author, and an ordered immutable list of prior wording entries (edit history).
- **CCB Decision**: An immutable disposition record created when the Chief Engineer selects Approve, Hold, Reject, Send Back to Design Engineer, or Send Back to Engineering Manager; captures revision, disposition type, target role (for send-back), comment/justification, override acknowledgment flag, actor, and timestamp.
- **Consolidated Review Package**: The read-only unified view assembled for a change request combining request metadata, revision history, all 5 agent analyses, CAD/heatmap evidence and HITL fix records, Manager comments, CCB comments with edit history, CCB decisions, and cross-role workflow transitions.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A Chief Engineer can open any submitted change request from the CCB dashboard and locate all 7 consolidated sections (including the read-only 3D car model and recommendation summary) in a single page view within 1 click from the queue.
- **SC-002**: 100% of comment edits persist across page reloads with an `Edited` indicator, update timestamp, and intact prior-value history—zero overwritten historical wording is lost.
- **SC-003**: 100% of **Send Back** decisions route exclusively to the selected target role's queue (Design Engineer or Engineering Manager) with the return comment visible immediately, and 0% succeed without an explicit target selection and non-empty comment.
- **SC-004**: 100% of attempts to approve a `HOLD`-recommended or clashing change request without both override acknowledgment and justification comment are blocked, and 100% of justified overrides are permanently recorded in the decision audit trail.
- **SC-005**: 100% of unauthorized attempts by non-Chief Engineer roles, unauthenticated callers, or disallowed origins to write CCB comments or submit CCB decisions are denied with zero state mutation.
- **SC-006**: 0 occurrences of the excluded phrase *"Coordinate with relevant department owners."* appear anywhere in the CCB interface, displayed Manufacturing section, or associated fixtures.

## Assumptions

- Both Role 1 (`BL-007`) and Role 2 (`BL-008`) pipelines, their persisted agent runs, workflow transition matrix, and the interactive Babylon.js 3D viewer (`BL-006`) are already available and supply the upstream review data consumed by this feature.
- Active-revision comments remain editable by the Chief Engineer until a new revision is submitted; prior-revision comments automatically become read-only while staying visible and tagged to their original revision number.
- Design Engineers and Engineering Managers may view the current wording of all CCB comments (section-specific and overall) plus return comments in read-only mode, while only the Chief Engineer can add or edit CCB comments, inspect full comment edit history, or issue CCB decisions.
- Downloadable PDF and Markdown report export is handled separately in `BL-010`, and automated email alerts on approval or send-back remain out of scope for this release.
- Environment switching (`dev` local mode vs `development` cloud-backed mode) continues to reuse the project's existing authentication, origin validation, storage, and database setup without altering infrastructure resources.
