"""Central step-by-step workflow executor with approvals, bounded retries, timeouts, and cancellation."""

from __future__ import annotations

import threading
import time
from datetime import datetime, timezone
from typing import Dict, Optional

from sqlalchemy.orm import Session, selectinload

from database.connection import get_session_factory
from src.automation.context import ExecutionContext, StepOutputRecord
from src.automation.registry import action_registry
from src.automation.variables import (
    VariableValidationError,
    load_workflow_variables,
    redact_automation_text,
    redact_dict_for_display,
    resolve_config_variables,
)
from src.core.ws_events import ws_event_hub
from src.models.activity import Activity
from src.models.automation import (
    AutomationApproval,
    AutomationExecution,
    AutomationStepExecution,
    AutomationWorkflow,
)
from src.models.project import Project
from src.models.workspace import Workspace

MAX_STEP_OUTPUT_CHARS = 32_000
MAX_CONCURRENT_EXECUTIONS = 4


class WorkflowExecutor:
    """Executes workflows safely step-by-step with concurrency, cancellation, and approval pauses."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._active_executions: Dict[int, ExecutionContext] = {}
        self._running_workflow_ids: set[int] = set()

    def is_execution_active(self, execution_id: int) -> bool:
        with self._lock:
            return execution_id in self._active_executions

    def cancel_execution(self, db: Session, execution_id: int) -> AutomationExecution:
        exec_row = (
            db.query(AutomationExecution)
            .options(selectinload(AutomationExecution.step_executions))
            .filter(AutomationExecution.id == execution_id)
            .first()
        )
        if exec_row is None:
            from fastapi import HTTPException

            raise HTTPException(status_code=404, detail=f"Execution {execution_id} not found.")

        if exec_row.status in ("Completed", "Failed", "Cancelled"):
            from fastapi import HTTPException

            raise HTTPException(status_code=409, detail=f"Execution {execution_id} already finished as '{exec_row.status}'.")

        with self._lock:
            ctx = self._active_executions.get(execution_id)
            if ctx is not None:
                ctx.cancel_event.set()

        exec_row.status = "Cancelled"
        exec_row.completed_at = datetime.now(timezone.utc)
        exec_row.error_summary = "Cancelled by user."
        if exec_row.started_at:
            st = exec_row.started_at if exec_row.started_at.tzinfo else exec_row.started_at.replace(tzinfo=timezone.utc)
            exec_row.duration = round((datetime.now(timezone.utc) - st).total_seconds(), 3)

        for st_exec in exec_row.step_executions:
            if st_exec.status in ("Pending", "Running", "Waiting for Approval"):
                st_exec.status = "Cancelled"
                st_exec.completed_at = datetime.now(timezone.utc)

        db.query(AutomationApproval).filter(
            AutomationApproval.execution_id == execution_id,
            AutomationApproval.status == "Pending",
        ).update({"status": "Expired", "decided_at": datetime.now(timezone.utc)})

        db.commit()
        db.refresh(exec_row)
        ws_event_hub.publish(
            "automation.execution_cancelled",
            {"execution_id": exec_row.id, "workflow_id": exec_row.workflow_id},
        )
        return exec_row

    def reserve_execution_slot(self, workflow_id: int) -> None:
        from fastapi import HTTPException

        with self._lock:
            if workflow_id in self._running_workflow_ids:
                raise HTTPException(
                    status_code=409,
                    detail=f"Workflow {workflow_id} already has an active running execution.",
                )
            if len(self._active_executions) >= MAX_CONCURRENT_EXECUTIONS:
                raise HTTPException(
                    status_code=429,
                    detail="Maximum concurrent workflow execution limit reached.",
                )
            self._running_workflow_ids.add(workflow_id)

    def release_workflow_slot(self, workflow_id: int, execution_id: int) -> None:
        with self._lock:
            self._running_workflow_ids.discard(workflow_id)
            self._active_executions.pop(execution_id, None)

    def run_execution(
        self,
        execution_id: int,
        *,
        resume_step_execution_id: Optional[int] = None,
        approved_step_execution_id: Optional[int] = None,
    ) -> None:
        """Execute pending steps sequentially in an isolated SQLAlchemy session."""
        SessionLocal = get_session_factory()
        exec_row_wf_id = 0

        with SessionLocal() as db:
            exec_row = (
                db.query(AutomationExecution)
                .options(selectinload(AutomationExecution.step_executions))
                .filter(AutomationExecution.id == execution_id)
                .first()
            )
            if exec_row is None:
                return
            exec_row_wf_id = exec_row.workflow_id
            workflow = (
                db.query(AutomationWorkflow)
                .options(
                    selectinload(AutomationWorkflow.steps),
                    selectinload(AutomationWorkflow.variables),
                )
                .filter(AutomationWorkflow.id == exec_row.workflow_id)
                .first()
            )
            if workflow is None:
                exec_row.status = "Failed"
                exec_row.error_summary = "Workflow record no longer exists."
                db.commit()
                return

            project = db.query(Project).filter(Project.id == exec_row.project_id).first() if exec_row.project_id else None
            workspace = db.query(Workspace).filter(Workspace.id == exec_row.workspace_id).first() if exec_row.workspace_id else None
            resolved_vars, secret_vals = load_workflow_variables(db, workflow.variables)

            ctx = ExecutionContext(
                workflow_id=workflow.id,
                workflow_name=workflow.name,
                execution_id=exec_row.id,
                trigger_source=exec_row.trigger_source,
                started_at=exec_row.started_at,
                project_id=project.id if project else None,
                project_name=project.name if project else None,
                project_path=project.path if project else None,
                workspace_id=workspace.id if workspace else None,
                workspace_name=workspace.name if workspace else None,
                variables=resolved_vars,
                secret_values=secret_vals,
            )

            with self._lock:
                self._running_workflow_ids.add(workflow.id)
                self._active_executions[exec_row.id] = ctx

            exec_row.status = "Running"
            db.commit()
            ws_event_hub.publish(
                "automation.execution_started",
                {"execution_id": exec_row.id, "workflow_id": workflow.id, "workflow_name": workflow.name},
            )

            steps_by_id = {s.id: s for s in workflow.steps}
            step_execs = sorted(exec_row.step_executions, key=lambda se: se.step_order)

            # Rehydrate prior step outputs when resuming from an approved step
            for se in step_execs:
                if se.status == "Completed":
                    slug = ctx.to_step_slug(se.step_name, se.step_order)
                    ctx.step_outputs[slug] = StepOutputRecord(
                        status=se.status,
                        exit_code=se.exit_code,
                        stdout=se.output_reference or "",
                        data=se.output_data or {},
                    )

            try:
                overall_failed = False
                for se in step_execs:
                    db.refresh(exec_row)
                    if exec_row.status == "Cancelled" or ctx.cancel_event.is_set():
                        se.status = "Cancelled"
                        db.commit()
                        return

                    if se.status in ("Completed", "Skipped"):
                        continue

                    step_def = steps_by_id.get(se.step_id) if se.step_id else None
                    if step_def is not None and not step_def.enabled:
                        se.status = "Skipped"
                        se.completed_at = datetime.now(timezone.utc)
                        db.commit()
                        continue

                    if not action_registry.is_registered(se.action_type):
                        se.status = "Failed"
                        se.error_message = f"Unregistered action_type '{se.action_type}'."
                        se.completed_at = datetime.now(timezone.utc)
                        overall_failed = True
                        db.commit()
                        break

                    action = action_registry.get(se.action_type)
                    raw_cfg = (step_def.configuration if step_def else {}) or {}

                    try:
                        resolved_cfg = resolve_config_variables(raw_cfg, ctx)
                    except VariableValidationError as exc:
                        se.status = "Failed"
                        se.error_message = str(exc)
                        se.completed_at = datetime.now(timezone.utc)
                        overall_failed = True
                        db.commit()
                        break

                    step_needs_approval = bool(
                        (step_def and step_def.requires_approval) or action.requires_approval(resolved_cfg)
                    )
                    is_explicitly_approved = approved_step_execution_id == se.id

                    if step_needs_approval and not is_explicitly_approved:
                        se.status = "Waiting for Approval"
                        exec_row.status = "Waiting for Approval"
                        safe_params = redact_dict_for_display(resolved_cfg, secret_vals)
                        summary = f"{workflow.name} -> {se.step_name} ({se.action_type})"
                        approval = AutomationApproval(
                            execution_id=exec_row.id,
                            step_execution_id=se.id,
                            workflow_id=workflow.id,
                            step_id=se.step_id,
                            action_type=se.action_type,
                            action_summary=summary,
                            action_parameters=safe_params,
                            status="Pending",
                        )
                        db.add(approval)
                        db.add(
                            Activity(
                                entity_type="automation",
                                entity_id=exec_row.id,
                                project_id=ctx.project_id,
                                action="automation.approval_requested",
                                message=f"Paused execution #{exec_row.id} awaiting approval for '{se.step_name}'.",
                            )
                        )
                        db.commit()
                        db.refresh(approval)
                        ws_event_hub.publish(
                            "automation.approval_requested",
                            {
                                "execution_id": exec_row.id,
                                "approval_id": approval.id,
                                "step_name": se.step_name,
                                "action_summary": summary,
                            },
                        )
                        return

                    # Execute step (with configured limited retries ONLY if action is retryable)
                    retry_cfg = (step_def.retry_configuration if step_def else {}) or {}
                    max_retries = (
                        max(0, min(int(retry_cfg.get("max_retries") or 0), 3))
                        if action.metadata.retryable
                        else 0
                    )
                    delay_sec = max(0.0, min(float(retry_cfg.get("delay_seconds") or 0), 10.0))

                    se.status = "Running"
                    se.started_at = datetime.now(timezone.utc)
                    db.commit()
                    ws_event_hub.publish(
                        "automation.step_updated",
                        {"execution_id": exec_row.id, "step_id": se.id, "status": "Running"},
                    )

                    result = None
                    for attempt in range(max_retries + 1):
                        if ctx.cancel_event.is_set():
                            break
                        result = action.execute(
                            db,
                            resolved_cfg,
                            ctx,
                            approved=(step_needs_approval and is_explicitly_approved),
                        )
                        if result.success or attempt >= max_retries:
                            break
                        if delay_sec > 0:
                            time.sleep(delay_sec)

                    if ctx.cancel_event.is_set():
                        se.status = "Cancelled"
                        se.completed_at = datetime.now(timezone.utc)
                        exec_row.status = "Cancelled"
                        exec_row.completed_at = datetime.now(timezone.utc)
                        db.commit()
                        return

                    assert result is not None
                    se.completed_at = datetime.now(timezone.utc)
                    se.exit_code = result.exit_code
                    masked_out = redact_automation_text(result.output_text, secret_vals)
                    se.output_reference = masked_out[:MAX_STEP_OUTPUT_CHARS]
                    se.output_data = redact_dict_for_display(result.output_data, secret_vals)
                    se.error_message = (
                        redact_automation_text(result.error_message, secret_vals)
                        if result.error_message
                        else None
                    )
                    se.status = "Completed" if result.success else "Failed"

                    slug = ctx.to_step_slug(se.step_name, se.step_order)
                    ctx.step_outputs[slug] = StepOutputRecord(
                        status=se.status,
                        exit_code=se.exit_code,
                        stdout=se.output_reference or "",
                        stderr=se.error_message or "",
                        data=se.output_data or {},
                    )
                    db.commit()
                    ws_event_hub.publish(
                        "automation.step_updated",
                        {"execution_id": exec_row.id, "step_id": se.id, "status": se.status},
                    )

                    if not result.success and not (step_def and step_def.continue_on_failure):
                        overall_failed = True
                        exec_row.error_summary = se.error_message or f"Step '{se.step_name}' failed."
                        break

                now = datetime.now(timezone.utc)
                exec_row.completed_at = now
                st = exec_row.started_at if exec_row.started_at.tzinfo else exec_row.started_at.replace(tzinfo=timezone.utc)
                exec_row.duration = round((now - st).total_seconds(), 3)
                exec_row.status = "Failed" if overall_failed else "Completed"
                db.add(
                    Activity(
                        entity_type="automation",
                        entity_id=exec_row.id,
                        project_id=ctx.project_id,
                        action=f"automation.execution_{exec_row.status.lower()}",
                        message=f"Workflow '{workflow.name}' execution #{exec_row.id} finished as {exec_row.status}.",
                    )
                )
                db.commit()
                ws_event_hub.publish(
                    "automation.execution_completed",
                    {
                        "execution_id": exec_row.id,
                        "workflow_id": workflow.id,
                        "status": exec_row.status,
                        "duration": exec_row.duration,
                    },
                )
            finally:
                self.release_workflow_slot(exec_row_wf_id, execution_id)


workflow_executor = WorkflowExecutor()
