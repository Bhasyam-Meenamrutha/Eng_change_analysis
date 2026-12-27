from pathlib import Path
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.models.document import Document
from app.services.bigquery_audit import BigQueryChatAuditLogger, build_chat_audit_row


def _make_rag_app(tmp_path: Path, audit_logger=None):
    settings = Settings(
        _env_file=None,
        APP_ENV="dev",
        AUTH_ALLOWED_ORIGIN="http://localhost:5173",
        AUTH_SESSION_SECRET="rag-test-secret",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'rag.db').as_posix()}",
        LOCAL_STORAGE_DIR=str(tmp_path / "storage"),
        DEV_USER_DESIGN_ENGINEER_USERNAME="design_engineer",
        DEV_USER_DESIGN_ENGINEER_PASSWORD="DesignPassword123!",
        DEV_USER_ENGINEERING_MANAGER_USERNAME="engineering_manager",
        DEV_USER_ENGINEERING_MANAGER_PASSWORD="ManagerPassword123!",
        DEV_USER_CHIEF_ENGINEER_USERNAME="chief_engineer",
        DEV_USER_CHIEF_ENGINEER_PASSWORD="ChiefPassword123!",
    )
    return create_app(
        settings=settings,
        seed_on_startup=True,
        chat_audit_logger=audit_logger,
    )


def _login(client: TestClient, username: str, password: str):
    assert (
        client.post(
            "/api/auth/login",
            json={"username": username, "password": password},
        ).status_code
        == 200
    )


def test_bom_qa_citations_and_owner_only_history(tmp_path: Path):
    app = _make_rag_app(tmp_path)
    with TestClient(app) as client:
        _login(client, "design_engineer", "DesignPassword123!")

        res = client.post(
            "/api/chat/messages",
            json={
                "message": "Which Tier 1 and Tier 2 suppliers supply Front Splitter?",
                "mode": "ask",
            },
        )
        assert res.status_code == 200
        body = res.json()
        assert "Vortex" in body["answer"] or "Front Splitter" in body["answer"]
        assert len(body["citations"]) >= 1
        conv_id = body["conversation_id"]

        # Owner can read conversation
        assert client.get(f"/api/chat/conversations/{conv_id}").status_code == 200

        # Another role cannot read caller's conversation
        _login(client, "engineering_manager", "ManagerPassword123!")
        assert client.get(f"/api/chat/conversations/{conv_id}").status_code == 403

        # Empty message rejected
        assert (
            client.post("/api/chat/messages", json={"message": "   "}).status_code == 422
        )


def test_role_acl_blocks_restricted_document_leakage(tmp_path: Path):
    app = _make_rag_app(tmp_path)
    with TestClient(app) as client:
        _login(client, "chief_engineer", "ChiefPassword123!")
        up = client.post(
            "/api/documents/upload",
            data={"folder_prefix": "knowledge", "part_tags": "ALL"},
            files={
                "file": (
                    "ccb_secret.md",
                    b"Project Zephyr confidential executive reserve margin is 999888 dollars.",
                    "text/markdown",
                )
            },
        )
        assert up.status_code == 201
        doc_id = up.json()["document"]["id"]

        # Restrict strictly to chief_engineer
        with app.state.db_session_factory() as db:
            doc = db.get(Document, doc_id)
            doc.allowed_roles = ["chief_engineer"]
            db.commit()

        # chief_engineer sees the restricted content
        ccb_chat = client.post(
            "/api/chat/messages",
            json={"message": "What is the Zephyr executive reserve margin?"},
        )
        assert "999888" in ccb_chat.json()["answer"]

        # design_engineer MUST NOT see any chunk from ccb_secret.md
        _login(client, "design_engineer", "DesignPassword123!")
        de_chat = client.post(
            "/api/chat/messages",
            json={"message": "What is the Zephyr executive reserve margin?"},
        )
        assert "999888" not in de_chat.json()["answer"]
        assert all(c["filename"] != "ccb_secret.md" for c in de_chat.json()["citations"])


def test_ecr_assist_diff_and_patch_apply_rbac(tmp_path: Path):
    app = _make_rag_app(tmp_path)
    with TestClient(app) as client:
        _login(client, "design_engineer", "DesignPassword123!")
        res = client.post(
            "/api/chat/messages",
            json={
                "message": "Change Front Splitter extension from 45mm to 60mm",
                "mode": "ecr_assist",
                "active_ecr_doc_id": "seed-ecr-001",
            },
        )
        assert res.status_code == 200
        patch = res.json()["suggested_ecr_patch"]
        assert patch is not None
        assert patch["before"] == "45mm"
        assert patch["after"] == "60mm"

        # Non-design_engineer MUST receive 403 on apply
        _login(client, "engineering_manager", "ManagerPassword123!")
        assert (
            client.post(
                "/api/chat/ecr-patch/apply",
                json={
                    "target_document_id": "seed-ecr-001",
                    "section": patch["section"],
                    "before": patch["before"],
                    "after": patch["after"],
                    "rationale": patch["rationale"],
                },
            ).status_code
            == 403
        )

        # design_engineer applies patch -> creates v2 and re-indexes
        _login(client, "design_engineer", "DesignPassword123!")
        applied = client.post(
            "/api/chat/ecr-patch/apply",
            json={
                "target_document_id": "seed-ecr-001",
                "section": patch["section"],
                "before": patch["before"],
                "after": patch["after"],
                "rationale": patch["rationale"],
            },
        )
        assert applied.status_code == 200
        assert applied.json()["version"] == 2
        assert applied.json()["indexed_chunks"] >= 1


def test_bigquery_audit_schema_and_failure_resilience():
    row = build_chat_audit_row(
        username="design_engineer",
        question="Hi",
        answer="Hello",
        conversation_id="c1",
        session_id="s1",
    )
    assert set(row.keys()) == {
        "created_at",
        "username",
        "question",
        "answer",
        "conversation_id",
        "session_id",
    }

    failing_client = MagicMock()
    failing_client.insert_rows_json.side_effect = RuntimeError("BQ unavailable")
    logger = BigQueryChatAuditLogger("proj.tarun_chat.messages", client=failing_client)
    # Must NOT raise into request handler
    logger.log_turn("u", "q", "a", "c1", "s1")
    failing_client.insert_rows_json.assert_called_once()
