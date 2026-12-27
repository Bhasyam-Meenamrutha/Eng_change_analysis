import io
from pathlib import Path

from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.core.config import Settings
from app.main import create_app

EXCLUDED_PHRASE = "coordinate with relevant department owners"


def _make_app(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        APP_ENV="dev",
        AUTH_ALLOWED_ORIGIN="http://localhost:5173",
        AUTH_SESSION_SECRET="bl011-e2e-test-secret",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'e2e.db').as_posix()}",
        LOCAL_STORAGE_DIR=str(tmp_path / "storage"),
        DEV_USER_DESIGN_ENGINEER_USERNAME="design_engineer",
        DEV_USER_DESIGN_ENGINEER_PASSWORD="DesignPassword123!",
        DEV_USER_ENGINEERING_MANAGER_USERNAME="engineering_manager",
        DEV_USER_ENGINEERING_MANAGER_PASSWORD="ManagerPassword123!",
        DEV_USER_CHIEF_ENGINEER_USERNAME="chief_engineer",
        DEV_USER_CHIEF_ENGINEER_PASSWORD="ChiefPassword123!",
    )
    return create_app(settings=settings, seed_on_startup=True)


def _login(client: TestClient, username: str, password: str):
    res = client.post("/api/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200


def test_e2e01_full_three_role_multi_round_rework_and_export(tmp_path: Path):
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        # ---------- ROLE 1: DESIGN ENGINEER (v1 -> v2 -> SUBMIT) ----------
        _login(client, "design_engineer", "DesignPassword123!")

        # Ask RAG chat about BOM
        chat_res = client.post(
            "/api/chat/messages",
            json={"message": "Which suppliers and BOM items link to Front Splitter?"},
        )
        assert chat_res.status_code == 200
        assert chat_res.json().get("answer") or chat_res.json().get("assistant_message")

        # Create ECR (v1) for Front Splitter
        cr = client.post(
            "/api/ecrs",
            json={
                "title": "E2E Front Splitter Aero Extension",
                "description": (
                    "Modify Front Splitter (PART-FSP-003) extension for Track variant "
                    "while verifying Splash Shield clearance and PPAP timing."
                ),
                "part_id": "PART-FSP-003",
                "proposed_parameters": {"front_extension_mm": 50.0},
            },
        )
        assert cr.status_code == 201
        ecr_id = cr.json()["id"]

        # Run Role 1 (Change Request + CAD/BOM + preliminary risk score)
        r1 = client.post(f"/api/ecrs/{ecr_id}/run-role1")
        assert r1.status_code == 200
        r1_ecr = r1.json()["ecr"]
        assert r1_ecr["preliminary_risk_score"] is not None
        assert r1_ecr["latest_change_request_run"]["status"] == "SUCCEEDED"
        assert r1_ecr["latest_cad_bom_run"]["status"] == "SUCCEEDED"

        # Fetch CAD 3D asset (.glb) for Babylon.js viewer
        analysis_id = r1_ecr.get("active_analysis_id")
        if analysis_id:
            glb = client.get(f"/api/cad/analyses/{analysis_id}/assets/assembly.glb")
            assert glb.status_code == 200
            assert len(glb.content) > 0

        # Upload revised ECR (v2) & re-run Role 1
        rev2 = client.post(
            f"/api/ecrs/{ecr_id}/revisions",
            data={"summary": "Revised fastener torque spec for v2"},
            files={
                "file": (
                    "front_splitter_v2.md",
                    b"# ECR v2\nUpdated Front Splitter (PART-FSP-003) torque & clearance spec.\n",
                    "text/markdown",
                )
            },
        )
        assert rev2.status_code == 200
        assert rev2.json()["revision"] == 2
        assert client.post(f"/api/ecrs/{ecr_id}/run-role1").status_code == 200
        assert (
            client.post(
                f"/api/ecrs/{ecr_id}/submit-to-manager",
                json={"comment": "v2 ready for Manager review"},
            ).status_code
            == 200
        )

        # ---------- ROLE 2: MANAGER (COMMENT -> SEND BACK TO DE -> RESUBMIT -> CCB) ----------
        _login(client, "engineering_manager", "ManagerPassword123!")
        em_chat = client.post(
            "/api/chat/messages",
            json={"message": "Summarize single-source supplier risks for PART-FSP-003."},
        )
        assert em_chat.status_code == 200

        r2 = client.post(f"/api/ecrs/{ecr_id}/run-role2")
        assert r2.status_code == 200
        assert EXCLUDED_PHRASE not in str(r2.json()).lower()
        assert (
            client.post(
                f"/api/ecrs/{ecr_id}/manager-comments",
                json={"comment": "Verify mounting bracket tolerance"},
            ).status_code
            == 200
        )
        back_to_de = client.post(
            f"/api/ecrs/{ecr_id}/return-to-design-engineer",
            json={"comment": "Add bracket tolerance note"},
        )
        assert back_to_de.status_code == 200
        assert back_to_de.json()["status"] == "RETURNED_TO_DESIGN_ENGINEER"

        # DE re-submits after Manager return
        _login(client, "design_engineer", "DesignPassword123!")
        assert client.post(f"/api/ecrs/{ecr_id}/run-role1").status_code == 200
        assert (
            client.post(
                f"/api/ecrs/{ecr_id}/submit-to-manager",
                json={"comment": "Bracket tolerance confirmed"},
            ).status_code
            == 200
        )

        # Manager re-runs Role 2 & submits to CCB
        _login(client, "engineering_manager", "ManagerPassword123!")
        assert client.post(f"/api/ecrs/{ecr_id}/run-role2").status_code == 200
        assert (
            client.post(
                f"/api/ecrs/{ecr_id}/submit-to-ccb",
                json={"comment": "Manager approved for CCB"},
            ).status_code
            == 200
        )

        # ---------- ROLE 3: CCB (COMMENT -> EDIT -> SEND BACK EM -> SEND BACK DE -> v3 -> APPROVE -> EXPORT) ----------
        _login(client, "chief_engineer", "ChiefPassword123!")
        pkg = client.get(f"/api/ccb/ecrs/{ecr_id}").json()
        assert len(pkg["sections"]) == 7

        c_res = client.post(
            f"/api/ccb/ecrs/{ecr_id}/comments",
            json={"section_key": "supplier", "comment": "Initial CCB draft note"},
        )
        assert c_res.status_code == 201
        cid = c_res.json()["id"]
        c_edit = client.patch(
            f"/api/ccb/ecrs/{ecr_id}/comments/{cid}",
            json={"comment": "Edited CCB v2 review note"},
        )
        assert c_edit.status_code == 200
        assert c_edit.json()["is_edited"] is True
        assert c_edit.json()["edit_history"][0]["previous_comment"] == "Initial CCB draft note"

        # Send back to Engineering Manager
        sb_em = client.post(
            f"/api/ccb/ecrs/{ecr_id}/decision",
            json={"decision": "SEND_BACK_TO_MANAGER", "comment": "Reconfirm PPAP timing"},
        )
        assert sb_em.status_code == 200
        assert sb_em.json()["decision"]["to_status"] == "RETURNED_TO_MANAGER"

        # Manager re-runs & re-submits to CCB
        _login(client, "engineering_manager", "ManagerPassword123!")
        assert client.post(f"/api/ecrs/{ecr_id}/run-role2").status_code == 200
        assert (
            client.post(
                f"/api/ecrs/{ecr_id}/submit-to-ccb",
                json={"comment": "PPAP confirmed"},
            ).status_code
            == 200
        )

        # CCB sends back to Design Engineer
        _login(client, "chief_engineer", "ChiefPassword123!")
        sb_de = client.post(
            f"/api/ccb/ecrs/{ecr_id}/decision",
            json={"decision": "SEND_BACK_TO_DESIGN_ENGINEER", "comment": "Attach v3 summary"},
        )
        assert sb_de.status_code == 200
        assert sb_de.json()["decision"]["to_status"] == "RETURNED_TO_DESIGN_ENGINEER"

        # DE uploads v3 -> Role 1 -> Manager -> Role 2 -> CCB
        _login(client, "design_engineer", "DesignPassword123!")
        rev3 = client.post(
            f"/api/ecrs/{ecr_id}/revisions",
            data={"summary": "v3 final documentation"},
            files={
                "file": (
                    "front_splitter_v3.md",
                    b"# ECR v3\nFinal Front Splitter clearance verified.\n",
                    "text/markdown",
                )
            },
        )
        assert rev3.status_code == 200
        assert rev3.json()["revision"] == 3
        assert client.post(f"/api/ecrs/{ecr_id}/run-role1").status_code == 200
        assert client.post(f"/api/ecrs/{ecr_id}/submit-to-manager", json={"comment": "v3 ready"}).status_code == 200

        _login(client, "engineering_manager", "ManagerPassword123!")
        assert client.post(f"/api/ecrs/{ecr_id}/run-role2").status_code == 200
        assert client.post(f"/api/ecrs/{ecr_id}/submit-to-ccb", json={"comment": "v3 endorsed"}).status_code == 200

        # CCB checks v2 comment is locked (409), approves (override-aware), exports PDF & MD
        _login(client, "chief_engineer", "ChiefPassword123!")
        assert (
            client.patch(
                f"/api/ccb/ecrs/{ecr_id}/comments/{cid}",
                json={"comment": "Illegal retroactive edit"},
            ).status_code
            == 409
        )

        final_pkg = client.get(f"/api/ccb/ecrs/{ecr_id}").json()
        approve_payload = {
            "decision": "APPROVE",
            "comment": "Final E2E CCB approval granted.",
            "override_acknowledged": bool(final_pkg["requires_override"]),
        }
        approve = client.post(f"/api/ccb/ecrs/{ecr_id}/decision", json=approve_payload)
        assert approve.status_code == 200
        assert approve.json()["decision"]["to_status"] == "APPROVED"

        md = client.post(f"/api/ccb/ecrs/{ecr_id}/report?format=md")
        pdf = client.post(f"/api/ccb/ecrs/{ecr_id}/report?format=pdf")
        assert md.status_code == 200 and pdf.status_code == 200
        assert md.headers["x-report-object-key"].startswith(f"reports/{ecr_id}/v3-")
        assert pdf.headers["x-report-object-key"].startswith(f"reports/{ecr_id}/v3-")

        md_text = md.content.decode("utf-8")
        assert "Edited CCB v2 review note" in md_text
        assert "Initial CCB draft note" not in md_text
        assert EXCLUDED_PHRASE not in md_text.lower()

        pdf_reader = PdfReader(io.BytesIO(pdf.content))
        pdf_text = "\n".join(p.extract_text() or "" for p in pdf_reader.pages)
        assert "Edited CCB v2 review note" in pdf_text
        assert "Initial CCB draft note" not in pdf_text
        assert EXCLUDED_PHRASE not in pdf_text.lower()
