# Quickstart: Role 2 Pipeline Verification (BL-008)

## Local Backend Tests

```powershell
cd Eng_change_analysis\backend
pytest
```

Key test suites:
- `tests/test_role2_agents.py` — multi-tier & single-source supplier evals, excluded-phrase negative assertion, deterministic cost arithmetic & forced-`HOLD` rules, rollback on failure.
- `tests/test_role2_api.py` — `/run-role2`, `/manager-comments`, `/return-to-design-engineer` (`422` empty comment), `/submit-to-ccb`, RBAC `403`, Origin `403`, and rework re-run (`RETURNED_TO_MANAGER -> ROLE2_READY -> SUBMITTED_TO_CCB`).

## Frontend Build

```powershell
cd Eng_change_analysis\frontend
npm run build
```

## Manual Walkthrough

1. Sign in as `design_engineer`, open `ECR-2026-001`, run Role 1, submit to Engineering Manager.
2. Sign in as `engineering_manager`, land on `/manager/dashboard`, click `ECR-2026-001` to open `/manager/ecrs/:id`.
3. Click **Run Role 2 Agents**, inspect **Supplier** (Tier 1 / Tier 2 & single-source alerts), **Manufacturing**, and **Cost & Risk** (`HOLD`/`PROCEED` badge & risk breakdown), plus the read-only 3D car model.
4. Add a Manager comment, test **Send Back to Design Engineer** or **Approve & Submit to Chief Engineer / CCB**.
