from fastapi import Depends
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.roles import Role
from app.main import create_app
from app.routes.auth import require_roles
from app.schemas.auth import UserProfile


def _make_app_with_protected_routes():
    settings = Settings(
        _env_file=None,
        APP_ENV="dev",
        AUTH_ALLOWED_ORIGIN="http://localhost:5173",
        AUTH_SESSION_SECRET="rbac-test-secret",
        DEV_USER_DESIGN_ENGINEER_USERNAME="design_engineer",
        DEV_USER_DESIGN_ENGINEER_PASSWORD="DesignPassword123!",
        DEV_USER_ENGINEERING_MANAGER_USERNAME="engineering_manager",
        DEV_USER_ENGINEERING_MANAGER_PASSWORD="ManagerPassword123!",
        DEV_USER_CHIEF_ENGINEER_USERNAME="chief_engineer",
        DEV_USER_CHIEF_ENGINEER_PASSWORD="ChiefPassword123!",
    )
    app = create_app(settings=settings)

    @app.get("/api/test/design-only")
    def design_only(user: UserProfile = Depends(require_roles(Role.DESIGN_ENGINEER))):
        return {"ok": user.role.value}

    @app.get("/api/test/ccb-only")
    def ccb_only(user: UserProfile = Depends(require_roles(Role.CHIEF_ENGINEER))):
        return {"ok": user.role.value}

    return app


def test_unauthenticated_returns_401():
    app = _make_app_with_protected_routes()
    with TestClient(app) as client:
        assert client.get("/api/auth/me").status_code == 401
        assert client.get("/api/test/design-only").status_code == 401


def test_wrong_role_returns_403_and_allowed_role_returns_200():
    app = _make_app_with_protected_routes()
    with TestClient(app) as client:
        res = client.post(
            "/api/auth/login",
            json={"username": "design_engineer", "password": "DesignPassword123!"},
        )
        assert res.status_code == 200
        assert client.get("/api/test/design-only").status_code == 200
        assert client.get("/api/test/ccb-only").status_code == 403
