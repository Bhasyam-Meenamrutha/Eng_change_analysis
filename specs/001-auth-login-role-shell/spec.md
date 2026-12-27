# Feature Specification: Interactive Login, Environment-Switched Auth & Role Shell (BL-001)

**Feature Branch**: `001-auth-login-role-shell`

**Created**: 2026-12-27

**Status**: Draft

**Input**: User description: "Implement BL-001: Interactive Login UI, APP_ENV Auth & Role Shell for the Agentic Engineering Change Impact Analyzer"

## Clarifications

### Session 2026-12-27

- Q: Which color palette should be used for the application's primary and secondary theme tokens? → A: Option A — Deep navy primary (`#0F2942`) + steel-blue secondary (`#1677FF`).
- Q: How strict should the temporary login throttling be after repeated failed sign-in attempts? → A: Option A — 5 failed attempts per username/client within 5 minutes trigger a 60-second temporary cooldown.
- Q: What should happen when a user clicks one of the role-hint chips shown on the login page in `dev` mode? → A: Option A — Clicking a chip fills only the username field and focuses the password input (never exposing passwords).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Sign In & Role-Based Routing (Priority: P1)

As an engineering team member (Design Engineer, Engineering Manager, or Chief Engineer / CCB Approver), I want to sign in with my username and password through a clear, responsive login experience so that I am routed straight to my dedicated workspace without seeing unauthorized areas.

**Why this priority**: Authentication and role-based landing are the foundation required before any role can manage Engineering Change Requests (ECRs).

**Independent Test**: Sign in with each of the three valid accounts and verify immediate landing on that role's dashboard; sign in with invalid credentials and verify a clear error appears without revealing whether the username exists.

**Acceptance Scenarios**:

1. **Given** an unauthenticated visitor opens the application, **When** they try to open any workspace screen, **Then** they are redirected to the login screen.
2. **Given** valid credentials for `design_engineer`, **When** the user submits the login form, **Then** a session begins and they land directly on the Design Engineer Dashboard containing the ECR upload area.
3. **Given** valid credentials for `engineering_manager`, **When** the user submits the login form, **Then** a session begins and they land on the Engineering Manager Review Dashboard.
4. **Given** valid credentials for `chief_engineer`, **When** the user submits the login form, **Then** a session begins and they land on the Chief Engineer / CCB Dashboard.
5. **Given** invalid username or password credentials, **When** the user submits the login form, **Then** access is denied with a generic error notification ("Invalid username or password"), the username remains filled in, and password input stays masked with a visibility toggle.
6. **Given** an authenticated user refreshes the page, **When** the application reloads, **Then** a brief loading screen displays and the user stays signed in on their workspace.
7. **Given** an authenticated user attempts to open a workspace belonging to another role, **When** access is checked, **Then** they are shown an unauthorized-access screen with a clear path back to their own dashboard.
8. **Given** an authenticated user clicks Sign Out, **When** logout completes, **Then** their session ends and protected screens require signing in again.

---

### User Story 2 - Environment-Switched Credential Sources (Priority: P1)

As a platform operator or developer, I want authentication behavior to switch cleanly between local sample accounts (`dev`) and managed cloud accounts (`development`) via a single environment setting so that local testing works effortlessly while deployed environments fail closed and never accept sample credentials.

**Why this priority**: Safe separation between local sample accounts and deployed credentials prevents accidental security exposure.

**Independent Test**: Start the application in `dev` mode and verify the three local sample accounts work; switch the environment setting to `development` and verify local sample accounts are rejected, missing account configuration stops startup loudly, and valid managed accounts succeed.

**Acceptance Scenarios**:

1. **Given** the application runs in `dev` mode with local sample accounts configured, **When** any of the three approved sample users signs in, **Then** sign-in succeeds and clickable role-hint chips appear on the login page that fill only the username field and focus the password input (without exposing passwords).
2. **Given** the application runs in `development` mode, **When** the login page renders, **Then** local role-hint chips are hidden and local sample credential fallbacks are completely ignored.
3. **Given** the application runs in `development` mode without required managed account configuration or allowed origin configuration, **When** the system starts, **Then** startup fails clearly rather than falling back to insecure defaults.
4. **Given** the application runs in `development` mode with a valid managed account directory, **When** an approved user signs in, **Then** credentials are verified securely, directory reads are cached temporarily to reduce latency, and state-changing requests from disallowed origins are rejected.

---

### User Story 3 - Design System Login Experience & Role Shell (Priority: P2)

As an engineering user across any of the three roles, I want a cohesive, accessible, visually polished workspace shell with consistent typography, progress indicators, collapsible navigation, status notifications, and placeholders for the upcoming shared chat assistant and car 3D model so that the application feels unified from day one.

