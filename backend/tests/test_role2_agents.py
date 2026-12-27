import json
from pathlib import Path
from typing import Dict, List, Tuple

import pytest

from app.agents.cost_risk_agent import CostRiskAgent, LocalCostRiskRunner
from app.agents.manufacturing_agent import LocalManufacturingRunner, ManufacturingAgent
from app.agents.orchestrator import AgentOrchestrator
from app.agents.schemas import (
    AffectedBomPart,
    CadBomOutput,
    CadMetricsSnapshot,
    ChangeRequestOutput,
    RiskScoreBreakdown,
)
from app.agents.supplier_agent import LocalSupplierRunner, SupplierAgent
from app.core.config import Settings
from app.core.roles import Role
from app.db.base import Base
from app.main import create_app
from app.models.ecr_workflow import AgentRun, EcrRecord
from app.services.risk_calculator import compute_cost_and_risk, sum_one_time_costs
from app.services.workflow_service import EcrStatus, log_creation_transition, transition_ecr

_EXCLUDED_CHECK = " ".join(("coordinate", "with", "relevant", "department", "owners"))


class _BadHallucinatingSupplierRunner:
    model_name = "mock-hallucinating-supplier"

    def generate_json(self, system_prompt: str, user_prompt: str) -> Tuple[str, Dict[str, int]]:
        payload = {
            "scope_status": "IN_SCOPE",
            "tier1_suppliers": [
                {
                    "name": "Invented Phantom Corp",
                    "tier": 1,
                    "is_single_source": True,
                    "lead_time_days": 10,
                    "ppap_status": "APPROVED",
                }
            ],
            "tier2_suppliers": [],
            "single_source_alerts": [
                {
                    "supplier_name": "Invented Phantom Corp",
                    "tier": 1,
                    "lead_time_days": 10,
                    "ppap_status": "APPROVED",
                    "parts_supplied": [],
                    "mitigation_note": "Fake",
                }
            ],
            "max_lead_time_days": 10,
            "ppap_summary": "Fake",
            "summary": "Fake",
            "data_gaps": [],
            "citations": [],
        }
        return json.dumps(payload), {"prompt_tokens": 5, "output_tokens": 5, "total_tokens": 10}


class _BadPhraseMfgRunner:
    model_name = "mock-bad-phrase-mfg"

    def generate_json(self, system_prompt: str, user_prompt: str) -> Tuple[str, Dict[str, int]]:
        payload = {
            "scope_status": "IN_SCOPE",
            "production_lines": ["Line 1"],
            "tooling_changes": [_EXCLUDED_CHECK.capitalize() + "."],
            "fixture_changes": [],
            "validation_requirements": [],
            "cycle_time_impact": "None",
            "estimated_line_changeover_hours": 2.0,
            "summary": "Contains excluded text",
            "data_gaps": [],
            "citations": [],
        }
        return json.dumps(payload), {"prompt_tokens": 5, "output_tokens": 5, "total_tokens": 10}


class _TamperedCostRunner:
    model_name = "mock-tampered-cost"

    def generate_json(self, system_prompt: str, user_prompt: str) -> Tuple[str, Dict[str, int]]:
        payload = {
            "scope_status": "IN_SCOPE",
            "one_time_cost_lines": [
                {"category": "tooling", "description": "Die", "amount_usd": 12345.67, "basis": "quote"},
                {"category": "fixture", "description": "Gauge", "amount_usd": 2345.33, "basis": "quote"},
            ],
            "total_one_time_cost_usd": 1.00,  # Intentionally wrong total
            "unit_piece_price_delta_usd": 2.50,
            "risk_score": 5,  # Intentionally wrong score
            "risk_level": "LOW",
            "recommendation": "PROCEED",  # Must be overridden to HOLD when clash > 0
            "forced_hold": False,
            "forced_hold_reasons": [],
            "risk_breakdown": {
                "technical_points": 0,
                "supply_chain_points": 0,
                "manufacturing_points": 0,
                "financial_points": 0,
                "total_score": 5,
                "risk_level": "LOW",
                "rationale": "Wrong",
            },
            "summary": "Tampered",
            "assumptions": [],
            "data_gaps": [],
            "citations": [],
        }
        return json.dumps(payload), {"prompt_tokens": 5, "output_tokens": 5, "total_tokens": 10}


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        APP_ENV="dev",
        AUTH_ALLOWED_ORIGIN="http://localhost:5173",
        AUTH_SESSION_SECRET="role2-agent-test-secret",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'role2_agents.db').as_posix()}",
        LOCAL_STORAGE_DIR=str(tmp_path / "storage"),
        DEV_USER_DESIGN_ENGINEER_USERNAME="design_engineer",
        DEV_USER_DESIGN_ENGINEER_PASSWORD="DesignPassword123!",
        DEV_USER_ENGINEERING_MANAGER_USERNAME="engineering_manager",
        DEV_USER_ENGINEERING_MANAGER_PASSWORD="ManagerPassword123!",
    )


