from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.roles import Role
from app.main import create_app
from app.models.ecr_workflow import EcrRecord
from app.services.workflow_service import EcrStatus, transition_ecr


def _make_app(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        APP_ENV="dev",
        AUTH_ALLOWED_ORIGIN="http://localhost:5173",
        AUTH_SESSION_SECRET="role2-api-test-secret",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'role2_api.db').as_posix()}",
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
    res = client.post(
        "/api/auth/login",
        json={"username": username, "password": password},
    )
    assert res.status_code == 200


def _create_and_submit_to_manager(client: TestClient) -> str:
    _login(client, "design_engineer", "DesignPassword123!")
    create_res = client.post(
        "/api/ecrs",
        json={
            "title": "Front Splitter Manager Review Flow",
            "description": (
                "Extend Front Splitter (PART-FSP-003) from 45mm to 60mm for Track variant "
                "with 4.5mm clearance and torque validation."
            ),
            "part_id": "PART-FSP-003",
            "proposed_parameters": {"front_extension_mm": 60.0},
        },
    )
    assert create_res.status_code == 201
    ecr_id = create_res.json()["id"]
    assert client.post(f"/api/ecrs/{ecr_id}/run-role1").status_code == 200
    sub_res = client.post(f"/api/ecrs/{ecr_id}/submit-to-manager", json={"comment": "Ready for Role 2"})
    assert sub_res.status_code == 200
    assert sub_res.json()["status"] == "SUBMITTED_TO_MANAGER"
    assert sub_res.json()["assigned_role"] == "engineering_manager"
    return ecr_id


def test_role2_rbac_and_origin_enforcement(tmp_path: Path):
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        # Unauthenticated blocked
        assert client.post("/api/ecrs/any/run-role2").status_code == 401
        assert client.post("/api/ecrs/any/manager-comments", json={"comment": "hi"}).status_code == 401
        assert client.post("/api/ecrs/any/return-to-design-engineer", json={"comment": "hi"}).status_code == 401
        assert client.post("/api/ecrs/any/submit-to-ccb", json={}).status_code == 401

        ecr_id = _create_and_submit_to_manager(client)

        # Design engineer forbidden from all Role 2 endpoints
        for endpoint, body in [
            (f"/api/ecrs/{ecr_id}/run-role2", None),
            (f"/api/ecrs/{ecr_id}/manager-comments", {"comment": "nope"}),
            (f"/api/ecrs/{ecr_id}/return-to-design-engineer", {"comment": "nope"}),
            (f"/api/ecrs/{ecr_id}/submit-to-ccb", {"comment": "nope"}),
        ]:
            res = client.post(endpoint, json=body) if body is not None else client.post(endpoint)
            assert res.status_code == 403, f"Expected 403 for {endpoint}, got {res.status_code}"

        # Chief engineer also forbidden from Role 2 endpoints
        _login(client, "chief_engineer", "ChiefPassword123!")
        assert client.post(f"/api/ecrs/{ecr_id}/run-role2").status_code == 403
        assert client.post(f"/api/ecrs/{ecr_id}/submit-to-ccb", json={}).status_code == 403

        # Bad Origin blocked even for engineering_manager
        _login(client, "engineering_manager", "ManagerPassword123!")
        assert (
            client.post(
                f"/api/ecrs/{ecr_id}/run-role2",
                headers={"Origin": "https://evil.example"},
            ).status_code
            == 403
        )