**Why this priority**: Establishing consistent visual design and layout shells across all three roles prevents rework when later waves plug in file uploads, chat, 3D visualization, and agent reports.

**Independent Test**: Inspect the login page and all three role workspaces on desktop and laptop viewports, verifying typography, focus states, collapsible sidebar behavior, loading indicator, error/info notifications, and presence of the shared assistant trigger and 3D model panel slots.

**Acceptance Scenarios**:

1. **Given** a user views the login page, **When** rendered, **Then** it presents a balanced split layout displaying the 6 in-scope automotive parts (*Air Intake Duct, Rear Spoiler, Front Splitter, Splash Shield, Front Grille, Side Skirt*), a 3-stage role workflow preview, an environment status badge, and an interactive sign-in form supporting keyboard submission and password visibility toggling.
2. **Given** a user submits valid credentials on the login page, **When** sign-in is in progress, **Then** the submit control indicates loading and a 3-dot animated indicator displays smoothly until navigation completes.
3. **Given** any signed-in role views their dashboard, **When** rendered, **Then** the shell displays a collapsible sidebar, header with username, role badge, and Sign Out action, a persistent "BOM & ECR Assistant" trigger slot, and a car design 3D model panel slot.
4. **Given** a signed-in role views their dedicated dashboard, **When** rendered, **Then** each role sees its own ECR status-management queue table (compact, sticky-header rows) with sample placeholder entries that can be clicked to preview a role-scoped detail placeholder view.

---

### User Story 4 - Design Engineer Upload Landing Dashboard (Priority: P2)

As a Design Engineer, I want to land immediately on a dashboard containing an ECR and supporting-file upload area so that I can select a part from the 6 supported automotive parts, attach documents with immediate validation feedback, and review selected files before submitting them.

**Why this priority**: Immediate upload access on login is a core user requirement for the Design Engineer persona.

**Independent Test**: Sign in as `design_engineer`, drag/select a valid file for an approved part, confirm a removable file chip appears and adds a preview entry to the dashboard list; attempt an unsupported file type and verify a clear error notification appears.

**Acceptance Scenarios**:

1. **Given** `design_engineer` finishes logging in, **When** the dashboard renders, **Then** the prominent drag-and-drop upload panel, file category selector (ECR Document, BOM File, CAD Model, Reference Doc), and part selector limited strictly to the 6 in-scope parts are immediately visible.
2. **Given** `design_engineer` drops or selects a valid file, **When** client-side validation passes, **Then** the file displays as a removable chip tagged with its selected category and part, and records a local preview receipt in the recent uploads table until Wave 2 persistent storage is wired.
3. **Given** `design_engineer` selects an unsupported file type or oversized file, **When** validated, **Then** the file is rejected with a styled error notification stating the allowed formats and size limit.
4. **Given** `engineering_manager` or `chief_engineer` logs in, **When** their landing dashboards render, **Then** the creator upload panel is not shown on their home screens.

---

### Edge Cases

- Five consecutive failed sign-in attempts for the same username/client within a 5-minute window trigger a 60-second temporary cooldown (returning generic throttling feedback without revealing whether the username exists).
- Submitting the login form with blank username or password highlights inline validation errors without sending a network request.
- Direct navigation to an unknown route redirects authenticated users to their role dashboard (or shows a friendly not-found screen with a link home) and unauthenticated users to login.
- Session expiration while browsing redirects the user gracefully to the login screen with an informational notice.
- Changing the environment setting from `dev` to `development` and restarting takes effect immediately with zero code edits.
- Long usernames or narrow laptop/tablet viewports wrap or collapse cleanly without horizontal page overflow.
- Repeatedly clicking Sign In while a request is in flight does not fire duplicate login submissions.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST authenticate users strictly with username and password (no external social/OAuth sign-in) and issue protected, expiring sessions.
- **FR-002**: System MUST support exactly three approved roles: `design_engineer`, `engineering_manager`, and `chief_engineer`, routing each to its dedicated dashboard upon sign-in.
- **FR-003**: System MUST switch credential verification behavior solely via the `APP_ENV` setting between `dev` (local sample accounts from environment config) and `development` (managed cloud account directory with strict origin validation and fail-closed startup).
- **FR-004**: System MUST never fall back to local sample accounts when `APP_ENV=development`, and MUST reject unknown or invalid `APP_ENV` values at startup.
- **FR-005**: System MUST return generic authentication failure feedback for invalid usernames or passwords (no account enumeration) and enforce temporary throttling of 5 failed attempts per username/client within 5 minutes triggering a 60-second cooldown.
- **FR-006**: System MUST protect every non-public operation against unauthenticated access and protect every state-changing operation against disallowed request origins (in `development`, require a matching `Origin` or `Referer` origin and reject missing/mismatched origins; in `dev`, validate when `Origin` is present).
- **FR-007**: System MUST enforce role authorization server-side and display a clear unauthorized view in the interface when a user attempts to open another role's workspace.
- **FR-008**: System MUST provide an interactive, responsive login page displaying the 6 in-scope automotive parts, a 3-stage role hierarchy preview, live environment indicator, password visibility toggle, keyboard submit support, and `dev`-only clickable role-hint chips that fill only the username field and focus the password input (never exposing passwords).
- **FR-009**: System MUST display the upload dropzone immediately on the Design Engineer landing dashboard, limiting the part selector exclusively to the 6 in-scope parts (*Air Intake Duct, Rear Spoiler, Front Splitter, Splash Shield, Front Grille, Side Skirt*), validating file types and sizes client-side, and showing removable file chips.
- **FR-010**: System MUST provide a dedicated ECR status-management dashboard shell for all three roles (with clickable rows leading to a role-scoped detail placeholder), a persistent "BOM & ECR Assistant" chat trigger slot, and a car design 3D model panel slot in all three role UIs.
- **FR-011**: System MUST apply the project's established visual design system (clean white canvas, Montserrat typography normalized to valid variable weights, consistent semantic color tokens, slim scrollbars, animated 3-dot activity indicator, trapezoidal step indicators, sticky compact tables, and styled notifications) with zero conflicting styling rules.
- **FR-012**: System MUST expose a non-sensitive health indicator reporting operational status, active environment mode, and active credential source mode without leaking secrets.
- **FR-013**: System MUST exclude local secret files from version control and provide a placeholder-only environment template documenting all required local and cloud settings.