def _sample_role1_outputs(clash_volume_mm3: float = 0.0, severity: str = "PASS"):
    cr = ChangeRequestOutput(
        scope_status="IN_SCOPE",
        target_part_id="PART-FSP-003",
        target_part_name="Front Splitter",
        change_type="DIMENSIONAL_MODIFICATION",
        summary="Front Splitter extension",
        design_engineer_guidance="Verify clearance",
    )
    cad = CadBomOutput(
        scope_status="IN_SCOPE",
        affected_parts=[
            AffectedBomPart(
                part_number="FSP-ASSY-300",
                part_name="Front Splitter Assembly",
                part_id="PART-FSP-003",
                level=0,
                material="TPO-GF20",
                vehicle_variants=["GT", "Track"],
                tier1_supplier="Vortex Exterior Corp",
                tier2_supplier="Apex Polymer Resins",
                impact_reason="Primary modified part",
            )
        ],
        affected_variants=["GT", "Track"],
        cad_metrics=CadMetricsSnapshot(
            analysis_id="anl-test-001",
            modified_part_id="PART-FSP-003",
            clash_volume_mm3=clash_volume_mm3,
            min_distance_mm=-1.5 if clash_volume_mm3 > 0 else 6.0,
            required_clearance_mm=4.5,
            severity_status=severity,  # type: ignore[arg-type]
        ),
        preliminary_risk_score=60 if clash_volume_mm3 > 0 else 10,
        risk_level="HIGH" if clash_volume_mm3 > 0 else "LOW",
        readiness_indicator="REVISE" if clash_volume_mm3 > 0 else "READY_TO_SUBMIT",
        risk_breakdown=RiskScoreBreakdown(
            clash_points=45 if clash_volume_mm3 > 0 else 0,
            bom_points=5,
            missing_spec_points=0,
            total_score=50 if clash_volume_mm3 > 0 else 5,
            risk_level="HIGH" if clash_volume_mm3 > 0 else "LOW",
            readiness_indicator="REVISE" if clash_volume_mm3 > 0 else "READY_TO_SUBMIT",
            rationale="test",
        ),
        synthesis="test",
        recommended_next_step="test",
    )
    return cr, cad


def test_supplier_agent_separates_tiers_and_blocks_hallucinations(tmp_path: Path):
    settings = _make_settings(tmp_path)
    app = create_app(settings=settings, seed_on_startup=True)
    with app.state.db_session_factory() as db:
        Base.metadata.create_all(bind=app.state.db_engine)
        from app.services.seed_service import seed_parts_and_mock_data

        seed_parts_and_mock_data(db, app.state.storage_provider)
        cr, cad = _sample_role1_outputs()

        sup_agent = SupplierAgent(
            runner=LocalSupplierRunner(),
            rag_retriever=app.state.rag_retriever,
        )
        out, _snap, _lat, _tok = sup_agent.run(db, Role.ENGINEERING_MANAGER.value, cr, cad)
        assert out.scope_status == "IN_SCOPE"
        assert any(s.name == "Vortex Exterior Corp" for s in out.tier1_suppliers)
        assert any(s.name == "Apex Polymer Resins" for s in out.tier2_suppliers)
        assert all(s.tier == 1 for s in out.tier1_suppliers)
        assert all(s.tier == 2 for s in out.tier2_suppliers)
        assert any(a.supplier_name == "Vortex Exterior Corp" for a in out.single_source_alerts)
        assert out.max_lead_time_days >= 49
        assert "PPAP" in out.ppap_summary or "APPROVED" in out.ppap_summary

        # Anti-hallucination filter drops invented suppliers
        bad_agent = SupplierAgent(
            runner=_BadHallucinatingSupplierRunner(),
            rag_retriever=app.state.rag_retriever,
        )
        filtered, _, _, _ = bad_agent.run(db, Role.ENGINEERING_MANAGER.value, cr, cad)
        assert filtered.tier1_suppliers == []
        assert filtered.single_source_alerts == []
        assert any("unverified" in g.lower() for g in filtered.data_gaps)


