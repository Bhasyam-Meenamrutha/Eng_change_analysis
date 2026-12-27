from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def _make_app(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        APP_ENV="dev",
        AUTH_ALLOWED_ORIGIN="http://localhost:5173",
        AUTH_SESSION_SECRET="ecrs-test-secret",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'ecrs.db').as_posix()}",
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


def test_role1_full_lifecycle_clash_fidelity_revisions_hitl_and_submit(tmp_path: Path):
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        # Unauthenticated blocked
        assert client.get("/api/ecrs").status_code == 401
        assert client.post("/api/ecrs", json={"title": "Test"}).status_code == 401

        _login(client, "design_engineer", "DesignPassword123!")

        # Bad Origin blocked
        assert (
            client.post(
                "/api/ecrs",
                json={"title": "Bad origin ECR"},
                headers={"Origin": "https://evil.example"},
            ).status_code
            == 403
        )

        # Seeded ECR is listed
        listed = client.get("/api/ecrs")
        assert listed.status_code == 200
        assert any(row["ecr_number"] == "ECR-2026-001" for row in listed.json())

        # Create a clashing Front Splitter ECR
        create_res = client.post(
            "/api/ecrs",
            json={
                "title": "Front Splitter Rear Clash Scenario",
                "description": (
                    "Extend Front Splitter (PART-FSP-003) from 45mm to 60mm for Track variant "
                    "and rear_extension_mm to 25mm. Verify clearance and torque validation."
                ),
                "part_id": "PART-FSP-003",
                "proposed_parameters": {"front_extension_mm": 60.0, "rear_extension_mm": 25.0},
            },
        )
        assert create_res.status_code == 201
        ecr = create_res.json()
        ecr_id = ecr["id"]
        assert ecr["status"] == "DRAFT"
        assert ecr["revision"] == 1

        # Cannot submit before running Role 1
        bad_submit = client.post(f"/api/ecrs/{ecr_id}/submit-to-manager", json={})
        assert bad_submit.status_code == 409

        # Run Role 1 pipeline
        run_res = client.post(f"/api/ecrs/{ecr_id}/run-role1")
        assert run_res.status_code == 200
        payload = run_res.json()
        cr_run = payload["change_request_run"]
        cad_run = payload["cad_bom_run"]
        assert cr_run["status"] == "SUCCEEDED"
        assert cad_run["status"] == "SUCCEEDED"
        assert cr_run["output_json"]["recommended_ecr_updates"]
        assert cad_run["input_snapshot_json"]
        assert payload["ecr"]["status"] == "ROLE1_READY"

        # Verbatim numeric clash fidelity check against CadService
        cad_metrics = cad_run["output_json"]["cad_metrics"]
        direct_cad = app.state.cad_service.get_analysis(cad_metrics["analysis_id"])
        assert cad_metrics["clash_volume_mm3"] == direct_cad["max_clash_volume_mm3"]
        assert cad_metrics["min_distance_mm"] == direct_cad["worst_min_distance_mm"]
        assert cad_metrics["clash_volume_mm3"] > 0
        assert cad_run["output_json"]["readiness_indicator"] == "REVISE"

        # HITL fix decision: out-of-bounds MODIFY rejected with 422
        sug_id = cad_metrics["fix_suggestions"][0]["suggestion_id"]
        bad_mod = client.post(
            f"/api/ecrs/{ecr_id}/fix-decisions",
            json={
                "analysis_id": cad_metrics["analysis_id"],
                "suggestion_id": sug_id,
                "decision": "MODIFY",
                "modified_parameters": {"rear_extension_mm": 999.0},
            },
        )
        assert bad_mod.status_code == 422

        # HITL ACCEPT records decision and re-validates geometry
        accept_res = client.post(
            f"/api/ecrs/{ecr_id}/fix-decisions",
            json={
                "analysis_id": cad_metrics["analysis_id"],
                "suggestion_id": sug_id,
                "decision": "ACCEPT",
                "comment": "Accepting verified OCCT clearance fix.",
            },
        )
        assert accept_res.status_code == 200
        assert len(accept_res.json()["fix_decisions"]) == 1
        assert accept_res.json()["fix_decisions"][0]["decision"] == "ACCEPT"

        # Upload revised ECR document (v1 -> v2) and verify immutability of v1
        rev_res = client.post(
            f"/api/ecrs/{ecr_id}/revisions",
            files={
                "file": (
                    "front_splitter_v2.md",
                    b"# Front Splitter Rev 2\nAdjusted for Track variant with 4.5mm clearance and torque validation.",
                    "text/markdown",
                )
            },
            data={"summary": "Applied verified clearance fix."},
        )
        assert rev_res.status_code == 200
        rev_ecr = rev_res.json()
        assert rev_ecr["revision"] == 2
        assert len(rev_ecr["revision_history"]) == 2
        assert rev_ecr["revision_history"][0]["revision"] == 1
        assert rev_ecr["revision_history"][1]["revision"] == 2

        # Re-run Role 1 on v2 -> risk drops and clash clears
        run2 = client.post(f"/api/ecrs/{ecr_id}/run-role1")
        assert run2.status_code == 200
        ecr_v2 = run2.json()["ecr"]
        assert ecr_v2["latest_cad_bom_run"]["output_json"]["cad_metrics"]["clash_volume_mm3"] == 0.0
        assert ecr_v2["preliminary_risk_score"] < payload["ecr"]["preliminary_risk_score"]

        # RAG Chat patch attachment increments revision immutably (v2 -> v3)
        patch_res = client.post(
            "/api/chat/ecr-patch/apply",
            json={
                "target_document_id": ecr_v2["active_document_id"],
                "ecr_id": ecr_id,
                "section": "Validation Plan",
                "before": "Pending",
                "after": "Complete Track aero wind-tunnel verification and fastener torque check.",
                "rationale": "Closes remaining validation note prior to Manager submission.",
            },
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["ecr_revision"] == 3

        # Re-run Role 1 on v3 and submit to Engineering Manager
        assert client.post(f"/api/ecrs/{ecr_id}/run-role1").status_code == 200
        sub_res = client.post(
            f"/api/ecrs/{ecr_id}/submit-to-manager",
            json={"comment": "Ready for Role 2 Supplier, Mfg, and Cost review."},
        )
        assert sub_res.status_code == 200
        final_ecr = sub_res.json()
        assert final_ecr["status"] == "SUBMITTED_TO_MANAGER"
        assert any(
            t["from_status"] == "ROLE1_READY" and t["to_status"] == "SUBMITTED_TO_MANAGER"
            for t in final_ecr["transitions"]
        )

        # Role 1 cannot modify or re-run once submitted
        assert client.post(f"/api/ecrs/{ecr_id}/run-role1").status_code == 409


def test_role1_endpoints_enforce_rbac_403_for_other_roles(tmp_path: Path):
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        _login(client, "design_engineer", "DesignPassword123!")
        ecr_id = client.post(
            "/api/ecrs",
            json={"title": "RBAC Check ECR", "part_id": "PART-RSP-002"},
        ).json()["id"]

        for username, password in (
            ("engineering_manager", "ManagerPassword123!"),
            ("chief_engineer", "ChiefPassword123!"),
        ):
            _login(client, username, password)
            # Read allowed
            assert client.get(f"/api/ecrs/{ecr_id}").status_code == 200
            # Role 1 mutations forbidden
            assert client.post("/api/ecrs", json={"title": "Unauthorized"}).status_code == 403
            assert client.post(f"/api/ecrs/{ecr_id}/run-role1").status_code == 403
            assert client.post(f"/api/ecrs/{ecr_id}/submit-to-manager", json={}).status_code == 403
            assert (
                client.post(
                    f"/api/ecrs/{ecr_id}/fix-decisions",
                    json={
                        "analysis_id": "fake",
                        "suggestion_id": "fake",
                        "decision": "REJECT",
                    },
                ).status_code
                == 403
            )
