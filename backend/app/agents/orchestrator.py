import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.cad_bom_agent import CadBomAgent
from app.agents.change_request_agent import (
    ChangeRequestAgent,
    GoogleAdkRunner,
    LocalChangeRequestRunner,
    StructuredModelRunner,
)
from app.agents.cost_risk_agent import CostRiskAgent, LocalCostRiskRunner
from app.agents.manufacturing_agent import LocalManufacturingRunner, ManufacturingAgent
from app.agents.schemas import CadBomOutput, ChangeRequestOutput
from app.agents.supplier_agent import LocalSupplierRunner, SupplierAgent
from app.core.config import Settings
from app.models.document import Document
from app.models.ecr_workflow import AgentRun, EcrRecord
from app.services.cad_service import CadService
from app.services.rag_retriever import RagContextPort
from app.services.workflow_service import EcrStatus, transition_ecr


class AgentOrchestrator:
    """Runs Role 1 (BL-007) and Role 2 (BL-008) agents sequentially with audit & rollback."""

    def __init__(
        self,
        settings: Settings,
        cad_service: CadService,
        rag_retriever: RagContextPort,
        cr_runner: Optional[StructuredModelRunner] = None,
        supplier_runner: Optional[StructuredModelRunner] = None,
        mfg_runner: Optional[StructuredModelRunner] = None,
        cost_risk_runner: Optional[StructuredModelRunner] = None,
        max_retries: int = 2,
    ) -> None:
        self._settings = settings
        self._rag_retriever = rag_retriever
        self._cad_service = cad_service

        def _pick_runner(
            injected: Optional[StructuredModelRunner],
            local_cls: Any,
        ) -> StructuredModelRunner:
            if injected is not None:
                return injected
            if settings.is_dev:
                return local_cls()
            return GoogleAdkRunner(
                model_name=settings.VERTEX_AI_MODEL,
                project=settings.GOOGLE_CLOUD_PROJECT,
                location=settings.VERTEX_AI_LOCATION,
            )

        self._cr_agent = ChangeRequestAgent(
            runner=_pick_runner(cr_runner, LocalChangeRequestRunner),
            max_retries=max_retries,
        )
        self._cad_bom_agent = CadBomAgent(
            cad_service=cad_service,
            rag_retriever=rag_retriever,
        )
        self._supplier_agent = SupplierAgent(
            runner=_pick_runner(supplier_runner, LocalSupplierRunner),
            rag_retriever=rag_retriever,
            max_retries=max_retries,
        )
        self._manufacturing_agent = ManufacturingAgent(
            runner=_pick_runner(mfg_runner, LocalManufacturingRunner),
            rag_retriever=rag_retriever,
            max_retries=max_retries,
        )
        self._cost_risk_agent = CostRiskAgent(
            runner=_pick_runner(cost_risk_runner, LocalCostRiskRunner),
            rag_retriever=rag_retriever,
            max_retries=max_retries,
        )

    def run_role1(
        self,
        db: Session,
        ecr: EcrRecord,
        actor_username: str,
        actor_role: str,
    ) -> Tuple[AgentRun, AgentRun]:
        """Execute Change Request Agent -> CAD/BOM Agent with atomic rollback on error."""
        previous_status = ecr.status
        rollback_status = (
            EcrStatus.RETURNED_TO_DESIGN_ENGINEER.value
            if previous_status == EcrStatus.RETURNED_TO_DESIGN_ENGINEER.value
            else EcrStatus.DRAFT.value
        )

        # Validate & enter ROLE1_RUNNING (rejects illegal jumps / double clicks with 409/403)
        transition_ecr(
            db=db,
            ecr=ecr,
            to_status=EcrStatus.ROLE1_RUNNING.value,
            actor_username=actor_username,
            actor_role=actor_role,
            comment=f"Role 1 analysis started for revision v{ecr.revision}.",
        )
        db.commit()
        db.refresh(ecr)

        doc_text = ""
        doc_filename: Optional[str] = None
        if ecr.active_document_id:
            doc = db.get(Document, ecr.active_document_id)
            if doc and not doc.is_deleted:
                doc_text = doc.extracted_text or ""
                doc_filename = doc.filename

        cr_input_snapshot: Dict[str, Any] = {
            "ecr_id": ecr.id,
            "ecr_number": ecr.ecr_number,
            "revision": ecr.revision,
            "title": ecr.title,
            "description": ecr.description,
            "part_id": ecr.part_id,
            "requested_part_name": ecr.requested_part_name,
            "document_id": ecr.active_document_id,
            "document_filename": doc_filename,
            "document_text": doc_text[:12000],
            "proposed_parameters": dict(ecr.proposed_parameters_json or {}),
        }

        current_agent_name = self._cr_agent.agent_name
        current_model_name = self._cr_agent.model_name
        current_snapshot = cr_input_snapshot
        try:
            # Step 1: Change Request Agent
            cr_output, cr_latency_ms, cr_tokens = self._cr_agent.run(cr_input_snapshot)
            cr_run = AgentRun(
                id=str(uuid.uuid4()),
                ecr_id=ecr.id,
                revision=ecr.revision,
                pipeline_stage="ROLE1",
                agent_name=self._cr_agent.agent_name,
                status="SUCCEEDED",
                model_name=self._cr_agent.model_name,
                input_snapshot_json=cr_input_snapshot,
                output_json=cr_output.model_dump(),
                error_message=None,
                latency_ms=cr_latency_ms,
                token_usage_json=cr_tokens,
                triggered_by=actor_username,
                created_at=datetime.now(timezone.utc),
            )
            db.add(cr_run)
            db.flush()

            # Step 2: CAD/BOM Agent
            current_agent_name = self._cad_bom_agent.agent_name
            current_model_name = self._cad_bom_agent.model_name
            cad_output, cad_snapshot, cad_latency_ms, cad_tokens = self._cad_bom_agent.run(
                db=db,
                role=actor_role,
                cr_output=cr_output,
                proposed_parameters=dict(ecr.proposed_parameters_json or {}),
            )
            current_snapshot = cad_snapshot
            cad_run = AgentRun(
                id=str(uuid.uuid4()),
                ecr_id=ecr.id,
                revision=ecr.revision,
                pipeline_stage="ROLE1",
                agent_name=self._cad_bom_agent.agent_name,
                status="SUCCEEDED",
                model_name=self._cad_bom_agent.model_name,
                input_snapshot_json=cad_snapshot,
                output_json=cad_output.model_dump(),
                error_message=None,
                latency_ms=cad_latency_ms,
                token_usage_json=cad_tokens,
                triggered_by=actor_username,
                created_at=datetime.now(timezone.utc),
            )
            db.add(cad_run)

            # Persist rolled-up Role 1 metadata on ECR record
            ecr.scope_status = cr_output.scope_status
            if cr_output.target_part_id:
                ecr.part_id = cr_output.target_part_id
            if cr_output.target_part_name:
                ecr.requested_part_name = cr_output.target_part_name
            if cad_output.cad_metrics.analysis_id:
                ecr.active_analysis_id = cad_output.cad_metrics.analysis_id
            if cad_output.cad_metrics.parameters_applied:
                ecr.proposed_parameters_json = dict(cad_output.cad_metrics.parameters_applied)
            ecr.preliminary_risk_score = cad_output.preliminary_risk_score
            ecr.preliminary_risk_level = cad_output.risk_level
            ecr.readiness_indicator = cad_output.readiness_indicator
            ecr.preliminary_risk_breakdown_json = cad_output.risk_breakdown.model_dump()

            transition_ecr(
                db=db,
                ecr=ecr,
                to_status=EcrStatus.ROLE1_READY.value,
                actor_username=actor_username,
                actor_role=actor_role,
                comment=(
                    f"Role 1 completed (risk={cad_output.preliminary_risk_score}/100 "
                    f"{cad_output.risk_level}, readiness={cad_output.readiness_indicator})."
                ),
            )
            db.commit()
            db.refresh(cr_run)
            db.refresh(cad_run)
            db.refresh(ecr)
            return cr_run, cad_run

        except Exception as exc:
            failed_run = AgentRun(
                id=str(uuid.uuid4()),
                ecr_id=ecr.id,
                revision=ecr.revision,
                pipeline_stage="ROLE1",
                agent_name=current_agent_name,
                status="FAILED",
                model_name=current_model_name,
                input_snapshot_json=current_snapshot,
                output_json=None,
                error_message=str(exc)[:2000],
                latency_ms=0,
                token_usage_json={"prompt_tokens": 0, "output_tokens": 0, "total_tokens": 0},
                triggered_by=actor_username,
                created_at=datetime.now(timezone.utc),
            )
            db.add(failed_run)
            transition_ecr(
                db=db,
                ecr=ecr,
                to_status=rollback_status,
                actor_username=actor_username,
                actor_role=actor_role,
                comment=f"Role 1 failed and rolled back: {str(exc)[:300]}",
                allow_system_rollback=True,
            )
            db.commit()
            raise

    def run_role2(
        self,
        db: Session,
        ecr: EcrRecord,
        actor_username: str,
        actor_role: str,
    ) -> Tuple[AgentRun, AgentRun, AgentRun]:
        """Execute Supplier Agent + Manufacturing Agent -> Cost & Risk Agent (BL-008)."""
        previous_status = ecr.status

        # Validate & require latest Role 1 outputs before starting Role 2
        latest_cr_run = db.scalar(
            select(AgentRun)
            .where(
                AgentRun.ecr_id == ecr.id,
                AgentRun.agent_name == "change_request_agent",
                AgentRun.status == "SUCCEEDED",
            )
            .order_by(AgentRun.created_at.desc())
            .limit(1)
        )
        latest_cad_run = db.scalar(
            select(AgentRun)
            .where(
                AgentRun.ecr_id == ecr.id,
                AgentRun.agent_name == "cad_bom_agent",
                AgentRun.status == "SUCCEEDED",
            )
            .order_by(AgentRun.created_at.desc())
            .limit(1)
        )
        if not latest_cr_run or not latest_cad_run or not latest_cr_run.output_json or not latest_cad_run.output_json:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Role 1 analysis outputs are required before running Role 2 agents.",
            )

        cr_output = ChangeRequestOutput.model_validate(latest_cr_run.output_json)
        cad_output = CadBomOutput.model_validate(latest_cad_run.output_json)

        transition_ecr(
            db=db,
            ecr=ecr,
            to_status=EcrStatus.ROLE2_RUNNING.value,
            actor_username=actor_username,
            actor_role=actor_role,
            comment=f"Role 2 analysis started for revision v{ecr.revision}.",
        )
        db.commit()
        db.refresh(ecr)

        current_agent_name = self._supplier_agent.agent_name
        current_model_name = self._supplier_agent.model_name
        current_snapshot: Dict[str, Any] = {
            "ecr_id": ecr.id,
            "revision": ecr.revision,
            "part_id": ecr.part_id,
        }
        try:
            # Step 1: Supplier Agent
            sup_output, sup_snapshot, sup_latency_ms, sup_tokens = self._supplier_agent.run(
                db=db,
                role=actor_role,
                cr_output=cr_output,
                cad_output=cad_output,
            )
            current_snapshot = sup_snapshot
            sup_run = AgentRun(
                id=str(uuid.uuid4()),
                ecr_id=ecr.id,
                revision=ecr.revision,
                pipeline_stage="ROLE2",
                agent_name=self._supplier_agent.agent_name,
                status="SUCCEEDED",
                model_name=self._supplier_agent.model_name,
                input_snapshot_json=sup_snapshot,
                output_json=sup_output.model_dump(),
                error_message=None,
                latency_ms=sup_latency_ms,
                token_usage_json=sup_tokens,
                triggered_by=actor_username,
                created_at=datetime.now(timezone.utc),
            )
            db.add(sup_run)
            db.flush()

            # Step 2: Manufacturing Agent
            current_agent_name = self._manufacturing_agent.agent_name
            current_model_name = self._manufacturing_agent.model_name
            mfg_output, mfg_snapshot, mfg_latency_ms, mfg_tokens = self._manufacturing_agent.run(
                db=db,
                role=actor_role,
                cr_output=cr_output,
                cad_output=cad_output,
            )
            current_snapshot = mfg_snapshot
            mfg_run = AgentRun(
                id=str(uuid.uuid4()),
                ecr_id=ecr.id,
                revision=ecr.revision,
                pipeline_stage="ROLE2",
                agent_name=self._manufacturing_agent.agent_name,
                status="SUCCEEDED",
                model_name=self._manufacturing_agent.model_name,
                input_snapshot_json=mfg_snapshot,
                output_json=mfg_output.model_dump(),
                error_message=None,
                latency_ms=mfg_latency_ms,
                token_usage_json=mfg_tokens,
                triggered_by=actor_username,
                created_at=datetime.now(timezone.utc),
            )
            db.add(mfg_run)
            db.flush()

            # Step 3: Cost & Risk Agent (deterministic calculator + forced-HOLD rule)
            current_agent_name = self._cost_risk_agent.agent_name
            current_model_name = self._cost_risk_agent.model_name
            cost_output, cost_snapshot, cost_latency_ms, cost_tokens = self._cost_risk_agent.run(
                db=db,
                role=actor_role,
                cr_output=cr_output,
                cad_output=cad_output,
                supplier_output=sup_output,
                mfg_output=mfg_output,
            )
            current_snapshot = cost_snapshot
            cost_run = AgentRun(
                id=str(uuid.uuid4()),
                ecr_id=ecr.id,
                revision=ecr.revision,
                pipeline_stage="ROLE2",
                agent_name=self._cost_risk_agent.agent_name,
                status="SUCCEEDED",
                model_name=self._cost_risk_agent.model_name,
                input_snapshot_json=cost_snapshot,
                output_json=cost_output.model_dump(),
                error_message=None,
                latency_ms=cost_latency_ms,
                token_usage_json=cost_tokens,
                triggered_by=actor_username,
                created_at=datetime.now(timezone.utc),
            )
            db.add(cost_run)

            transition_ecr(
                db=db,
                ecr=ecr,
                to_status=EcrStatus.ROLE2_READY.value,
                actor_username=actor_username,
                actor_role=actor_role,
                comment=(
                    f"Role 2 completed (risk={cost_output.risk_score}/100 "
                    f"{cost_output.risk_level}, rec={cost_output.recommendation}, "
                    f"cost=${cost_output.total_one_time_cost_usd:,.2f})."
                ),
            )
            db.commit()
            db.refresh(sup_run)
            db.refresh(mfg_run)
            db.refresh(cost_run)
            db.refresh(ecr)
            return sup_run, mfg_run, cost_run

        except Exception as exc:
            failed_run = AgentRun(
                id=str(uuid.uuid4()),
                ecr_id=ecr.id,
                revision=ecr.revision,
                pipeline_stage="ROLE2",
                agent_name=current_agent_name,
                status="FAILED",
                model_name=current_model_name,
                input_snapshot_json=current_snapshot,
                output_json=None,
                error_message=str(exc)[:2000],
                latency_ms=0,
                token_usage_json={"prompt_tokens": 0, "output_tokens": 0, "total_tokens": 0},
                triggered_by=actor_username,
                created_at=datetime.now(timezone.utc),
            )
            db.add(failed_run)
            transition_ecr(
                db=db,
                ecr=ecr,
                to_status=previous_status,
                actor_username=actor_username,
                actor_role=actor_role,
                comment=f"Role 2 failed and rolled back: {str(exc)[:300]}",
                allow_system_rollback=True,
            )
            db.commit()
            raise