### Key Entities *(include if feature involves data)*

- **Account**: Represents an authorized user identity containing a unique username, protected password verifier, assigned role (`design_engineer`, `engineering_manager`, or `chief_engineer`), and display name.
- **Session**: Represents an authenticated user's active login period with expiration time, associated account/role, and revocation on logout.
- **Role Workspace Profile**: Defines a role's human-readable title, default landing route, allowed routes, and permitted capabilities.
- **Local Upload Receipt (Wave 1 Preview)**: Represents a client-side selected file entry on the Design Engineer dashboard capturing file name, size, selected category, selected part (from the 6 in-scope parts), and timestamp prior to persistent storage integration in Wave 2.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: All three approved roles can complete sign-in and land on their correct dashboard in under 5 seconds (and under 2 seconds during local `dev` testing).
- **SC-002**: 100% of unauthorized workspace access attempts (unauthenticated or wrong role) are blocked and routed cleanly to login or unauthorized feedback.
- **SC-003**: Switching the environment mode from `dev` to `development` blocks 100% of local sample credentials and fails startup 100% of the time when required managed account or origin configuration is missing.
- **SC-004**: 100% of invalid login attempts display generic feedback without exposing whether the username exists.
- **SC-005**: The Design Engineer immediately sees and can test the upload panel within 0 extra clicks after signing in, with 100% of unsupported file selections rejected before submission.
- **SC-006**: The login page and all three role shells render cleanly with zero layout overflow on standard laptop (1280×720) and desktop (1920×1080) viewports, and zero console errors across login, reload, navigation, and logout flows.

## Assumptions

- **Brand Palette Hex Defaults**: The semantic theme tokens use deep navy primary (`#0F2942`) and steel-blue secondary (`#1677FF`) with neutral borders/backgrounds (`border.DEFAULT`, `border.input`, `background2`, `background3`, `muted`, `white`) centralized in theme configuration so they can be updated in one place later.
- **Switch Active Color Consolidation**: The provided CSS defines the active switch state twice with two tokens; `primary.DEFAULT` is used as the single canonical rule.
- **Upload Persistence Boundary**: Wave 1 provides client-side upload selection, validation, and preview receipts via a swappable upload adapter; real cloud storage persistence and database records are wired in Wave 2 (`BL-003`).
- **Chat & 3D Panel Slots**: Wave 1 includes clearly labeled, styled trigger/panel slots in all three role shells; live RAG chat (`BL-004`) and the interactive 3D car viewer (`BL-006`) plug into those slots in Waves 2 and 3.
- **Placeholder Sample Data**: Role dashboard queue tables in Wave 1 display representative sample ECR records restricted to the 6 in-scope parts so status-management layouts can be reviewed immediately.
- **Default Session Duration**: Active sessions last 8 hours (`28800` seconds) unless the user signs out earlier; managed account directory reads cache for 5 minutes (`300` seconds).
- **File Validation Defaults**: Wave 1 accepts `.pdf`, `.docx`, `.txt`, `.md`, `.csv`, `.xlsx`, `.step`, `.stp`, `.stl`, and `.glb` up to 25 MB (50 MB for CAD formats), matching Wave 2 expectations.
