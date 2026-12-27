from app.core.config import Settings
from app.core.security import SESSION_COOKIE_NAME
from app.main import create_app
from fastapi.testclient import TestClient


def _dev_settings(**overrides) -> Settings:
    base = {
        "APP_ENV": "dev",
        "AUTH_ALLOWED_ORIGIN": "http://localhost:5173",
        "AUTH_SESSION_SECRET": "test-secret-key",
        "DEV_USER_DESIGN_ENGINEER_USERNAME": "design_engineer",
        "DEV_USER_DESIGN_ENGINEER_PASSWORD": "DesignPassword123!",
        "DEV_USER_ENGINEERING_MANAGER_USERNAME": "engineering_manager",
        "DEV_USER_ENGINEERING_MANAGER_PASSWORD": "ManagerPassword123!",
        "DEV_USER_CHIEF_ENGINEER_USERNAME": "chief_engineer",
        "DEV_USER_CHIEF_ENGINEER_PASSWORD": "ChiefPassword123!",
    }
    base.update(overrides)
    return Settings(_env_file=None, **base)


def test_health_exposes_dev_hints_without_passwords():
    app = create_app(settings=_dev_settings())
    with TestClient(app) as client:
        res = client.get("/api/health")
        assert res.status_code == 200
        body = res.json()
        assert body["app_env"] == "dev"
        assert body["auth_provider"] == "env_dev"
        assert len(body["dev_role_hints"]) == 3
        serialized = res.text
        assert "DesignPassword123!" not in serialized
        assert "ManagerPassword123!" not in serialized
        assert "ChiefPassword123!" not in serialized


def test_login_me_and_logout_all_three_roles():
    app = create_app(settings=_dev_settings())
    expected = [
        ("design_engineer", "DesignPassword123!", "/design-engineer/dashboard"),
        ("engineering_manager", "ManagerPassword123!", "/manager/dashboard"),
        ("chief_engineer", "ChiefPassword123!", "/ccb/dashboard"),
    ]
    with TestClient(app) as client:
        for username, password, route in expected:
            res = client.post(
                "/api/auth/login",
                json={"username": username, "password": password},
                headers={"Origin": "http://localhost:5173"},
            )
            assert res.status_code == 200
            assert SESSION_COOKIE_NAME in res.cookies
            data = res.json()
            assert data["user"]["username"] == username
            assert data["user"]["landing_route"] == route

            me = client.get("/api/auth/me")
            assert me.status_code == 200
            assert me.json()["user"]["username"] == username

            logout = client.post(
                "/api/auth/logout", headers={"Origin": "http://localhost:5173"}
            )
            assert logout.status_code == 200

            after = client.get("/api/auth/me")
            assert after.status_code == 401


def test_invalid_login_is_generic_and_throttles_after_five_failures():
    app = create_app(settings=_dev_settings())
    with TestClient(app) as client:
        unknown = client.post(
            "/api/auth/login",
            json={"username": "no_such_user", "password": "wrong"},
        )
        wrong_pw = client.post(
            "/api/auth/login",
            json={"username": "design_engineer", "password": "wrong"},
        )
        assert unknown.status_code == 401
        assert wrong_pw.status_code == 401
        assert unknown.json()["detail"] == wrong_pw.json()["detail"]

        # 4 more failures for design_engineer -> 5 total triggers 60s cooldown
        for _ in range(4):
            res = client.post(
                "/api/auth/login",
                json={"username": "design_engineer", "password": "wrong"},
            )
            assert res.status_code == 401

        blocked = client.post(
            "/api/auth/login",
            json={"username": "design_engineer", "password": "DesignPassword123!"},
        )
        assert blocked.status_code == 429


def test_origin_csrf_blocks_mismatched_origin():
    app = create_app(settings=_dev_settings())
    with TestClient(app) as client:
        res = client.post(
            "/api/auth/login",
            json={"username": "design_engineer", "password": "DesignPassword123!"},
            headers={"Origin": "https://evil.example"},
        )
        assert res.status_code == 403
