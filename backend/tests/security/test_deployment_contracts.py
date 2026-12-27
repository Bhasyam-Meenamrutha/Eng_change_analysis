from pathlib import Path

from app.services.bigquery_audit import build_chat_audit_row

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_dep01_cloud_run_and_ci_contracts():
    cloud_run_tf = (REPO_ROOT / "infra" / "cloud_run.tf").read_text(encoding="utf-8")
    assert 'value = "development"' in cloud_run_tf
    assert "container_port = 8080" in cloud_run_tf
    assert "google_secret_manager_secret.session.secret_id" in cloud_run_tf
    assert 'value = "dev"' not in cloud_run_tf

    root_cb = (REPO_ROOT / "cloudbuild.yaml").read_text(encoding="utf-8")
    assert "_BACKEND_IMAGE" in root_cb
    assert "_FRONTEND_IMAGE" in root_cb

    cad_cb = (REPO_ROOT / "cad_engine" / "cloudbuild.yaml").read_text(encoding="utf-8")
    assert "_RUN_REPRO_CHECK" in cad_cb

    be_df = (REPO_ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
    assert "EXPOSE 8080" in be_df
    assert "--port" in be_df and "8080" in be_df

    fe_df = (REPO_ROOT / "frontend" / "Dockerfile").read_text(encoding="utf-8")
    assert "EXPOSE 8080" in fe_df
    assert "BACKEND_ORIGIN" in fe_df


def test_dep01_bigquery_chat_audit_6_column_schema():
    row = build_chat_audit_row(
        username="design_engineer",
        question="What is the Front Splitter part ID?",
        answer="PART-FSP-003.",
        conversation_id="conv-1",
        session_id="sess-1",
    )
    assert list(row.keys()) == [
        "created_at",
        "username",
        "question",
        "answer",
        "conversation_id",
        "session_id",
    ]


def test_dep01_gitignore_protects_secrets_and_state():
    gi = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    for token in [".env", "tfstate", "tfvars"]:
        assert token in gi, f"Expected '{token}' protection pattern in .gitignore"
