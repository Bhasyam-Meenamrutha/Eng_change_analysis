# Quickstart: Verifying BL-007 Locally

## 1. Backend Environment & Tests

```powershell
cd backend
uv venv .venv
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt
.venv\Scripts\pytest.exe tests/test_workflow_state_machine.py tests/test_role1_agents.py tests/test_ecrs_api.py
```

## 2. Run Alembic Migrations

```powershell
cd backend
.venv\Scripts\alembic.exe upgrade heads
```

## 3. Run Frontend Build

```powershell
cd frontend
npm install
npm run build
```

## 4. End-to-End Smoke Flow (`APP_ENV=dev`)

1. Sign in as `design_engineer` on `/login`.
2. Land on `/design-engineer/dashboard` and confirm live ECR rows appear (including seeded `ECR-2026-001`).
3. Create a new ECR (or open `ECR-2026-001`) by clicking a row to open `/design-engineer/ecrs/:id`.
4. Click **Run Role 1 Analysis** → inspect tabbed **Change Request** report (`recommended_ecr_updates[]`, missing flags, scope badge) and **CAD/BOM** report (`preliminary_risk_score`, breakdown, verbatim OpenCASCADE clash metrics, affected BOM rows).
5. Preview and record a HITL fix decision (**Accept**, **Modify**, or **Reject**) inside the embedded Babylon.js 3D car model / fix table.
6. Upload a revised ECR file (**Re-upload Revised ECR**) and verify revision increments (`v1 -> v2`) with history preserved.
7. Re-run Role 1 Analysis and confirm updated score and metrics.
8. Click **Submit to Engineering Manager** and confirm transition to `SUBMITTED_TO_MANAGER` with audit entry.
