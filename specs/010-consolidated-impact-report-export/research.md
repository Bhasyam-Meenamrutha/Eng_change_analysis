# Phase 0 Research: Consolidated Impact Report Export (`reports/`)

## Decision 1: Pure-Python PDF Library (`reportlab` vs. `weasyprint` vs. `fpdf2`)
- **Decision**: Use **`reportlab>=4.2.0,<5.0.0`** (Platypus `SimpleDocTemplate`, `Table`, `Paragraph`, `Spacer`, `PageBreak`).
- **Rationale**: Pure-Python with zero system/OS library dependencies (no Cairo/Pango/GTK/Chromium), installs identically on Windows local dev (`backend\.venv`) and Linux AMD64 `backend/Dockerfile` (`python:3.12-slim`), produces crisp paginated tables with repeating headers and reliable Unicode/XML escaping, and runs fast (`<250ms` per report).
- **Alternatives considered**:
  - `weasyprint`: requires native Pango/Cairo/GDK-PixBuf OS packages in `backend/Dockerfile` and fails out-of-the-box on Windows without GTK.
  - `fpdf2`: viable, but ReportLab's Platypus table wrapping and flowable pagination are stronger for multi-section engineering dossiers.

## Decision 2: Artifact Indexing Without DB Migrations (`StorageProvider.list_keys`)
- **Decision**: Extend `StorageProvider` (`LocalDiskStorage` + `GCSStorage`) with `list_keys(prefix: str) -> List[str]`, and store artifacts directly at:
  `reports/<safe_ecr_id>/v<rev>-<YYYYMMDDTHHMMSSffffffZ>.<ext>`
  (UTC ISO-basic timestamp with **microseconds**).
- **Rationale**:
  - Zero Alembic migration changes (`0005_ccb_comments_and_decisions` remains the single head).
  - Zero pollution of `documents` table (which feeds `BL-003` Document Library & `BL-004` RAG indexing).
  - Lexicographic sorting on `<YYYYMMDDTHHMMSSffffffZ>` (or parsing timestamp segment) deterministically selects the newest artifact for `GET .../report/latest`, even across back-to-back same-second exports.
- **Alternatives considered**: Recording rows in `documents` — rejected because `indexing_service.index_all_active()` would accidentally index exported reports into RAG chunks and duplicate ECR data inside retrieval results.

## Decision 3: Role Access Policy on Report Endpoints (Clarification Q1)
- **Decision**: Authorize `require_roles(Role.CHIEF_ENGINEER, Role.ENGINEERING_MANAGER)` on `POST /api/ccb/ecrs/{ecr_id}/report` and `GET /api/ccb/ecrs/{ecr_id}/report/latest`, keeping `design_engineer` denied (`403`). Keep all other `/api/ccb/*` routes strictly `chief_engineer`-only.
- **Rationale**: Directly implements Clarification Q1 (Option A) and `BL-010`'s user story without relaxing `BL-009` governance.

## Decision 4: Stripping CCB Comment `edit_history` (Clarification Q2)
- **Decision**: Report renderers only read `{author_username, section_key, revision, comment, is_edited, updated_at, created_at}` from each CCB comment — never `edit_history`.
- **Rationale**: Directly implements Clarification Q2 (Option A), ensuring shared downloadable reports never leak prior-wording draft notes restricted to Chief Engineer in `BL-009`.

## Decision 5: Defensive Excluded-Phrase Guard
- **Decision**: Both Markdown and PDF renderers run a defensive check/filter on the Manufacturing section text ensuring `"Coordinate with relevant department owners."` (case-insensitive) is never emitted into any rendered artifact.
- **Rationale**: Satisfies Constitution Principle III hard exclusion and `BL-010` `SC-005` even against unexpected legacy/fixture input.

## Decision 6: Verbatim Numeric Fidelity & `pypdf` Test Extraction
- **Decision**: Format numeric fields directly from `ConsolidatedEcrPackage` (`clash_volume_mm3`, `min_distance_mm`, `required_clearance_mm`, `risk_score`, `one_time_cost_lines[].amount_usd`, `total_one_time_cost_usd`) without rounding away decimals needed for exact matching or invoking any LLM. Verify PDF content in tests using already-installed `pypdf` (`PdfReader`) to assert `%PDF-` header, valid pages, verbatim figures, and absence of the excluded phrase!
- **Rationale**: `pypdf` is already in `backend/requirements.txt`, enabling thorough automated PDF text verification with zero extra test dependencies.
