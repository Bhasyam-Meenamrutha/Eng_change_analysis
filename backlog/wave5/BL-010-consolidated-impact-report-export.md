# BL-010: Consolidated Impact Report Export (`reports/`)

| Field | Value |
|---|---|
| **Number** | BL-010 |
| **Title** | Consolidated Impact Report Export (`reports/`) |
| **Type** | feature |
| **Domain** | Reporting |
| **Wave** | 5 |
| **Depends On** | BL-009 |

## Description

Generates deterministic, executive-ready consolidated ECR Impact Reports in **PDF** and **Markdown** formats containing all 5 agent findings, exact B-Rep clash & automated fix summary, cost/risk breakdown, **updated CCB review comments**, and full decision/routing history. Saves versioned report artifacts under the existing GCS managed folder `reports/` (`infra/product_storage.tf`) via the `BL-003` storage adapter.

## User Story

As a Chief Engineer or Engineering Manager, I want to export a versioned PDF or Markdown consolidated impact report for any reviewed ECR so that decision evidence can be archived and shared outside the UI.

## Acceptance Criteria

- Given an ECR with consolidated outputs (`BL-009`), when calling `POST /api/ccb/ecrs/{id}/report?format=pdf|md`, then a versioned file is generated and stored at `reports/<ecr_id>/v<rev>-<timestamp>.<ext>` (never overwriting prior versions).
- Given the generated report, when inspected, then it includes cover metadata, executive summary, `HOLD`/`PROCEED` recommendation, all 5 agent sections with citations, clash/fix metrics matching `BL-005` verbatim, cost totals matching `BL-008` verbatim, edited CCB comments with timestamps, and workflow audit trail.
- Given the Manufacturing section of the report, when scanned, then *"Coordinate with relevant department owners."* does **not** appear.
- Given a user clicks **Export PDF** or **Export Markdown** from the CCB view, when downloaded via `GET /api/ccb/ecrs/{id}/report/latest?format=pdf|md`, then proper MIME types (`application/pdf` / `text/markdown`) and safe `Content-Disposition` headers are returned.

## Definition of Done

- [ ] BE: Deterministic Markdown + PDF generator (e.g., ReportLab / WeasyPrint), storage persistence under `reports/` (`LocalDiskStorage` in `dev`, `GCSStorage` in `development`), and export/download endpoints.
- [ ] FE: Export PDF / Export Markdown buttons wired in `ChiefEngineerDashboard` (and read-only download for approved/historical records).
- [ ] Tests: PDF binary header/non-empty validation, Markdown section completeness, `reports/` path check, version non-overwrite check, and negative phrase assertion.

## Out of Scope

- Email distribution of exported reports (Future Scope).

## Open Questions / Assumptions

- Use a pure-Python PDF library (e.g., ReportLab) or confirm OS font/system deps in `backend/Dockerfile` if using HTML-to-PDF.

## Additional Notes

- Persists cleanly into the Terraform-managed `reports/` folder defined in `infra/product_storage.tf`.

## Technical Requirements

**Frontend:** Export actions in `CcbDocumentView` / `ChiefEngineerDashboard`.

**Backend:** `backend/app/services/report_generator.py`, extends `backend/app/routes/ccb.py`.

**Infra:** `infra/product_storage.tf` (`reports/` managed folder).

## Isolation Notes

Read-only consumer of `BL-009` consolidated package and writer solely to the `reports/` prefix.
