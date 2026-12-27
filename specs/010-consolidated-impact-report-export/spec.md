# Feature Specification: Consolidated Impact Report Export

**Feature Branch**: `010-consolidated-impact-report-export`

**Created**: 2026-12-28

**Status**: Draft

**Input**: User description: "BL-010: Consolidated Impact Report Export (reports/). Generates deterministic, executive-ready consolidated ECR Impact Reports in PDF and Markdown formats containing all 5 agent findings, exact B-Rep clash and automated fix summary, cost/risk breakdown, updated CCB review comments, and full decision/routing history. Saves versioned report artifacts under the managed reports storage area without overwriting prior versions, with safe download and export controls."

## Clarifications

### Session 2026-12-28

- Q: Which roles should be authorized to generate and download consolidated impact reports? → A: Both Chief Engineer (`chief_engineer`) and Engineering Manager (`engineering_manager`) can generate and download consolidated reports; Design Engineer (`design_engineer`) is forbidden (`403`).
- Q: Should exported PDF and Markdown reports include the prior-wording edit history of CCB comments, or only the latest updated wording with an `Edited` badge and timestamp? → A: Include only the latest current wording of each CCB comment with revision tag, section label, `Edited` indicator, and update timestamp (omitting prior-wording edit history to match `BL-009` visibility rules).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Generate Versioned Consolidated Impact Reports (Priority: P1)

A reviewer triggers report generation for a consolidated engineering change request in either PDF or Markdown format. The system deterministically assembles an executive-ready report from the latest consolidated change package and stores it as a new versioned artifact under the dedicated reports archive without overwriting any previously generated report.

**Why this priority**: Engineering organizations need immutable, shareable, point-in-time decision records capturing the exact findings, geometry interference metrics, cost totals, and review comments that supported a governance decision.

**Independent Test**: Generate both a PDF and a Markdown report for a reviewed engineering change request, trigger generation a second time, and confirm four distinct versioned artifacts are preserved with complete sections and matching verbatim figures.

**Acceptance Scenarios**:

1. **Given** an engineering change request has a consolidated review package, **When** a user requests export in PDF or Markdown format, **Then** the system creates a new versioned artifact labeled with the request identifier, active revision number, and generation timestamp in the managed reports archive without overwriting prior versions.
2. **Given** a generated PDF or Markdown report is inspected, **When** compared against the live review package, **Then** it contains:
   - Cover metadata (request identifier, title, target part, scope status, revision, workflow status, assigned owner, generated timestamp, and requesting user)
   - Executive Summary with headline risk score, total one-time cost, and `HOLD` or `PROCEED` recommendation
   - All 5 agent sections (Change Request, CAD/BOM, Supplier Tier 1 & Tier 2 with single-source alerts, Manufacturing, and Cost & Risk) with source citations and explicit data-gap notices
   - Exact interference clash volume, minimum distance, required clearance, and human-in-the-loop automated fix decisions matching the recorded geometry analysis verbatim
   - Exact itemized one-time cost lines and total matching the recorded financial calculation verbatim
   - Updated CCB review comments (tagged by section and revision) showing edited indicators and timestamps
   - Complete cross-role decision, override acknowledgment, and revision routing audit trail
3. **Given** the Manufacturing section of any generated PDF or Markdown report is inspected, **When** scanned case-insensitively, **Then** the excluded phrase *"Coordinate with relevant department owners."* does not appear anywhere in the report.

---

### User Story 2 - Download Latest Exported Report Safely (Priority: P1)

From the CCB review document or dashboard, an authorized user clicks **Export PDF** or **Export Markdown** (or downloads the most recent archived copy for an approved or historical record). The system delivers the file with the correct content type and a safe download filename.

**Why this priority**: Stakeholders need one-click access to downloadable archival copies for offline distribution, regulatory records, and leadership reviews.