def test_manufacturing_agent_rejects_excluded_phrase(tmp_path: Path):
    settings = _make_settings(tmp_path)
    app = create_app(settings=settings, seed_on_startup=True)
    with app.state.db_session_factory() as db:
        Base.metadata.create_all(bind=app.state.db_engine)
        cr, cad = _sample_role1_outputs(clash_volume_mm3=400.0, severity="CRITICAL")

        bad_mfg = ManufacturingAgent(
            runner=_BadPhraseMfgRunner(),
            rag_retriever=app.state.rag_retriever,
            max_retries=1,
        )
        with pytest.raises(RuntimeError):
            bad_mfg.run(db, Role.ENGINEERING_MANAGER.value, cr, cad)

        good_mfg = ManufacturingAgent(
            runner=LocalManufacturingRunner(),
            rag_retriever=app.state.rag_retriever,
        )
        out, _, _, _ = good_mfg.run(db, Role.ENGINEERING_MANAGER.value, cr, cad)
        assert _EXCLUDED_CHECK not in out.model_dump_json().lower()
        assert len(out.production_lines) >= 1
        assert len(out.tooling_changes) >= 1
        assert len(out.fixture_changes) >= 1
        assert len(out.validation_requirements) >= 1


def test_cost_risk_calculator_exact_math_and_forced_hold(tmp_path: Path):
    lines = [
        {"category": "tooling", "amount_usd": 12000.55},
        {"category": "fixture", "amount_usd": 3500.45},
        {"category": "validation", "amount_usd": 4500.00},
    ]
    assert sum_one_time_costs(lines) == 20001.00

    # Forced HOLD from unresolved clash even when risk_score < 70
    clash_res = compute_cost_and_risk(
        scope_status="IN_SCOPE",
        clash_volume_mm3=50.0,
        min_distance_mm=-0.5,
        required_clearance_mm=4.5,
        severity_status="CRITICAL",
        single_source_count=0,
        max_lead_time_days=14,
        ppap_pending_count=0,
        tooling_change_count=1,
        fixture_change_count=0,
        validation_req_count=0,
        one_time_cost_lines=lines,
        unit_piece_price_delta_usd=1.0,
    )
    assert clash_res["total_one_time_cost_usd"] == 20001.00
    assert clash_res["forced_hold"] is True
    assert clash_res["recommendation"] == "HOLD"

    # Forced HOLD from risk_score >= 70 even with zero clash
    high_risk_res = compute_cost_and_risk(
        scope_status="IN_SCOPE",
        clash_volume_mm3=0.0,
        min_distance_mm=1.0,
        required_clearance_mm=5.0,
        severity_status="WARNING",
        single_source_count=3,
        max_lead_time_days=75,
        ppap_pending_count=2,
        tooling_change_count=3,
        fixture_change_count=3,
        validation_req_count=3,
        one_time_cost_lines=[{"category": "tooling", "amount_usd": 200000.0}],
        unit_piece_price_delta_usd=20.0,
    )
    assert high_risk_res["risk_score"] >= 70
    assert high_risk_res["forced_hold"] is True
    assert high_risk_res["recommendation"] == "HOLD"

    # Clean low-risk case returns PROCEED
    clean_res = compute_cost_and_risk(
        scope_status="IN_SCOPE",
        clash_volume_mm3=0.0,
        min_distance_mm=8.0,
        required_clearance_mm=4.5,
        severity_status="PASS",
        single_source_count=0,
        max_lead_time_days=14,
        ppap_pending_count=0,
        tooling_change_count=1,
        fixture_change_count=1,
        validation_req_count=1,
        one_time_cost_lines=[{"category": "tooling", "amount_usd": 10000.0}],
        unit_piece_price_delta_usd=1.0,
    )
    assert clean_res["forced_hold"] is False
    assert clean_res["recommendation"] == "PROCEED"

    # Agent overrides tampered LLM numbers with deterministic Python math
    settings = _make_settings(tmp_path)
    app = create_app(settings=settings, seed_on_startup=True)
    with app.state.db_session_factory() as db:
        Base.metadata.create_all(bind=app.state.db_engine)
        cr, cad = _sample_role1_outputs(clash_volume_mm3=250.0, severity="CRITICAL")
        sup = SupplierAgent(LocalSupplierRunner(), app.state.rag_retriever).run(
            db, Role.ENGINEERING_MANAGER.value, cr, cad
        )[0]
        mfg = ManufacturingAgent(LocalManufacturingRunner(), app.state.rag_retriever).run(
            db, Role.ENGINEERING_MANAGER.value, cr, cad
        )[0]
        cost_agent = CostRiskAgent(_TamperedCostRunner(), app.state.rag_retriever)
        out, _, _, _ = cost_agent.run(db, Role.ENGINEERING_MANAGER.value, cr, cad, sup, mfg)
        assert out.total_one_time_cost_usd == 14691.00
        assert out.forced_hold is True
        assert out.recommendation == "HOLD"


