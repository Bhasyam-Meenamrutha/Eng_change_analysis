# Feature Specification: E2E Integration, Security & Deployment Verification

**Feature Branch**: `011-e2e-security-and-deployment-verification`

**Created**: 2026-12-28

**Status**: Draft

**Input**: User description: "BL-011: E2E Integration, Security & Deployed Cloud Run Verification. Final end-to-end verification and security hardening pass validating all 3 roles, authentication, origin protection, RBAC matrix, RAG ACL isolation, path-traversal and file-type blocking, secret-leak hygiene, full 3-role multi-revision rework workflow (including 3D inspection, RAG chat, HITL fixes, CCB comment editing, dual send-back routing, and PDF/MD export), excluded-phrase enforcement, dependency audits, CI/CD & infrastructure contract checks, and live cloud release sign-off checklist."

## Clarifications

### Session 2026-12-28

- Q: Since this workspace does not have live GCP Cloud Run credentials or GitLab CI access, which end-to-end verification deliverables should `BL-011` build and run now? → A: Build and run the full Python `pytest` security + 3-role E2E suite, static infra/CI contract checks, frontend bundle secret scan, dependency audit (`npm audit` / `pip-audit` availability check), and `docs/RELEASE_VERIFICATION.md` live sign-off runbook marking unexecuted Cloud Run/CI steps as `PENDING` (no Playwright browser installation).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Comprehensive Security & Access-Control Verification (Priority: P1)

As a security reviewer preparing the POC release, I want an automated verification suite that exhaustively checks every application endpoint against unauthenticated callers, spoofed origins, cross-role privilege escalation, restricted document leakage, unsafe uploads/downloads, and accidental secret exposure.

**Why this priority**: Because the cloud entry point is publicly reachable and backend storage grants broad bucket access to the service identity, application-layer enforcement is the primary security boundary protecting engineering data.

**Independent Test**: Run the automated security verification suite and confirm 100% of protected routes reject unauthenticated calls, 100% of mutating calls reject spoofed origins, cross-role matrix checks deny unauthorized actions, RAG searches never leak restricted documents, and built client bundles contain zero secrets.

**Acceptance Scenarios**:

1. **Given** an unauthenticated caller probes every application endpoint except the health check and sign-in endpoints, **When** inspected, **Then** every protected endpoint returns an unauthorized denial without disclosing internal data.
2. **Given** a signed-in user submits any state-changing request carrying a spoofed or disallowed origin, **When** inspected, **Then** the request is rejected as forbidden with zero state mutation.
3. **Given** each role attempts actions belonging exclusively to other roles (Design Engineer calling Manager/CCB writes, Engineering Manager calling Design Engineer/CCB decision writes, Chief Engineer attempting unauthorized Role 1/2 draft mutations), **When** inspected, **Then** every unauthorized attempt is denied as forbidden.
4. **Given** documents restricted to specific roles exist in the knowledge store, **When** another role queries the assistant chat or lists/downloads restricted folders, **Then** zero restricted content or source citations leak.
5. **Given** uploads or downloads contain path-traversal patterns, null bytes, disallowed extensions, or oversized payloads, **When** submitted, **Then** all unsafe requests are rejected cleanly without writing outside managed folders.
6. **Given** the compiled frontend distribution bundle and repository configuration templates are scanned, **When** checked for credentials, private keys, or development account passwords, **Then** zero secrets appear in client artifacts or tracked templates.

---

### User Story 2 - Full Three-Role End-to-End Rework Journey (Priority: P1)

As the project team validating release readiness, I want an automated end-to-end test that executes the complete three-role engineering change lifecycle on an in-scope automotive part—including revisions, assistant chat, geometry analysis, human-in-the-loop fixes, comment editing, both send-back routes, final approval, and report export—proving all waves integrate seamlessly.

**Why this priority**: Individual ticket tests confirm isolated modules; only an uninterrupted end-to-end journey proves the full business workflow operates reliably from initial upload through archived final report.

