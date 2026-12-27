from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.models.ecr_workflow import AgentRun, EcrRecord
from app.services.workflow_service import EcrStatus

EXCLUDED_PHRASE = "coordinate with relevant department owners"


def _make_app(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        APP_ENV="dev",
        AUTH_ALLOWED_ORIGIN="http://localhost:5173",
        AUTH_SESSION_SECRET="ccb-api-test-secret",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'ccb_api.db').as_posix()}",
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


def _create_full_ccb_ecr(
    client: TestClient,
    title: str = "Front Splitter CCB Review",
    proposed_parameters=None,
) -> str:
    params = proposed_parameters if proposed_parameters is not None else {"front_extension_mm": 48.0}
    _login(client, "design_engineer", "DesignPassword123!")
    create_res = client.post(
        "/api/ecrs",
        json={
            "title": title,
            "description": (
                "Update Front Splitter (PART-FSP-003) geometry for Track aero package "
                "with verified fastener clearance and PPAP documentation."
            ),
            "part_id": "PART-FSP-003",
            "proposed_parameters": params,
        },
    )
    assert create_res.status_code == 201
    ecr_id = create_res.json()["id"]
    assert client.post(f"/api/ecrs/{ecr_id}/run-role1").status_code == 200
    assert (
        client.post(
            f"/api/ecrs/{ecr_id}/submit-to-manager",
            json={"comment": "Submitting to Manager"},
        ).status_code
        == 200
    )

    _login(client, "engineering_manager", "ManagerPassword123!")
    assert client.post(f"/api/ecrs/{ecr_id}/run-role2").status_code == 200
    assert (
        client.post(
            f"/api/ecrs/{ecr_id}/submit-to-ccb",
            json={"comment": "Ready for CCB approval"},
        ).status_code
        == 200
    )
    return ecr_id


def test_ccb_rbac_and_origin_enforcement(tmp_path: Path):
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        # Unauthenticated -> 401
        assert client.get("/api/ccb/queue").status_code == 401
        assert client.get("/api/ccb/ecrs/any").status_code == 401
        assert client.post("/api/ccb/ecrs/any/comments", json={"comment": "hi"}).status_code == 401
        assert client.patch("/api/ccb/ecrs/any/comments/c1", json={"comment": "hi"}).status_code == 401
        assert client.post("/api/ccb/ecrs/any/decision", json={"decision": "APPROVE"}).status_code == 401

        ecr_id = _create_full_ccb_ecr(client)

        # Engineering Manager -> 403 on all /api/ccb/*
        assert client.get("/api/ccb/queue").status_code == 403
        assert client.get(f"/api/ccb/ecrs/{ecr_id}").status_code == 403
        assert (
            client.post(f"/api/ccb/ecrs/{ecr_id}/comments", json={"comment": "nope"}).status_code
            == 403
        )
        assert (
            client.post(f"/api/ccb/ecrs/{ecr_id}/decision", json={"decision": "APPROVE"}).status_code
            == 403
        )

        # Design Engineer -> 403 on all /api/ccb/*
        _login(client, "design_engineer", "DesignPassword123!")
        assert client.get("/api/ccb/queue").status_code == 403
        assert client.get(f"/api/ccb/ecrs/{ecr_id}").status_code == 403
        assert (
            client.post(f"/api/ccb/ecrs/{ecr_id}/comments", json={"comment": "nope"}).status_code
            == 403
        )
        assert (
            client.post(f"/api/ccb/ecrs/{ecr_id}/decision", json={"decision": "APPROVE"}).status_code
            == 403
        )

        # Chief Engineer with untrusted Origin -> 403
        _login(client, "chief_engineer", "ChiefPassword123!")
        bad_origin = {"Origin": "https://evil.example.com"}
        assert (
            client.post(
                f"/api/ccb/ecrs/{ecr_id}/comments",
                json={"comment": "bad origin"},
                headers=bad_origin,
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/ccb/ecrs/{ecr_id}/decision",
                json={"decision": "HOLD", "comment": "bad origin"},
                headers=bad_origin,
            ).status_code
            == 403
        )


