import json

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import hash_password
from app.main import create_app
from app.services.account_provider import (
    SecretManagerAccountProvider,
    parse_accounts_secret_payload,
)


def test_invalid_app_env_rejected():
    with pytest.raises(Exception):
        Settings(_env_file=None, APP_ENV="staging")


def test_development_requires_secret_version_and_origin():
    with pytest.raises(ValueError, match="AUTH_ACCOUNT_SECRET_VERSION"):
        Settings(
            _env_file=None,
            APP_ENV="development",
            AUTH_SESSION_SECRET="prod-secret",
            AUTH_ALLOWED_ORIGIN="https://app.example.com",
            AUTH_ACCOUNT_SECRET_VERSION="",
        )

    with pytest.raises(ValueError, match="AUTH_ALLOWED_ORIGIN"):
        Settings(
            _env_file=None,
            APP_ENV="development",
            AUTH_SESSION_SECRET="prod-secret",
            AUTH_ALLOWED_ORIGIN="",
            AUTH_ACCOUNT_SECRET_VERSION="projects/p/secrets/tarun-accounts/versions/latest",
            GCS_BUCKET="my-product-bucket",
            DATABASE_URL="sqlite:///:memory:",
        )

    with pytest.raises(ValueError, match="GCS_BUCKET"):
        Settings(
            _env_file=None,
            APP_ENV="development",
            AUTH_SESSION_SECRET="prod-secret",
            AUTH_ALLOWED_ORIGIN="https://app.example.com",
            AUTH_ACCOUNT_SECRET_VERSION="projects/p/secrets/tarun-accounts/versions/latest",
            GCS_BUCKET="",
            DATABASE_URL="sqlite:///:memory:",
        )

    with pytest.raises(ValueError, match="DB_HOST"):
        Settings(
            _env_file=None,
            APP_ENV="development",
            AUTH_SESSION_SECRET="prod-secret",
            AUTH_ALLOWED_ORIGIN="https://app.example.com",
            AUTH_ACCOUNT_SECRET_VERSION="projects/p/secrets/tarun-accounts/versions/latest",
            GCS_BUCKET="my-product-bucket",
        )


def test_development_ignores_dev_env_users_and_requires_origin_header():
    secret_payload = json.dumps(
        {
            "accounts": [
                {
                    "username": "cloud_manager",
                    "password_hash": hash_password("CloudPass!99"),
                    "role": "engineering_manager",
                }
            ]
        }
    )
    settings = Settings(
        _env_file=None,
        APP_ENV="development",
        AUTH_SESSION_SECRET="prod-secret",
        AUTH_ALLOWED_ORIGIN="https://app.example.com",
        AUTH_ACCOUNT_SECRET_VERSION="projects/p/secrets/tarun-accounts/versions/latest",
        GCS_BUCKET="my-product-bucket",
        DATABASE_URL="sqlite:///:memory:",
        DEV_USER_DESIGN_ENGINEER_USERNAME="design_engineer",
        DEV_USER_DESIGN_ENGINEER_PASSWORD="DesignPassword123!",
    )
    app = create_app(settings=settings, secret_fetcher=lambda: secret_payload, seed_on_startup=False)
    with TestClient(app) as client:
        # Health exposes zero dev hints in development mode
        health = client.get("/api/health").json()
        assert health["app_env"] == "development"
        assert health["auth_provider"] == "secret_manager"
        assert health["dev_role_hints"] == []

        # Missing Origin header rejected in development mode
        missing_origin = client.post(
            "/api/auth/login",
            json={"username": "cloud_manager", "password": "CloudPass!99"},
        )
        assert missing_origin.status_code == 403

        # Local DEV_USER_* ignored even with valid Origin
        dev_fallback = client.post(
            "/api/auth/login",
            json={"username": "design_engineer", "password": "DesignPassword123!"},
            headers={"Origin": "https://app.example.com"},
        )
        assert dev_fallback.status_code == 401

        # Cloud secret account succeeds with exact Origin
        ok = client.post(
            "/api/auth/login",
            json={"username": "cloud_manager", "password": "CloudPass!99"},
            headers={"Origin": "https://app.example.com"},
        )
        assert ok.status_code == 200
        assert ok.json()["user"]["role"] == "engineering_manager"


def test_secret_payload_rejects_invalid_role_and_non_argon2id():
    bad_role = json.dumps(
        {
            "accounts": [
                {
                    "username": "u1",
                    "password_hash": hash_password("pw"),
                    "role": "super_admin",
                }
            ]
        }
    )
    with pytest.raises(RuntimeError, match="unsupported role"):
        parse_accounts_secret_payload(bad_role)

    bad_hash = json.dumps(
        {"accounts": [{"username": "u1", "password_hash": "plaintext", "role": "design_engineer"}]}
    )
    with pytest.raises(RuntimeError, match="Argon2id"):
        parse_accounts_secret_payload(bad_hash)


def test_secret_manager_provider_caches_reads():
    calls = {"count": 0}
    payload = json.dumps(
        {
            "accounts": [
                {
                    "username": "chief_engineer",
                    "password_hash": hash_password("ChiefCloud!1"),
                    "role": "chief_engineer",
                }
            ]
        }
    )

    def fetcher():
        calls["count"] += 1
        return payload

    provider = SecretManagerAccountProvider(
        secret_version="projects/p/secrets/tarun-accounts/versions/latest",
        cache_ttl_seconds=300,
        fetcher=fetcher,
    )
    provider.warm_up()
    assert provider.get_account("chief_engineer") is not None
    assert provider.get_account("chief_engineer") is not None
    assert calls["count"] == 1