def test_role2_orchestrator_rollback_on_failure(tmp_path: Path):
    settings = _make_settings(tmp_path)
    app = create_app(settings=settings, seed_on_startup=True)
    orchestrator = AgentOrchestrator(
        settings=settings,
        cad_service=app.state.cad_service,
        rag_retriever=app.state.rag_retriever,
        mfg_runner=_BadPhraseMfgRunner(),
        max_retries=1,
    )
    with app.state.db_session_factory() as db:
        Base.metadata.create_all(bind=app.state.db_engine)
        from app.services.seed_service import seed_parts_and_mock_data

        seed_parts_and_mock_data(db, app.state.storage_provider)
        ecr = EcrRecord(
            id="ecr-role2-rollback",
            ecr_number="ECR-R2-FAIL",
            title="Front Splitter Rollback Test",
            description="Front Splitter extension (+15mm) for Track variant.",
            part_id="PART-FSP-003",
            requested_part_name="Front Splitter",
            scope_status="IN_SCOPE",
            status=EcrStatus.DRAFT.value,
            revision=1,
            revision_history_json=[],
            proposed_parameters_json={"front_extension_mm": 60.0},
            fix_decisions_json=[],
            created_by="design_engineer",
        )
        db.add(ecr)
        log_creation_transition(db, ecr, "design_engineer", Role.DESIGN_ENGINEER.value)
        db.commit()

        orchestrator.run_role1(db, ecr, "design_engineer", Role.DESIGN_ENGINEER.value)
        transition_ecr(
            db,
            ecr,
            EcrStatus.SUBMITTED_TO_MANAGER.value,
            "design_engineer",
            Role.DESIGN_ENGINEER.value,
            "Ready for manager",
        )
        db.commit()

        with pytest.raises(RuntimeError):
            orchestrator.run_role2(db, ecr, "engineering_manager", Role.ENGINEERING_MANAGER.value)

        db.refresh(ecr)
        assert ecr.status == EcrStatus.SUBMITTED_TO_MANAGER.value
        failed = db.query(AgentRun).filter_by(ecr_id=ecr.id, pipeline_stage="ROLE2", status="FAILED").all()
        assert len(failed) == 1


def test_excluded_phrase_absent_across_repo_sources():
    repo_root = Path(__file__).resolve().parents[2]
    scan_dirs: List[Path] = [
        repo_root / "backend" / "app" / "agents",
        repo_root / "backend" / "app" / "routes",
        repo_root / "backend" / "app" / "services",
        repo_root / "backend" / "seed",
        repo_root / "frontend" / "src",
    ]
    checked = 0
    for folder in scan_dirs:
        if not folder.exists():
            continue
        for path in folder.rglob("*"):
            if not path.is_file():
                continue
            if path.suffix.lower() not in {".py", ".js", ".jsx", ".ts", ".tsx", ".md", ".csv", ".json"}:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
            assert _EXCLUDED_CHECK not in text, f"Excluded phrase found in {path}"
            checked += 1
    assert checked > 10