def test_ccb_queue_buckets_and_7_section_package(tmp_path: Path):
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        # Draft ECR (early stage)
        _login(client, "design_engineer", "DesignPassword123!")
        draft_id = client.post(
            "/api/ecrs",
            json={"title": "Draft Rear Spoiler", "part_id": "PART-RSP-002"},
        ).json()["id"]

        ccb_id = _create_full_ccb_ecr(client, title="CCB Ready Front Splitter")

        _login(client, "chief_engineer", "ChiefPassword123!")
        q_default = client.get("/api/ccb/queue")
        assert q_default.status_code == 200
        body = q_default.json()
        assert body["bucket"] == "awaiting_ccb"
        assert body["counts"]["awaiting_ccb"] == 1
        assert body["counts"]["all"] >= 2
        assert [i["id"] for i in body["items"]] == [ccb_id]

        q_all = client.get("/api/ccb/queue?bucket=all").json()
        assert {draft_id, ccb_id}.issubset({i["id"] for i in q_all["items"]})

        pkg_res = client.get(f"/api/ccb/ecrs/{ccb_id}")
        assert pkg_res.status_code == 200
        pkg = pkg_res.json()
        expected_sections = {
            "executive_summary",
            "change_request",
            "cad_bom",
            "supplier",
            "manufacturing",
            "cost_risk",
            "audit_timeline",
        }
        assert expected_sections.issubset(pkg["sections"].keys())
        assert pkg["can_decide"] is True
        assert EXCLUDED_PHRASE not in str(pkg).lower()

        # Draft ECR is readable in CCB dashboard but cannot be decided yet
        draft_pkg = client.get(f"/api/ccb/ecrs/{draft_id}").json()
        assert draft_pkg["can_decide"] is False
        assert draft_pkg["allowed_decisions"] == []
        assert (
            client.post(
                f"/api/ccb/ecrs/{draft_id}/decision",
                json={"decision": "APPROVE"},
            ).status_code
            == 409
        )


def test_ccb_comment_edit_audit_and_public_projection(tmp_path: Path):
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        ecr_id = _create_full_ccb_ecr(client)
        _login(client, "chief_engineer", "ChiefPassword123!")

        # Blank comment rejected
        assert (
            client.post(
                f"/api/ccb/ecrs/{ecr_id}/comments",
                json={"section_key": "cost_risk", "comment": "   "},
            ).status_code
            == 422
        )

        # Create comment
        c_res = client.post(
            f"/api/ccb/ecrs/{ecr_id}/comments",
            json={"section_key": "cost_risk", "comment": "Initial cost note"},
        )
        assert c_res.status_code == 201
        cid = c_res.json()["id"]
        assert c_res.json()["is_edited"] is False
        assert c_res.json()["is_editable"] is True
        assert c_res.json()["edit_history"] == []

        # Blank edit rejected
        assert (
            client.patch(
                f"/api/ccb/ecrs/{ecr_id}/comments/{cid}",
                json={"comment": "   "},
            ).status_code
            == 422
        )

        # First edit preserves prior value
        e1 = client.patch(
            f"/api/ccb/ecrs/{ecr_id}/comments/{cid}",
            json={"comment": "Updated cost note v2"},
        )
        assert e1.status_code == 200
        assert e1.json()["is_edited"] is True
        assert e1.json()["comment"] == "Updated cost note v2"
        assert len(e1.json()["edit_history"]) == 1
        assert e1.json()["edit_history"][0]["previous_comment"] == "Initial cost note"

        # Second edit appends another history entry
        e2 = client.patch(
            f"/api/ccb/ecrs/{ecr_id}/comments/{cid}",
            json={"comment": "Final cost note v3"},
        )
        assert e2.status_code == 200
        assert len(e2.json()["edit_history"]) == 2
        assert e2.json()["edit_history"][1]["previous_comment"] == "Updated cost note v2"

        # Clarification Q1: still editable after ON_HOLD / APPROVED
        hold_res = client.post(
            f"/api/ccb/ecrs/{ecr_id}/decision",
            json={"decision": "HOLD", "comment": "Awaiting supplier quote"},
        )
        assert hold_res.status_code == 200
        assert hold_res.json()["decision"]["to_status"] == "ON_HOLD"

        e3 = client.patch(
            f"/api/ccb/ecrs/{ecr_id}/comments/{cid}",
            json={"comment": "Post-hold updated note v4"},
        )
        assert e3.status_code == 200
        assert len(e3.json()["edit_history"]) == 3

        # Clarification Q2: Lower roles see current wording only, NO edit_history
        _login(client, "design_engineer", "DesignPassword123!")
        de_detail = client.get(f"/api/ecrs/{ecr_id}").json()
        assert len(de_detail["ccb_comments"]) == 1
        assert de_detail["ccb_comments"][0]["comment"] == "Post-hold updated note v4"
        assert de_detail["ccb_comments"][0]["is_edited"] is True
        assert "edit_history" not in de_detail["ccb_comments"][0]

        _login(client, "engineering_manager", "ManagerPassword123!")
        em_detail = client.get(f"/api/ecrs/{ecr_id}").json()
        assert em_detail["ccb_comments"][0]["comment"] == "Post-hold updated note v4"
        assert "edit_history" not in em_detail["ccb_comments"][0]