**Independent Test**: Execute the end-to-end workflow test covering Design Engineer (`v1 -> v2`), Engineering Manager (`send back -> resubmit`), and Chief Engineer (`comment -> edit -> send back to Manager -> send back to Design Engineer -> approve -> export PDF & Markdown`) and verify every state transition, audit record, and exported report passes cleanly.

**Acceptance Scenarios**:

1. **Given** a **Design Engineer** signs in and creates an ECR for **Front Splitter** (in-scope), **When** they ask the assistant a BOM question, run Role 1 analysis (Change Request guidance + CAD/BOM affected parts & preliminary risk score), inspect geometry interference & HITL fix options, upload a revised ECR (`v2`), and submit to Manager, **Then** status transitions cleanly to Manager review with revision history and citations intact.
2. **Given** an **Engineering Manager** opens the submitted ECR, **When** they run Role 2 analysis (Tier 1/2 suppliers, manufacturing excluding the forbidden phrase, and deterministic cost/risk recommendation), record a comment, send the ECR back to Design Engineer, receive the re-submission, and approve submission to CCB, **Then** the ECR lands in CCB review with preserved audit history across both rounds.
3. **Given** a **Chief Engineer** opens the consolidated 7-section review document, **When** they add a review comment, edit that comment, send back to Engineering Manager (re-submitted), send back to Design Engineer (reworked & re-submitted), approve the final revision (providing override acknowledgment & justification if `HOLD`/clashing), and export both PDF and Markdown reports, **Then** prior-revision comments stay read-only and tagged to their original revision, updated comments appear in the exported reports without prior draft history, and versioned artifacts persist under the reports archive.
4. **Given** the entire repository and generated reports are scanned case-insensitively, **When** checked for *"Coordinate with relevant department owners."*, **Then** zero occurrences exist anywhere in application code, prompts, UI copy, fixtures, or exported reports.

---

### User Story 3 - Deployment Contract, Dependency Hygiene & Release Sign-Off Package (Priority: P2)

As a release engineer preparing cloud deployment, I want automated static checks covering infrastructure/pipeline alignment, dependency vulnerability audit results, and an accurate release sign-off checklist separating locally verified evidence from checks that require the live cloud environment and CI runner.

**Why this priority**: Distinguishing verified local/CI facts from pending live cloud checks prevents false sign-off and ensures the team has an exact, repeatable playbook for Cloud Run verification.

**Independent Test**: Run the deployment contract check and dependency audit, and confirm every required cloud check (database migration job, secret seeding, BigQuery chat audit schema, managed storage folders, CAD engine reproducibility check, structured logging, and test-bucket cleanup status) is clearly documented with pass/pending status and exact verification commands.

**Acceptance Scenarios**:

1. **Given** the project's deployment configuration and container definitions are inspected automatically, **When** checked against required contracts, **Then** cloud runtime mode is enforced (not local dev mode), database migration has a single linear head, container ports align consistently, and test-bucket/resource notes are documented cleanly.
2. **Given** backend and frontend dependency audits run, **When** results are reviewed, **Then** any critical or high vulnerabilities are reported transparently with status and mitigation notes.
3. **Given** a release verification and sign-off report is generated, **When** reviewed by stakeholders, **Then** locally verified suites and pending live cloud checks (requiring the live CI runner, Cloud Run URL, Secret Manager, Cloud SQL, BigQuery, and GCS) are labeled accurately without fabricating unexecuted cloud results.

---

### Edge Cases