def test_role2_full_pipeline_comments_send_back_and_rework_to_ccb(tmp_path: Path):
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        ecr_id = _create_and_submit_to_manager(client)

        _login(client, "engineering_manager", "ManagerPassword123!")

        # Cannot submit to CCB before Role 2 runs
        assert client.post(f"/api/ecrs/{ecr_id}/submit-to-ccb", json={}).status_code == 409

        # Run Role 2 pipeline
        run2 = client.post(f"/api/ecrs/{ecr_id}/run-role2")
        assert run2.status_code == 200
        payload = run2.json()
        assert payload["supplier_run"]["status"] == "SUCCEEDED"
        assert payload["manufacturing_run"]["status"] == "SUCCEEDED"
        assert payload["cost_risk_run"]["status"] == "SUCCEEDED"
        ecr = payload["ecr"]
        assert ecr["status"] == "ROLE2_READY"
        assert ecr["role2_risk_score"] is not None
        assert ecr["role2_recommendation"] in {"HOLD", "PROCEED"}

        # Verify exact Python sum on cost output
        cost_out = payload["cost_risk_run"]["output_json"]
        line_sum = round(sum(float(x["amount_usd"]) for x in cost_out["one_time_cost_lines"]), 2)
        assert cost_out["total_one_time_cost_usd"] == line_sum

        # Empty / whitespace comment rejected with 422
        assert client.post(f"/api/ecrs/{ecr_id}/manager-comments", json={"comment": "   "}).status_code == 422
        assert (
            client.post(f"/api/ecrs/{ecr_id}/return-to-design-engineer", json={"comment": "   "}).status_code
            == 422
        )

        # Valid standalone comment persisted
        cmt_res = client.post(
            f"/api/ecrs/{ecr_id}/manager-comments",
            json={"comment": "Check single-source resin stock buffer before freeze."},
        )
        assert cmt_res.status_code == 200
        assert any(
            "single-source resin" in c["comment"] for c in cmt_res.json()["manager_comments"]
        )

        # Send Back to Design Engineer
        ret_res = client.post(
            f"/api/ecrs/{ecr_id}/return-to-design-engineer",
            json={"comment": "Please tighten tolerance spec and confirm fastener torque."},
        )
        assert ret_res.status_code == 200
        ret_ecr = ret_res.json()
        assert ret_ecr["status"] == "RETURNED_TO_DESIGN_ENGINEER"
        assert ret_ecr["assigned_role"] == "design_engineer"
        assert ret_ecr["last_return_comment"]["comment"] == "Please tighten tolerance spec and confirm fastener torque."

        # Design Engineer sees return comment, re-runs Role 1, and re-submits
        _login(client, "design_engineer", "DesignPassword123!")
        de_view = client.get(f"/api/ecrs/{ecr_id}").json()
        assert de_view["last_return_comment"]["actor_role"] == "engineering_manager"
        assert client.post(f"/api/ecrs/{ecr_id}/run-role1").status_code == 200
        assert client.post(f"/api/ecrs/{ecr_id}/submit-to-manager", json={"comment": "Updated spec"}).status_code == 200

        # Manager runs Role 2 and submits to CCB
        _login(client, "engineering_manager", "ManagerPassword123!")
        assert client.post(f"/api/ecrs/{ecr_id}/run-role2").status_code == 200
        ccb_res = client.post(
            f"/api/ecrs/{ecr_id}/submit-to-ccb",
            json={"comment": "Endorsed for Chief Engineer / CCB review."},
        )
        assert ccb_res.status_code == 200
        assert ccb_res.json()["status"] == "SUBMITTED_TO_CCB"
        assert ccb_res.json()["assigned_role"] == "chief_engineer"

        # Simulate CCB returning to Manager and verify rework re-run loop
        with app.state.db_session_factory() as db:
            db_ecr = db.get(EcrRecord, ecr_id)
            transition_ecr(
                db=db,
                ecr=db_ecr,
                to_status=EcrStatus.RETURNED_TO_MANAGER.value,
                actor_username="chief_engineer",
                actor_role=Role.CHIEF_ENGINEER.value,
                comment="Re-verify PPAP timeline for Tier 2 resin supplier.",
            )
            db.commit()

        rework_run = client.post(f"/api/ecrs/{ecr_id}/run-role2")
        assert rework_run.status_code == 200
        assert rework_run.json()["ecr"]["status"] == "ROLE2_READY"

        rework_ccb = client.post(f"/api/ecrs/{ecr_id}/submit-to-ccb", json={"comment": "Re-submitted after CCB feedback."})
        assert rework_ccb.status_code == 200
        assert rework_ccb.json()["status"] == "SUBMITTED_TO_CCB"