def test_ccb_dual_send_back_and_multi_revision_lock(tmp_path: Path):
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        ecr_de = _create_full_ccb_ecr(client, title="Send Back To DE")
        ecr_em = _create_full_ccb_ecr(client, title="Send Back To Manager")

        _login(client, "chief_engineer", "ChiefPassword123!")

        # Mandatory comments required
        assert (
            client.post(
                f"/api/ccb/ecrs/{ecr_de}/decision",
                json={"decision": "SEND_BACK_TO_DESIGN_ENGINEER", "comment": "   "},
            ).status_code
            == 422
        )
        assert (
            client.post(
                f"/api/ccb/ecrs/{ecr_em}/decision",
                json={"decision": "SEND_BACK_TO_MANAGER", "comment": ""},
            ).status_code
            == 422
        )

        # Add v1 comment on ecr_de before returning
        c_v1 = client.post(
            f"/api/ccb/ecrs/{ecr_de}/comments",
            json={"section_key": "cad_bom", "comment": "Check v1 clearance"},
        ).json()

        # Route ecr_de -> Design Engineer
        r_de = client.post(
            f"/api/ccb/ecrs/{ecr_de}/decision",
            json={
                "decision": "SEND_BACK_TO_DESIGN_ENGINEER",
                "comment": "Reduce splitter overhang",
            },
        )
        assert r_de.status_code == 200
        assert r_de.json()["decision"]["to_status"] == "RETURNED_TO_DESIGN_ENGINEER"
        assert r_de.json()["decision"]["target_role"] == "design_engineer"
        assert r_de.json()["package"]["ecr"]["assigned_role"] == "design_engineer"
        assert (
            r_de.json()["package"]["ecr"]["last_return_comment"]["comment"]
            == "Reduce splitter overhang"
        )

        # Route ecr_em -> Engineering Manager
        r_em = client.post(
            f"/api/ccb/ecrs/{ecr_em}/decision",
            json={
                "decision": "SEND_BACK_TO_MANAGER",
                "comment": "Re-verify single-source PPAP timeline",
            },
        )
        assert r_em.status_code == 200
        assert r_em.json()["decision"]["to_status"] == "RETURNED_TO_MANAGER"
        assert r_em.json()["decision"]["target_role"] == "engineering_manager"
        assert r_em.json()["package"]["ecr"]["assigned_role"] == "engineering_manager"

        # Verify queue counts
        returned_q = client.get("/api/ccb/queue?bucket=returned").json()
        assert returned_q["counts"]["returned"] == 2

        # Rework ecr_de to v2 (triggers revision lock on v1 comment)
        _login(client, "design_engineer", "DesignPassword123!")
        rev_res = client.post(
            f"/api/ecrs/{ecr_de}/revisions",
            data={"summary": "Reduced overhang for v2"},
            files={"file": ("ecr_v2.md", b"# ECR v2\nAdjusted Front Splitter clearance.\n", "text/markdown")},
        )
        assert rev_res.status_code == 200
        assert rev_res.json()["revision"] == 2

        _login(client, "chief_engineer", "ChiefPassword123!")
        # v1 comment is now locked (409)
        lock_res = client.patch(
            f"/api/ccb/ecrs/{ecr_de}/comments/{c_v1['id']}",
            json={"comment": "Attempting retroactive edit"},
        )
        assert lock_res.status_code == 409

        # v1 comment shows is_editable=False in package
        pkg_v2 = client.get(f"/api/ccb/ecrs/{ecr_de}").json()
        v1_entry = next(c for c in pkg_v2["ccb_comments"] if c["id"] == c_v1["id"])
        assert v1_entry["revision"] == 1
        assert v1_entry["is_editable"] is False


