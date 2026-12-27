# Quickstart Validation Guide: BL-011 (E2E, Security & Deployment Verification)

## Automated Verification Commands

### 1. Security, deployment contracts & full 3-role E2E suites
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\security backend\tests\e2e -v
```

### 2. Full backend regression suite
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```

### 3. Frontend full test suite, production build & dependency audit
```powershell
cd frontend; npm test -- --run; npm run build; npm audit --audit-level=high
```

### 4. Backend dependency audit check
```powershell
backend\.venv\Scripts\python.exe -m pip_audit
```
(If `pip_audit` is not installed locally, record that transparently in `docs/RELEASE_VERIFICATION.md`.)

## Live Cloud Run Release Verification
Follow the exact runnable commands in `docs/RELEASE_VERIFICATION.md` after GitLab CI/CD deploys `frontend_service_url` and `backend_service_url`.