- **Unreachable live cloud services during offline verification**: Verification cleanly separates offline/automated checks from live cloud smoke checks and marks unexecuted live checks `PENDING (Requires Live GCP / GitLab CI)` rather than skipping silently or fabricating pass results.
- **Newly added endpoints not listed manually**: The unauthenticated security check discovers routes dynamically from the application route table so no future endpoint can slip through untested.
- **Multi-round rework loop (`v1 -> v2 -> v3`)**: Prior-revision comments stay immutable and correctly attributed across multiple send-backs targeting both Design Engineer and Engineering Manager.
- **Override approval during E2E**: If the tested E2E scenario triggers a `HOLD` recommendation or clash, approval exercises the override acknowledgment and justification path cleanly.
- **Non-destructive verification**: Automated security and E2E checks run against isolated temporary storage/databases and never alter developer `.env` values or stateful cloud infrastructure.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST include an automated security test suite dynamically enumerating every registered application route and asserting that all endpoints except health check and login reject unauthenticated callers (`401`).
- **FR-002**: Security suite MUST assert that every state-changing endpoint rejects requests with spoofed/disallowed origins (`403`) and that the full cross-role RBAC matrix enforces `403` for unauthorized actions across all three roles.
- **FR-003**: Security suite MUST verify RAG document access isolation (no restricted content/citations leak), upload/download path-traversal blocking, disallowed extension blocking, and absence of hardcoded secrets/passwords inside the built frontend bundle and tracked templates.
- **FR-004**: System MUST include an automated full three-role E2E integration test executing Design Engineer (`v1 -> v2`, assistant chat, Role 1 agents, geometry/HITL, submit), Engineering Manager (Role 2 agents, comment, send back to DE, resubmit to CCB), and Chief Engineer (add/edit comment, send back to Manager, send back to DE, final approve with override if required, PDF & Markdown report export under `reports/`).
- **FR-005**: Automated verification MUST enforce a repository-wide case-insensitive negative assertion guaranteeing *"Coordinate with relevant department owners."* does not appear in application code, prompts, schemas, UI copy, fixtures, or exported PDF/Markdown reports.
- **FR-006**: System MUST include automated static deployment-contract checks verifying cloud runtime environment configuration (`development`, not `dev`), single linear database migration head, container port consistency, CAD verification build contract, and chat-audit 6-column schema alignment.
- **FR-007**: Verification MUST execute available dependency vulnerability scans (frontend and backend, reporting transparently if an optional audit tool is unavailable) and document any critical/high findings.
- **FR-008**: System MUST produce a structured release verification & sign-off document (`docs/RELEASE_VERIFICATION.md`) recording exact local test results, dependency scan summaries, architecture/security confirmations, and an actionable live Cloud Run / GitLab CI verification checklist with clear `PASS` vs. `PENDING` status (never fabricating live GCP runs). Browser-based Playwright installation is excluded in favor of fast automated API E2E + static verification plus documented manual/CI smoke steps.

### Key Entities *(include if feature involves data)*

- **Release Verification Record**: Summary document capturing automated test outcomes, security matrix status, excluded-phrase verification, dependency audit findings, static infrastructure contract checks, and pending live Cloud Run sign-off fields (`pipeline_url`, `frontend_service_url`, sample report keys, `storage_test.tf` cleanup status).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of dynamically discovered protected routes reject unauthenticated callers (`401`) and 100% of tested cross-role/spoofed-origin calls return `403`.
- **SC-002**: 100% of the end-to-end 3-role multi-round rework scenario (including `v1 -> v2 -> v3`, comment edits, dual send-back targets, final disposition, and PDF/MD exports) passes automatically with zero regressions.
- **SC-003**: 0 occurrences of *"Coordinate with relevant department owners."* appear anywhere across the application source, fixtures, or exported reports.
- **SC-004**: 0 secrets, session keys, or development account passwords appear in the built frontend distribution bundle.
- **SC-005**: 100% of static deployment contracts (runtime env mode, single migration head, container ports, audit schema) pass, and 100% of live cloud items requiring external credentials are transparently documented as `PENDING` with runnable verification commands.

## Assumptions

- Waves 1–5 feature tickets (`BL-001` through `BL-010`) are already implemented and passing in the workspace.
- Local verification runs in `APP_ENV=dev` with isolated temporary SQLite databases and local disk storage.
- Live GCP Cloud Run verification (`migrate-db`, `tarun-accounts` Secret Manager seeding, `verify-cad-engine`, BigQuery `tarun_chat.messages`, GCS managed folders, Playwright smoke against deployed URL, and Cloud Logging inspection) requires GitLab CI/CD and CloudOps credentials that are not available in this local offline session; those steps are documented honestly for execution during CI/CD rollout.
- Multi-region load testing and future-scope capabilities (internal sub-assemblies, email phase alerts, extra parts, Vertex AI Vector Search cutover) remain out of scope.