**Independent Test**: Click **Export PDF** and **Export Markdown** from the CCB view and verify each response downloads a non-empty file with the proper media type, safe attachment filename, and valid file content (valid PDF document structure or well-formed Markdown).

**Acceptance Scenarios**:

1. **Given** a user clicks **Export PDF** or **Export Markdown** from the CCB review document or dashboard, **When** generation completes, **Then** the report is persisted in the reports archive and made immediately available for download with the proper document format label (`application/pdf` or `text/markdown`) and a sanitized attachment filename free of path traversal characters.
2. **Given** at least one report has already been generated for a change request and format, **When** an authorized user requests the latest archived report for that format, **Then** the system returns the newest stored version without regenerating or altering prior versions.
3. **Given** no report has been generated yet for a requested format, **When** a user requests the latest archived report, **Then** the system responds clearly that no exported report exists yet rather than returning an empty or corrupt file.

---

### User Story 3 - Deterministic Accuracy, Access Controls & Environment Portability (Priority: P2)

Report exports remain strictly deterministic (no generative re-writing of numbers or recommendations), enforce authentication, origin validation, and role authorization, and store/retrieve files consistently in both local development mode and cloud-backed mode.

**Why this priority**: Compliance artifacts must never hallucinate altered numbers, leak restricted records to unauthorized users, or behave inconsistently across local and deployed environments.

**Independent Test**: Call export and download endpoints unauthenticated (denied), from an untrusted origin on generation (denied), and verify generated reports match source metrics identically across repeated runs in local mode.

**Acceptance Scenarios**:

1. **Given** an unauthenticated caller attempts to generate or download a report, **When** checked, **Then** access is denied.
2. **Given** a caller submits a report-generation request from an untrusted application origin, **When** checked, **Then** the request is rejected without storing an artifact.
3. **Given** a change request is exported before all 5 agent analyses have completed, **When** the report renders, **Then** incomplete sections explicitly display *"Data unavailable / not yet generated"* notices rather than fabricating values or failing.
4. **Given** a user requests an unsupported export format (anything other than PDF or Markdown), **When** checked, **Then** the system rejects the request with a clear validation message.

---

### Edge Cases