def test_ccb_override_safeguard_for_hold_or_clash(tmp_path: Path):
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        # High extension triggers clash & forced HOLD
        ecr_id = _create_full_ccb_ecr(
            client,
            title="Clashing Splitter Override Test",
            proposed_parameters={"front_extension_mm": 65.0},
        )

        # Ensure deterministic HOLD recommendation even if local CAD differs
        with app.state.db_session_factory() as db:
            ecr = db.get(EcrRecord, ecr_id)
            db.add(
                AgentRun(
                    id="override-cost-run-1",
                    ecr_id=ecr_id,
                    revision=ecr.revision,
                    pipeline_stage="ROLE2",
                    agent_name="cost_risk_agent",
                    status="SUCCEEDED",
                    model_name="deterministic-test",
                    input_snapshot_json={},
                    output_json={
                        "recommendation": "HOLD",
                        "forced_hold": True,
                        "forced_hold_reasons": ["Unresolved clash"],
                        "risk_score": 82,
                        "risk_level": "CRITICAL",
                        "total_one_time_cost_usd": 45000.0,
                    },
                    latency_ms=10,
                    token_usage_json={},
                    triggered_by="engineering_manager",
                )
            )
            db.commit()

        _login(client, "chief_engineer", "ChiefPassword123!")
        pkg = client.get(f"/api/ccb/ecrs/{ecr_id}").json()
        assert pkg["requires_override"] is True
        assert "COST_RISK_HOLD" in pkg["override_triggers"]

        # Approve without override_acknowledged -> 422
        assert (
            client.post(
                f"/api/ccb/ecrs/{ecr_id}/decision",
                json={"decision": "APPROVE", "comment": "Ship anyway", "override_acknowledged": False},
            ).status_code
            == 422
        )
        # Approve with override_acknowledged=True but empty comment -> 422
        assert (
            client.post(
                f"/api/ccb/ecrs/{ecr_id}/decision",
                json={"decision": "APPROVE", "comment": "   ", "override_acknowledged": True},
            ).status_code
            == 422
        )

        # Approve with both acknowledgment and justification -> 200 & persisted
        ok = client.post(
            f"/api/ccb/ecrs/{ecr_id}/decision",
            json={
                "decision": "APPROVE",
                "comment": "Executive track-day waiver granted pending tooling rev.",
                "override_acknowledged": True,
            },
        )
        assert ok.status_code == 200
        dec = ok.json()["decision"]
        assert dec["to_status"] == EcrStatus.APPROVED.value
        assert dec["override_acknowledged"] is True
        assert "waiver" in dec["override_reason"]
        assert "COST_RISK_HOLD" in dec["override_triggers"]

        # Still allows post-approval active-revision comment editing (Clarification Q1)
        post_c = client.post(
            f"/api/ccb/ecrs/{ecr_id}/comments",
            json={"section_key": "overall", "comment": "Post-approval tracking note"},
        )
        assert post_c.status_code == 201
        post_edit = client.patch(
            f"/api/ccb/ecrs/{ecr_id}/comments/{post_c.json()['id']}",
            json={"comment": "Post-approval tracking note updated"},
        )
        assert post_edit.status_code == 200
        assert post_edit.json()["is_edited"] is True
