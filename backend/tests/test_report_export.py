import io
from pathlib import Path

from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.core.config import Settings
from app.main import create_app
from app.models.ecr_workflow import AgentRun, EcrRecord

EXCLUDED_PHRASE = "coordinate with relevant department owners"


def _make_app(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        APP_ENV="dev",
        AUTH_ALLOWED_ORIGIN="http://localhost:5173",
        AUTH_SESSION_SECRET="report-export-test-secret",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'report_export.db').as_posix()}",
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


def _create_reviewed_ecr(client: TestClient) -> str:
    _login(client, "design_engineer", "DesignPassword123!")
    ecr_id = client.post(
        "/api/ecrs",
        json={
            "title": "Front Splitter Export Validation",
            "description": "Validate deterministic PDF and Markdown exports.",
            "part_id": "PART-FSP-003",
            "proposed_parameters": {"front_extension_mm": 52.0},
        },
    ).json()["id"]
    assert client.post(f"/api/ecrs/{ecr_id}/run-role1").status_code == 200
    assert (
        client.post(f"/api/ecrs/{ecr_id}/submit-to-manager", json={"comment": "Role 1 complete"}).status_code
        == 200
    )

    _login(client, "engineering_manager", "ManagerPassword123!")
    assert client.post(f"/api/ecrs/{ecr_id}/run-role2").status_code == 200
    assert (
        client.post(f"/api/ecrs/{ecr_id}/submit-to-ccb", json={"comment": "Ready for CCB"}).status_code
        == 200
    )
    return ecr_id


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) >= 1
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def test_report_rbac_origin_and_format_validation(tmp_path: Path):
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        # Unauthenticated -> 401
        assert client.post("/api/ccb/ecrs/any/report?format=pdf").status_code == 401
        assert client.get("/api/ccb/ecrs/any/report/latest?format=md").status_code == 401

        ecr_id = _create_reviewed_ecr(client)

        # Engineering Manager IS allowed (Q1)
        assert client.get(f"/api/ccb/ecrs/{ecr_id}/report/latest?format=pdf").status_code == 404
        em_gen = client.post(f"/api/ccb/ecrs/{ecr_id}/report?format=md")
        assert em_gen.status_code == 200

        # Design Engineer is FORBIDDEN (403)
        _login(client, "design_engineer", "DesignPassword123!")
        assert client.post(f"/api/ccb/ecrs/{ecr_id}/report?format=pdf").status_code == 403
        assert client.get(f"/api/ccb/ecrs/{ecr_id}/report/latest?format=md").status_code == 403

        # Bad Origin rejected for chief_engineer
        _login(client, "chief_engineer", "ChiefPassword123!")
        assert (
            client.post(
                f"/api/ccb/ecrs/{ecr_id}/report?format=pdf",
                headers={"Origin": "https://evil.example.com"},
            ).status_code
            == 403
        )

        # Unsupported format -> 422
        assert client.post(f"/api/ccb/ecrs/{ecr_id}/report?format=docx").status_code == 422
        assert client.get(f"/api/ccb/ecrs/{ecr_id}/report/latest?format=exe").status_code == 422


