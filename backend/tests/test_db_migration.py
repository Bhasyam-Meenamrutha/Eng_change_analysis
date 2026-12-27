import os
import subprocess
import sys
from pathlib import Path

import pytest

from app.db.session import build_database_url, mask_database_url

BACKEND_DIR = Path(__file__).resolve().parents[1]


def test_build_database_url_from_db_vars_and_masks_password():
    env = {
        "DB_HOST": "10.30.20.10",
        "DB_PORT": "5432",
        "DB_NAME": "ford_forge",
        "DB_USER": "postgres",
        "DB_PASSWORD": "SuperSecret!@#Password",
    }
    url = build_database_url(env)
    assert url.drivername == "postgresql+psycopg"
    assert url.host == "10.30.20.10"
    assert url.port == 5432
    assert url.database == "ford_forge"
    assert url.username == "postgres"
    assert url.password == "SuperSecret!@#Password"

    masked = mask_database_url(url)
    assert "SuperSecret" not in masked
    assert "***" in masked


def test_build_database_url_supports_explicit_override():
    url = build_database_url({"DATABASE_URL": "sqlite:///./test.db"})
    assert url.drivername == "sqlite"


def test_missing_db_vars_fails_without_leaking_password():
    with pytest.raises(RuntimeError, match="DB_HOST") as exc_info:
        build_database_url(
            {"DB_NAME": "ford_forge", "DB_USER": "postgres", "DB_PASSWORD": "MyPassword999"}
        )
    assert "MyPassword999" not in str(exc_info.value)


def test_alembic_single_head_and_offline_pgvector_sql():
    env = os.environ.copy()
    env.update(
        {
            "DB_HOST": "10.30.20.10",
            "DB_PORT": "5432",
            "DB_NAME": "ford_forge",
            "DB_USER": "postgres",
            "DB_PASSWORD": "OfflineTestPassword",
        }
    )
    alembic_exe = Path(sys.executable).with_name("alembic.exe")
    cmd_base = [str(alembic_exe)] if alembic_exe.exists() else [sys.executable, "-m", "alembic"]

    heads = subprocess.run(
        [*cmd_base, "-c", "alembic.ini", "heads"],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    head_lines = [line for line in heads.stdout.splitlines() if line.strip()]
    assert len(head_lines) == 1
    assert "0005_ccb_comments_and_decisions" in head_lines[0]

    sql = subprocess.run(
        [*cmd_base, "-c", "alembic.ini", "upgrade", "heads", "--sql"],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "CREATE EXTENSION IF NOT EXISTS vector" in sql.stdout
    assert "CREATE TABLE documents" in sql.stdout
    assert "CREATE TABLE document_chunks" in sql.stdout
    assert "CREATE TABLE ecr_records" in sql.stdout
    assert "CREATE TABLE agent_runs" in sql.stdout
    assert "CREATE TABLE workflow_transitions" in sql.stdout
    assert "CREATE TABLE ccb_comments" in sql.stdout
    assert "CREATE TABLE ccb_decisions" in sql.stdout
    assert "OfflineTestPassword" not in sql.stdout
