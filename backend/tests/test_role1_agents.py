from pathlib import Path
from typing import Dict, List, Tuple

import pytest

from app.agents.cad_bom_agent import compute_preliminary_risk_score
from app.agents.change_request_agent import ChangeRequestAgent, LocalChangeRequestRunner
from app.agents.orchestrator import AgentOrchestrator
from app.core.config import Settings
from app.core.roles import Role
from app.main import create_app
from app.models.ecr_workflow import AgentRun, EcrRecord
from app.services.workflow_service import EcrStatus, log_creation_transition


EXCLUDED_PHRASE = "Coordinate with relevant department owners."


class _FlakyThenValidRunner:
    model_name = "mock-flaky-runner"

    def __init__(self, fail_times: int) -> None:
        self._fail_times = fail_times
        self.calls = 0
        self._delegate = LocalChangeRequestRunner()

    def generate_json(self, system_prompt: str, user_prompt: str) -> Tuple[str, Dict[str, int]]:
        self.calls += 1
        if self.calls <= self._fail_times:
            return "{not valid json", {"prompt_tokens": 10, "output_tokens": 5, "total_tokens": 15}
        base_prompt = user_prompt.split("\n\nPrevious response failed")[0]
        return self._delegate.generate_json(system_prompt, base_prompt)


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        APP_ENV="dev",
        AUTH_ALLOWED_ORIGIN="http://localhost:5173",
        AUTH_SESSION_SECRET="agent-test-secret",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'agents.db').as_posix()}",
        LOCAL_STORAGE_DIR=str(tmp_path / "storage"),
        DEV_USER_DESIGN_ENGINEER_USERNAME="design_engineer",
        DEV_USER_DESIGN_ENGINEER_PASSWORD="DesignPassword123!",
    )


def test_schema_retry_recovers_on_second_attempt():
    runner = _FlakyThenValidRunner(fail_times=1)
    agent = ChangeRequestAgent(runner=runner, max_retries=2)
    out, _latency, tokens = agent.run(
        {
            "title": "Front Splitter extension",
            "description": "Extend front splitter from 45mm to 60mm for Track variant with 4.5mm clearance.",
            "part_id": "PART-FSP-003",
            "document_text": "Front Splitter Track variant clearance 4.5mm torque validation.",
            "proposed_parameters": {"front_extension_mm": 60.0},
        }
    )
    assert runner.calls == 2
    assert out.scope_status == "IN_SCOPE"
    assert out.target_part_id == "PART-FSP-003"
    assert tokens["total_tokens"] > 0


def test_orchestrator_rolls_back_when_retries_exhausted(tmp_path: Path):
    settings = _make_settings(tmp_path)
    app = create_app(settings=settings, seed_on_startup=True)
    failing_runner = _FlakyThenValidRunner(fail_times=5)
    orchestrator = AgentOrchestrator(
        settings=settings,
        cad_service=app.state.cad_service,
        rag_retriever=app.state.rag_retriever,
        cr_runner=failing_runner,
        max_retries=2,
    )
    with app.state.db_session_factory() as db:
        from app.db.base import Base

        Base.metadata.create_all(bind=app.state.db_engine)
        ecr = EcrRecord(
            id="ecr-fail-test",
            ecr_number="ECR-TEST-FAIL",
            title="Test rollback ECR",
            description="Test",
            part_id="PART-FSP-003",
            requested_part_name="Front Splitter",
            scope_status="IN_SCOPE",
            status=EcrStatus.DRAFT.value,
            revision=1,
            revision_history_json=[],
            proposed_parameters_json={},
            fix_decisions_json=[],
            created_by="design_engineer",
        )
        db.add(ecr)
        log_creation_transition(db, ecr, "design_engineer", Role.DESIGN_ENGINEER.value)
        db.commit()

        with pytest.raises(RuntimeError):
            orchestrator.run_role1(db, ecr, "design_engineer", Role.DESIGN_ENGINEER.value)

        db.refresh(ecr)
        assert ecr.status == EcrStatus.DRAFT.value
        failed_runs = db.query(AgentRun).filter_by(ecr_id=ecr.id, status="FAILED").all()
        assert len(failed_runs) == 1
        assert failing_runner.calls == 3


def test_out_of_scope_and_incomplete_ecr_evals():
    agent = ChangeRequestAgent(runner=LocalChangeRequestRunner())

    # Out-of-scope part must be explicitly flagged without fabricating part_id
    out_oos, _, _ = agent.run(
        {
            "title": "Sunroof Glass Tint Change",
            "description": "Change panoramic sunroof tint thickness.",
            "requested_part_name": "Panoramic Sunroof Glass",
            "document_text": "Sunroof glass change",
        }
    )
    assert out_oos.scope_status == "OUT_OF_SCOPE"
    assert out_oos.target_part_id is None
    assert len(out_oos.missing_information_flags) >= 1
    assert len(out_oos.recommended_ecr_updates) >= 1

    # Incomplete in-scope ECR must populate missing_information_flags + actionable updates
    out_inc, _, _ = agent.run(
        {
            "title": "Side Skirt adjustment",
            "description": "Minor tweak to side skirt.",
            "part_id": "PART-SSK-006",
            "document_text": "",
        }
    )
    assert out_inc.scope_status == "IN_SCOPE"
    assert out_inc.target_part_id == "PART-SSK-006"
    assert len(out_inc.missing_information_flags) >= 3
    assert len(out_inc.recommended_ecr_updates) >= 3


def test_preliminary_risk_score_is_deterministic():
    a = compute_preliminary_risk_score("IN_SCOPE", 1250.0, -2.5, 4.5, 3, 1)
    b = compute_preliminary_risk_score("IN_SCOPE", 1250.0, -2.5, 4.5, 3, 1)
    assert a == b
    assert a.readiness_indicator == "REVISE"
    assert a.clash_points >= 35

    clean = compute_preliminary_risk_score("IN_SCOPE", 0.0, 6.0, 4.5, 2, 0)
    assert clean.total_score == 10
    assert clean.risk_level == "LOW"
    assert clean.readiness_indicator == "READY_TO_SUBMIT"


def test_excluded_phrase_absent_in_bl007_sources():
    repo_root = Path(__file__).resolve().parents[2]
    targets: List[Path] = [
        *list((repo_root / "backend" / "app" / "agents").glob("*.py")),
        repo_root / "backend" / "app" / "routes" / "ecrs.py",
        repo_root / "backend" / "app" / "services" / "workflow_service.py",
        repo_root / "frontend" / "src" / "components" / "EcrRole1Panel.jsx",
        repo_root / "frontend" / "src" / "pages" / "Role1EcrDetailPage.jsx",
        repo_root / "frontend" / "src" / "pages" / "DesignEngineerDashboard.jsx",
    ]
    for path in targets:
        content = path.read_text(encoding="utf-8")
        assert EXCLUDED_PHRASE not in content, f"Prohibited phrase found in {path}"