def test_report_pdf_md_completeness_non_overwrite_and_security_filters(tmp_path: Path):
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        ecr_id = _create_reviewed_ecr(client)

        # Inject deterministic cost/clash + deliberately inject excluded phrase into manufacturing run
        with app.state.db_session_factory() as db:
            ecr = db.get(EcrRecord, ecr_id)
            db.add(
                AgentRun(
                    id="rpt-cad-run",
                    ecr_id=ecr_id,
                    revision=ecr.revision,
                    pipeline_stage="ROLE1",
                    agent_name="cad_bom_agent",
                    status="SUCCEEDED",
                    model_name="deterministic-test",
                    input_snapshot_json={},
                    output_json={
                        "scope_status": "IN_SCOPE",
                        "affected_parts": [],
                        "cad_metrics": {
                            "analysis_id": "ana-verbatim-99",
                            "clash_volume_mm3": 14.75,
                            "min_distance_mm": 0.25,
                            "required_clearance_mm": 3.5,
                            "severity_status": "CRITICAL",
                        },
                        "synthesis": "Verbatim clash check synthesis.",
                        "data_gaps": [],
                        "citations": ["sample_bom.csv row 3"],
                    },
                    latency_ms=5,
                    token_usage_json={},
                    triggered_by="design_engineer",
                )
            )
            db.add(
                AgentRun(
                    id="rpt-mfg-run",
                    ecr_id=ecr_id,
                    revision=ecr.revision,
                    pipeline_stage="ROLE2",
                    agent_name="manufacturing_agent",
                    status="SUCCEEDED",
                    model_name="deterministic-test",
                    input_snapshot_json={},
                    output_json={
                        "scope_status": "IN_SCOPE",
                        "production_lines": ["Line B"],
                        "tooling_changes": ["Mold insert M-7"],
                        "fixture_changes": ["CMM fixture F-2"],
                        "validation_requirements": ["Drop test"],
                        "summary": "Adjust mold insert. Coordinate with relevant department owners.",
                        "data_gaps": [],
                        "citations": ["sample_bom.csv row 4"],
                    },
                    latency_ms=5,
                    token_usage_json={},
                    triggered_by="engineering_manager",
                )
            )
            db.add(
                AgentRun(
                    id="rpt-cost-run",
                    ecr_id=ecr_id,
                    revision=ecr.revision,
                    pipeline_stage="ROLE2",
                    agent_name="cost_risk_agent",
                    status="SUCCEEDED",
                    model_name="deterministic-test",
                    input_snapshot_json={},
                    output_json={
                        "scope_status": "IN_SCOPE",
                        "one_time_cost_lines": [
                            {
                                "category": "tooling",
                                "description": "Insert rework",
                                "amount_usd": 42150.5,
                                "basis": "RFQ-77",
                            }
                        ],
                        "total_one_time_cost_usd": 42150.5,
                        "unit_piece_price_delta_usd": 3.25,
                        "risk_score": 78,
                        "risk_level": "HIGH",
                        "recommendation": "HOLD",
                        "forced_hold": True,
                        "forced_hold_reasons": ["Unresolved clash (14.75 mm³)"],
                        "summary": "HOLD until clash is cleared.",
                        "data_gaps": [],
                        "citations": ["sample_suppliers.csv row 2"],
                    },
                    latency_ms=5,
                    token_usage_json={},
                    triggered_by="engineering_manager",
                )
            )
            db.commit()

        _login(client, "chief_engineer", "ChiefPassword123!")

        # Create and edit CCB comment -> verify Q2 (latest wording included, prior draft omitted)
        c_res = client.post(
            f"/api/ccb/ecrs/{ecr_id}/comments",
            json={"section_key": "cost_risk", "comment": "SECRET_PRIOR_DRAFT_WORDING_XYZ"},
        )
        assert c_res.status_code == 201
        cid = c_res.json()["id"]
        assert (
            client.patch(
                f"/api/ccb/ecrs/{ecr_id}/comments/{cid}",
                json={"comment": "FINAL_UPDATED_CCB_COMMENT_ABC"},
            ).status_code
            == 200
        )

        # Export Markdown twice -> verify non-overwrite keys under reports/
        md1 = client.post(f"/api/ccb/ecrs/{ecr_id}/report?format=md")
        md2 = client.post(f"/api/ccb/ecrs/{ecr_id}/report?format=md")
        assert md1.status_code == 200 and md2.status_code == 200
        assert md1.headers["content-type"].startswith("text/markdown")
        assert "attachment; filename=" in md1.headers["content-disposition"]
        key1 = md1.headers["x-report-object-key"]
        key2 = md2.headers["x-report-object-key"]
        assert key1.startswith(f"reports/{ecr_id}/")
        assert key2.startswith(f"reports/{ecr_id}/")
        assert key1 != key2

        md_text = md2.content.decode("utf-8")
        for heading in [
            "## Cover Metadata",
            "## 1. Executive Summary",
            "## 2. Change Request Analysis",
            "## 3. CAD/BOM & 3D Interference Summary",
            "## 4. Supplier Impact (Tier 1 & Tier 2)",
            "## 5. Manufacturing Impact",
            "## 6. Cost & Risk Recommendation",
            "## 7. Updated CCB Review Comments",
            "## 8. Decision & Revision Audit Trail",
        ]:
            assert heading in md_text
        assert "14.75" in md_text
        assert "0.25" in md_text
        assert "42,150.50" in md_text
        assert "HOLD" in md_text
        assert "FINAL_UPDATED_CCB_COMMENT_ABC" in md_text
        assert "SECRET_PRIOR_DRAFT_WORDING_XYZ" not in md_text
        assert EXCLUDED_PHRASE not in md_text.lower()

        # Export PDF twice -> verify valid PDF binary, pypdf text extraction, verbatim metrics, excluded phrase ban
        pdf1 = client.post(f"/api/ccb/ecrs/{ecr_id}/report?format=pdf")
        pdf2 = client.post(f"/api/ccb/ecrs/{ecr_id}/report?format=pdf")
        assert pdf1.status_code == 200 and pdf2.status_code == 200
        assert pdf1.headers["content-type"] == "application/pdf"
        assert pdf1.content.startswith(b"%PDF-")
        pdf_key1 = pdf1.headers["x-report-object-key"]
        pdf_key2 = pdf2.headers["x-report-object-key"]
        assert pdf_key1.startswith(f"reports/{ecr_id}/") and pdf_key1 != pdf_key2

        pdf_text = _extract_pdf_text(pdf2.content)
        assert "14.75" in pdf_text
        assert "42,150.50" in pdf_text
        assert "HOLD" in pdf_text
        assert "FINAL_UPDATED_CCB_COMMENT_ABC" in pdf_text
        assert "SECRET_PRIOR_DRAFT_WORDING_XYZ" not in pdf_text
        assert EXCLUDED_PHRASE not in pdf_text.lower()

        # Latest download returns newest stored PDF
        latest_pdf = client.get(f"/api/ccb/ecrs/{ecr_id}/report/latest?format=pdf")
        assert latest_pdf.status_code == 200
        assert latest_pdf.headers["x-report-object-key"] == pdf_key2
        assert latest_pdf.content == pdf2.content


def test_report_missing_upstream_sections_renders_gracefully(tmp_path: Path):
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        _login(client, "design_engineer", "DesignPassword123!")
        draft_id = client.post(
            "/api/ecrs",
            json={"title": "Early Draft Without Agents", "part_id": "PART-RSP-002"},
        ).json()["id"]

        _login(client, "chief_engineer", "ChiefPassword123!")
        md_res = client.post(f"/api/ccb/ecrs/{draft_id}/report?format=md")
        pdf_res = client.post(f"/api/ccb/ecrs/{draft_id}/report?format=pdf")
        assert md_res.status_code == 200
        assert pdf_res.status_code == 200
        assert "Data unavailable / not yet generated" in md_res.content.decode("utf-8")
        assert pdf_res.content.startswith(b"%PDF-")