- **Missing upstream agent data**: Legacy or early-stage requests lacking one or more agent runs produce a complete report noting unavailable sections and data gaps transparently.
- **Special characters in titles, comments, or part names**: Unicode punctuation, quotes, ampersands, Markdown syntax characters, and long unbroken strings render cleanly without corrupting PDF layout or breaking Markdown tables.
- **Long audit trails and multi-revision comment histories**: PDF reports paginate cleanly with repeating section readability and zero clipped tables or overlapping text.
- **Multiple rapid exports within the same second**: Artifact filenames remain unique so two concurrent or back-to-back exports never overwrite each other.
- **Non-existent change request identifier**: Attempting to export or download a missing request returns a clear not-found response without writing any orphan artifact.
- **Forbidden Manufacturing wording**: Even if an input record or fixture ever attempted to supply *"Coordinate with relevant department owners."*, report generation guarantees the phrase never appears in the rendered output.
- **Path traversal safety**: Sanitized identifiers and controlled storage prefixes ensure exported artifacts are written solely inside the dedicated reports archive.
- **No overwrite of prior reports**: Generating a new report after comment edits or rework creates a new artifact alongside earlier versions, preserving complete archival history.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST generate deterministic, executive-ready consolidated engineering change impact reports in both **PDF** (`pdf`) and **Markdown** (`md`) formats directly from the consolidated review package without invoking generative rewriting of metrics, costs, or recommendations.
- **FR-002**: System MUST store every generated report as an immutable, versioned artifact under the dedicated `reports/` storage area using a unique path incorporating the request identifier, active revision, and generation timestamp so prior versions are never overwritten.
- **FR-003**: System MUST include all required sections in both PDF and Markdown exports: cover metadata, Executive Summary with `HOLD`/`PROCEED` recommendation, Change Request Analysis, CAD/BOM & exact interference/fix metrics, Supplier Tier 1 & Tier 2 with single-source alerts, Manufacturing Impact, Cost & Risk breakdown with exact deterministic total, updated CCB review comments (**latest current wording only**, tagged by section and revision, with `Edited` indicators and update timestamps — omitting prior-wording edit history), source citations, explicit data-gap notices, and the complete cross-role decision and routing audit trail.
- **FR-004**: System MUST preserve verbatim numerical accuracy between the source review package and generated reports (clash volume, minimum distance, required clearance, risk scores, itemized one-time costs, and total one-time cost).
- **FR-005**: System MUST strictly prevent the excluded phrase *"Coordinate with relevant department owners."* from appearing anywhere in the Manufacturing section or overall text of generated PDF and Markdown reports.
- **FR-006**: System MUST provide a download action returning the latest stored report for a requested format with proper media types (`application/pdf` for PDF, `text/markdown` for Markdown) and safe sanitized attachment download headers; if no export exists yet for that format, it MUST return a clear not-found response.
- **FR-007**: System MUST reject unsupported format values with a clear validation error.
- **FR-008**: System MUST expose **Export PDF** and **Export Markdown** controls in the CCB review document view and CCB dashboard (as well as Engineering Manager detail view) so authorized users can generate and download reports in one workflow, including for finalized/historical records (`APPROVED`, `REJECTED`, `ON_HOLD`).
- **FR-009**: System MUST enforce authentication on all report generation and download actions, enforce trusted-origin validation on report generation, and authorize both **Chief Engineer** and **Engineering Manager** roles for report generation and download while denying **Design Engineer** as forbidden (`403`).
- **FR-010**: System MUST work identically in local development mode (local report storage) and cloud-backed mode (managed cloud `reports/` folder) via the project's existing environment switch without modifying infrastructure resources.
- **FR-011**: System MUST render gracefully when optional sections (agent outputs, comments, or decisions) are absent, clearly marking them unavailable without crashing or fabricating values.

### Key Entities *(include if feature involves data)*

- **Exported Report Artifact**: A versioned, immutable PDF or Markdown document stored inside the managed `reports/` area; identified by request identifier, active revision number, format (`pdf` or `md`), generation timestamp, unique storage key, content type, byte size, and requesting user.
- **Consolidated Impact Package**: The existing read-only review package produced by the CCB review feature (`BL-009`), serving as the single authoritative input for report rendering.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Authorized users can generate and download a complete consolidated PDF or Markdown report from the CCB view in a single click sequence with zero manual copy-paste.
- **SC-002**: 100% of numerical metrics (clash volume, minimum clearance, risk scores, cost line items, and total one-time cost) in exported reports match the source review package verbatim.
- **SC-003**: 100% of repeated exports preserve all prior versions under the `reports/` storage area (0 overwrites across consecutive or same-second exports).
- **SC-004**: 100% of generated PDFs are valid non-empty PDF documents, and 100% of Markdown exports contain all required section headings cleanly.
- **SC-005**: 0 occurrences of the excluded phrase *"Coordinate with relevant department owners."* appear in any generated PDF or Markdown report or associated fixture.
- **SC-006**: 100% of unauthenticated callers, invalid-origin generation attempts, and unsupported format requests are rejected without writing artifacts.

## Assumptions

- The consolidated CCB review package (`BL-009`) already supplies all 7 sections, updated CCB comments, edit indicators/timestamps, override records, and audit timeline events.
- Report generation uses deterministic template rendering and a self-contained PDF generator so no external browser binaries, cloud API calls, or unapproved infrastructure changes are required.
- Automated email distribution of exported reports remains out of scope for this release.
- Both Chief Engineer and Engineering Manager may generate and download reports; Design Engineer is denied (`403`). Exported reports include the latest wording of CCB comments with `Edited` indicators and timestamps (prior-wording edit history stays Chief Engineer–only in the UI/API per `BL-009`).
