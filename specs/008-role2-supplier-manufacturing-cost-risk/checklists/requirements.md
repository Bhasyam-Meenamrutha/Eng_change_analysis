# Requirements Checklist — BL-008 Role 2 Pipeline

- [x] Reuses `ecr_records`, `agent_runs`, and `workflow_transitions` without breaking migrations.
- [x] Supplier Agent separates Tier 1 and Tier 2 suppliers, highlights single-source dependencies, reports lead times & PPAP timelines, and lists unknowns in `data_gaps[]`.
- [x] Manufacturing Agent excludes `"Coordinate with relevant department owners"` everywhere (prompts, schemas, outputs, fixtures, UI).
- [x] Cost & Risk Agent computes exact Python cost sum (`total_one_time_cost_usd`), weighted risk score (`0–100`), and forced-`HOLD` when `clash_volume_mm3 > 0` OR `risk_score >= 70`.
- [x] Manager comments endpoint rejects empty/whitespace comments with `422`.
- [x] Send Back to Design Engineer requires non-empty comment (`422` if empty), transitions to `RETURNED_TO_DESIGN_ENGINEER`, sets `assigned_role = design_engineer`, and surfaces prominently on Role 1 UI.
- [x] Submit to CCB transitions `ROLE2_READY -> SUBMITTED_TO_CCB` and sets `assigned_role = chief_engineer`.
- [x] RBAC `403` and Origin `403` enforced on all Role 2 mutations.
- [x] Dedicated `/manager/dashboard` and `/manager/ecrs/:id` with read-only Babylon.js car 3D model, 3 styled AntD tabs, Manager Comment Box, Send Back button, and Submit to CCB CTA.
- [x] Rework re-run (`RETURNED_TO_MANAGER -> ROLE2_READY -> SUBMITTED_TO_CCB`) verified by automated test.
