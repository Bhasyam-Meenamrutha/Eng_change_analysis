# Specification Quality Checklist: BL-005 CAD Engine

- [x] All 6 in-scope parts explicitly bounded (`PART-AID-001`–`PART-SSK-006`)
- [x] Real OpenCASCADE/CadQuery kernel specified + honest `engine_backend`/`verified_by_occt` provenance
- [x] `verify-cad-engine` build context `.` = `cad_engine/` & `_RUN_REPRO_CHECK` matched verbatim
- [x] Zero LLM math in clash, heatmap, or fix suggestion
- [x] All 5 FastAPI endpoints + error codes (`401`, `403`, `400`/`404`, `422`) specified
- [x] No `[NEEDS CLARIFICATION]` markers remain
