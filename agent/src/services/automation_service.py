"""Service facade serializing Phase 12 Automation models into safe API schemas."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session, selectinload

from src.automation import (
    EVENT_CATALOG,
    STARTER_TEMPLATES,
    action_registry,
    approve_and_resume,
    build_dry_run_preview,
    compute_next_trigger_time,
    create_workflow,
    decide_approval,
    delete_workflow,
    duplicate_workflow,
    execute_workflow,
    install_starter_template,
    list_approvals,
    retry_execution,
    update_workflow,
    validate_cron_expression,
    validate_existing_workflow,
    workflow_event_service,
    workflow_executor,
    workflow_scheduler,
)
from src.automation.validator import ALLOWED_EVENTS, ALLOWED_TRIGGER_TYPES
from src.models.automation import (
    AutomationApproval,
    AutomationExecution,
    AutomationTrigger,
    AutomationWorkflow,
)
from src.models.project import Project
from src.models.workspace import Workspace
from src.schema.automation_schema import (
    ApprovalDecisionRequest,
    AutomationApprovalSchema,
    AutomationExecutionSchema,
    AutomationStepExecutionSchema,
    AutomationStepSchema,
    AutomationTriggerInput,
    AutomationTriggerSchema,
    AutomationVariableSchema,
    AutomationWorkflowPayload,
    AutomationWorkflowSchema,
    ExecuteWorkflowRequest,
    TemplateInstallRequest,
)


def _serialize_workflow(db: Session, wf: AutomationWorkflow) -> AutomationWorkflowSchema:
    proj_name = db.query(Project.name).filter(Project.id == wf.project_id).scalar() if wf.project_id else None
    ws_name = db.query(Workspace.name).filter(Workspace.id == wf.workspace_id).scalar() if wf.workspace_id else None
    last_status = (
        db.query(AutomationExecution.status)
        .filter(AutomationExecution.workflow_id == wf.id)
        .order_by(AutomationExecution.started_at.desc(), AutomationExecution.id.desc())
        .limit(1)
        .scalar()
    )
    return AutomationWorkflowSchema(
        id=wf.id,
        name=wf.name,
        description=wf.description,
        project_id=wf.project_id,
        project_name=proj_name,
        workspace_id=wf.workspace_id,
        workspace_name=ws_name,
        enabled=wf.enabled,
        created_at=wf.created_at,
        updated_at=wf.updated_at,
        steps=[AutomationStepSchema.model_validate(s) for s in sorted(wf.steps, key=lambda x: x.step_order)],
        variables=[
            AutomationVariableSchema(
                id=v.id,
                workflow_id=v.workflow_id,
                key=v.key,
                value_type=v.value_type,
                value="••••••••" if v.is_sensitive else v.value,
                is_sensitive=v.is_sensitive,
                has_secret=bool(v.credential_reference),
            )
            for v in wf.variables
        ],
        triggers=[
            AutomationTriggerSchema(
                id=t.id,
                workflow_id=t.workflow_id,
                workflow_name=wf.name,
                trigger_type=t.trigger_type,
                configuration=t.configuration or {},
                enabled=t.enabled,
                next_run_at=t.next_run_at,
                last_triggered_at=t.last_triggered_at,
            )
            for t in wf.triggers
        ],
        last_execution_status=last_status,
    )


def _serialize_approval(app: AutomationApproval, wf_names: Dict[int, str]) -> AutomationApprovalSchema:
    return AutomationApprovalSchema(
        id=app.id,
        execution_id=app.execution_id,
        step_execution_id=app.step_execution_id,
        workflow_id=app.workflow_id,
        workflow_name=wf_names.get(app.workflow_id),
        step_id=app.step_id,
        action_type=app.action_type,
        action_summary=app.action_summary,
        action_parameters=app.action_parameters or {},
        status=app.status,
        decision_note=app.decision_note,
        requested_at=app.requested_at,
        decided_at=app.decided_at,
    )


def _serialize_execution(
    ex: AutomationExecution,
    wf_names: Dict[int, str],
    proj_names: Dict[int, str],
) -> AutomationExecutionSchema:
    return AutomationExecutionSchema(
        id=ex.id,
        workflow_id=ex.workflow_id,
        workflow_name=wf_names.get(ex.workflow_id),
        project_id=ex.project_id,
        project_name=proj_names.get(ex.project_id) if ex.project_id else None,
        workspace_id=ex.workspace_id,
        trigger_source=ex.trigger_source,
        status=ex.status,
        started_at=ex.started_at,
        completed_at=ex.completed_at,
        duration=ex.duration,
        error_summary=ex.error_summary,
        step_executions=[
            AutomationStepExecutionSchema.model_validate(se)
            for se in sorted(ex.step_executions or [], key=lambda x: x.step_order)
        ],
        approvals=[_serialize_approval(a, wf_names) for a in (ex.approvals or [])],
    )


def list_workflows(
    db: Session,
    project_id: Optional[int] = None,
    enabled: Optional[bool] = None,
    search: Optional[str] = None,
) -> List[AutomationWorkflowSchema]:
    query = db.query(AutomationWorkflow).options(
        selectinload(AutomationWorkflow.steps),
        selectinload(AutomationWorkflow.triggers),
        selectinload(AutomationWorkflow.variables),
    )
    if project_id is not None:
        query = query.filter(AutomationWorkflow.project_id == project_id)
    if enabled is not None:
        query = query.filter(AutomationWorkflow.enabled.is_(enabled))
    if search and search.strip():
        pat = f"%{search.strip()}%"
        query = query.filter((AutomationWorkflow.name.ilike(pat)) | (AutomationWorkflow.description.ilike(pat)))
    rows = query.order_by(AutomationWorkflow.updated_at.desc()).all()
    return [_serialize_workflow(db, wf) for wf in rows]


def get_workflow_detail(db: Session, workflow_id: int) -> AutomationWorkflowSchema:
    wf = (
        db.query(AutomationWorkflow)
        .options(
            selectinload(AutomationWorkflow.steps),
            selectinload(AutomationWorkflow.triggers),
            selectinload(AutomationWorkflow.variables),
        )
        .filter(AutomationWorkflow.id == workflow_id)
        .first()
    )
    if wf is None:
        raise HTTPException(status_code=404, detail=f"Workflow {workflow_id} not found.")
    return _serialize_workflow(db, wf)


def create_workflow_dto(db: Session, payload: AutomationWorkflowPayload) -> AutomationWorkflowSchema:
    wf = create_workflow(db, payload.model_dump())
    return _serialize_workflow(db, wf)


def update_workflow_dto(db: Session, workflow_id: int, payload: AutomationWorkflowPayload) -> AutomationWorkflowSchema:
    wf = update_workflow(db, workflow_id, payload.model_dump())
    return _serialize_workflow(db, wf)


def duplicate_workflow_dto(db: Session, workflow_id: int) -> AutomationWorkflowSchema:
    wf = duplicate_workflow(db, workflow_id)
    return _serialize_workflow(db, wf)


def validate_workflow_dto(db: Session, workflow_id: int) -> Dict[str, Any]:
    wf = (
        db.query(AutomationWorkflow)
        .options(
            selectinload(AutomationWorkflow.steps),
            selectinload(AutomationWorkflow.triggers),
            selectinload(AutomationWorkflow.variables),
        )
        .filter(AutomationWorkflow.id == workflow_id)
        .first()
    )
    if wf is None:
        raise HTTPException(status_code=404, detail=f"Workflow {workflow_id} not found.")
    errs = validate_existing_workflow(db, wf)
    return {"workflow_id": wf.id, "valid": len(errs) == 0, "errors": errs}


def dry_run_workflow_dto(db: Session, workflow_id: int) -> Dict[str, Any]:
    wf = (
        db.query(AutomationWorkflow)
        .options(
            selectinload(AutomationWorkflow.steps),
            selectinload(AutomationWorkflow.triggers),
            selectinload(AutomationWorkflow.variables),
        )
        .filter(AutomationWorkflow.id == workflow_id)
        .first()
    )
    if wf is None:
        raise HTTPException(status_code=404, detail=f"Workflow {workflow_id} not found.")
    return build_dry_run_preview(db, wf)


def execute_workflow_dto(db: Session, workflow_id: int, payload: ExecuteWorkflowRequest) -> AutomationExecutionSchema:
    ex = execute_workflow(db, workflow_id, trigger_source=payload.trigger_source, async_run=payload.async_run)
    wf_names = {w.id: w.name for w in db.query(AutomationWorkflow.id, AutomationWorkflow.name).all()}
    proj_names = {p.id: p.name for p in db.query(Project.id, Project.name).all()}
    return _serialize_execution(ex, wf_names, proj_names)


def list_executions_dto(
    db: Session,
    workflow_id: Optional[int] = None,
    status: Optional[str] = None,
    limit: int = 50,
) -> List[AutomationExecutionSchema]:
    query = db.query(AutomationExecution).options(
        selectinload(AutomationExecution.step_executions),
        selectinload(AutomationExecution.approvals),
    )
    if workflow_id is not None:
        query = query.filter(AutomationExecution.workflow_id == workflow_id)
    if status:
        query = query.filter(AutomationExecution.status == status)
    rows = query.order_by(AutomationExecution.started_at.desc(), AutomationExecution.id.desc()).limit(limit).all()
    wf_names = {w.id: w.name for w in db.query(AutomationWorkflow.id, AutomationWorkflow.name).all()}
    proj_names = {p.id: p.name for p in db.query(Project.id, Project.name).all()}
    return [_serialize_execution(r, wf_names, proj_names) for r in rows]


def get_execution_dto(db: Session, execution_id: int) -> AutomationExecutionSchema:
    ex = (
        db.query(AutomationExecution)
        .options(
            selectinload(AutomationExecution.step_executions),
            selectinload(AutomationExecution.approvals),
        )
        .filter(AutomationExecution.id == execution_id)
        .first()
    )
    if ex is None:
        raise HTTPException(status_code=404, detail=f"Execution {execution_id} not found.")
    wf_names = {w.id: w.name for w in db.query(AutomationWorkflow.id, AutomationWorkflow.name).all()}
    proj_names = {p.id: p.name for p in db.query(Project.id, Project.name).all()}
    return _serialize_execution(ex, wf_names, proj_names)


def cancel_execution_dto(db: Session, execution_id: int) -> AutomationExecutionSchema:
    ex = workflow_executor.cancel_execution(db, execution_id)
    wf_names = {w.id: w.name for w in db.query(AutomationWorkflow.id, AutomationWorkflow.name).all()}
    proj_names = {p.id: p.name for p in db.query(Project.id, Project.name).all()}
    return _serialize_execution(ex, wf_names, proj_names)


def retry_execution_dto(db: Session, execution_id: int, async_run: bool = False) -> AutomationExecutionSchema:
    ex = retry_execution(db, execution_id, async_run=async_run)
    wf_names = {w.id: w.name for w in db.query(AutomationWorkflow.id, AutomationWorkflow.name).all()}
    proj_names = {p.id: p.name for p in db.query(Project.id, Project.name).all()}
    return _serialize_execution(ex, wf_names, proj_names)


# --- Triggers ---

def list_triggers_dto(db: Session) -> List[AutomationTriggerSchema]:
    rows = db.query(AutomationTrigger).order_by(AutomationTrigger.id.desc()).all()
    wf_names = {w.id: w.name for w in db.query(AutomationWorkflow.id, AutomationWorkflow.name).all()}
    return [
        AutomationTriggerSchema(
            id=t.id,
            workflow_id=t.workflow_id,
            workflow_name=wf_names.get(t.workflow_id),
            trigger_type=t.trigger_type,
            configuration=t.configuration or {},
            enabled=t.enabled,
            next_run_at=t.next_run_at,
            last_triggered_at=t.last_triggered_at,
        )
        for t in rows
    ]


def _validate_trigger_config(trigger_type: str, config: dict) -> None:
    if trigger_type not in ALLOWED_TRIGGER_TYPES:
        raise HTTPException(status_code=400, detail=f"Unsupported trigger_type '{trigger_type}'.")
    if trigger_type == "cron":
        try:
            validate_cron_expression(str(config.get("cron") or ""))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    elif trigger_type in ("interval", "once"):
        try:
            compute_next_trigger_time(trigger_type, config)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    elif trigger_type == "event":
        ev = str(config.get("event_name") or "")
        if ev not in ALLOWED_EVENTS:
            raise HTTPException(status_code=400, detail=f"Unsupported event subscription '{ev}'.")


def create_trigger_dto(db: Session, workflow_id: int, payload: AutomationTriggerInput) -> AutomationTriggerSchema:
    wf = db.query(AutomationWorkflow).filter(AutomationWorkflow.id == workflow_id).first()
    if wf is None:
        raise HTTPException(status_code=404, detail=f"Workflow {workflow_id} not found.")
    _validate_trigger_config(payload.trigger_type, payload.configuration)
    nxt = (
        compute_next_trigger_time(payload.trigger_type, payload.configuration)
        if (payload.enabled and payload.trigger_type in ("interval", "cron", "once"))
        else None
    )
    trig = AutomationTrigger(
        workflow_id=workflow_id,
        trigger_type=payload.trigger_type,
        configuration=payload.configuration,
        enabled=payload.enabled,
        next_run_at=nxt,
    )
    db.add(trig)
    db.commit()
    db.refresh(trig)
    return AutomationTriggerSchema(
        id=trig.id,
        workflow_id=trig.workflow_id,
        workflow_name=wf.name,
        trigger_type=trig.trigger_type,
        configuration=trig.configuration or {},
        enabled=trig.enabled,
        next_run_at=trig.next_run_at,
        last_triggered_at=trig.last_triggered_at,
    )


def update_trigger_dto(db: Session, trigger_id: int, payload: AutomationTriggerInput) -> AutomationTriggerSchema:
    trig = db.query(AutomationTrigger).filter(AutomationTrigger.id == trigger_id).first()
    if trig is None:
        raise HTTPException(status_code=404, detail=f"Trigger {trigger_id} not found.")
    _validate_trigger_config(payload.trigger_type, payload.configuration)
    trig.trigger_type = payload.trigger_type
    trig.configuration = payload.configuration
    trig.enabled = payload.enabled
    trig.next_run_at = (
        compute_next_trigger_time(payload.trigger_type, payload.configuration)
        if (payload.enabled and payload.trigger_type in ("interval", "cron", "once"))
        else None
    )
    db.commit()
    db.refresh(trig)
    wf_name = db.query(AutomationWorkflow.name).filter(AutomationWorkflow.id == trig.workflow_id).scalar()
    return AutomationTriggerSchema(
        id=trig.id,
        workflow_id=trig.workflow_id,
        workflow_name=wf_name,
        trigger_type=trig.trigger_type,
        configuration=trig.configuration or {},
        enabled=trig.enabled,
        next_run_at=trig.next_run_at,
        last_triggered_at=trig.last_triggered_at,
    )


def toggle_trigger_dto(db: Session, trigger_id: int, enabled: bool) -> AutomationTriggerSchema:
    trig = db.query(AutomationTrigger).filter(AutomationTrigger.id == trigger_id).first()
    if trig is None:
        raise HTTPException(status_code=404, detail=f"Trigger {trigger_id} not found.")
    trig.enabled = enabled
    trig.next_run_at = (
        compute_next_trigger_time(trig.trigger_type, trig.configuration or {})
        if (enabled and trig.trigger_type in ("interval", "cron", "once"))
        else None
    )
    db.commit()
    db.refresh(trig)
    wf_name = db.query(AutomationWorkflow.name).filter(AutomationWorkflow.id == trig.workflow_id).scalar()
    return AutomationTriggerSchema(
        id=trig.id,
        workflow_id=trig.workflow_id,
        workflow_name=wf_name,
        trigger_type=trig.trigger_type,
        configuration=trig.configuration or {},
        enabled=trig.enabled,
        next_run_at=trig.next_run_at,
        last_triggered_at=trig.last_triggered_at,
    )


def delete_trigger_dto(db: Session, trigger_id: int) -> dict:
    trig = db.query(AutomationTrigger).filter(AutomationTrigger.id == trigger_id).first()
    if trig is None:
        raise HTTPException(status_code=404, detail=f"Trigger {trigger_id} not found.")
    db.delete(trig)
    db.commit()
    return {"deleted": True, "trigger_id": trigger_id}


def list_approvals_dto(
    db: Session, status: Optional[str] = None, workflow_id: Optional[int] = None
) -> List[AutomationApprovalSchema]:
    wf_names = {w.id: w.name for w in db.query(AutomationWorkflow.id, AutomationWorkflow.name).all()}
    return [_serialize_approval(a, wf_names) for a in list_approvals(db, status=status, workflow_id=workflow_id)]


def approve_dto(db: Session, approval_id: int, payload: ApprovalDecisionRequest) -> AutomationApprovalSchema:
    app = approve_and_resume(db, approval_id, note=payload.note, async_run=payload.async_run)
    wf_names = {w.id: w.name for w in db.query(AutomationWorkflow.id, AutomationWorkflow.name).all()}
    return _serialize_approval(app, wf_names)


def reject_dto(db: Session, approval_id: int, payload: ApprovalDecisionRequest) -> AutomationApprovalSchema:
    app = decide_approval(db, approval_id, approve=False, note=payload.note)
    wf_names = {w.id: w.name for w in db.query(AutomationWorkflow.id, AutomationWorkflow.name).all()}
    return _serialize_approval(app, wf_names)


def install_template_dto(db: Session, template_id: str, payload: TemplateInstallRequest) -> AutomationWorkflowSchema:
    wf = install_starter_template(db, template_id, project_id=payload.project_id, name=payload.name)
    return _serialize_workflow(db, wf)


def get_dashboard_summary(db: Session) -> Dict[str, Any]:
    workflows = list_workflows(db)
    executions = list_executions_dto(db, limit=12)
    pending_approvals = list_approvals_dto(db, status="Pending")
    triggers = list_triggers_dto(db)
    upcoming = [t for t in triggers if t.enabled and t.next_run_at is not None]
    upcoming.sort(key=lambda t: t.next_run_at)

    return {
        "scheduler_running": workflow_scheduler.is_running(),
        "total_workflows": len(workflows),
        "enabled_workflows": sum(1 for w in workflows if w.enabled),
        "running_executions": sum(1 for e in executions if e.status in ("Running", "Queued")),
        "failed_executions": sum(1 for e in executions if e.status == "Failed"),
        "pending_approvals_count": len(pending_approvals),
        "recent_executions": executions,
        "pending_approvals": pending_approvals,
        "upcoming_schedules": upcoming[:10],
    }


def list_actions_metadata() -> List[Dict[str, Any]]:
    return [
        {
            "action_type": m.action_type,
            "category": m.category,
            "display_name": m.display_name,
            "description": m.description,
            "sensitive": m.sensitive,
            "retryable": m.retryable,
            "required_integrations": m.required_integrations,
            "config_schema": m.config_schema,
        }
        for m in action_registry.list_metadata()
    ]


def get_action_schema(action_type: str) -> Dict[str, Any]:
    try:
        m = action_registry.get(action_type).metadata
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "action_type": m.action_type,
        "category": m.category,
        "display_name": m.display_name,
        "description": m.description,
        "sensitive": m.sensitive,
        "retryable": m.retryable,
        "required_integrations": m.required_integrations,
        "config_schema": m.config_schema,
    }


def list_templates_catalog() -> List[Dict[str, Any]]:
    return STARTER_TEMPLATES


def list_events_catalog() -> List[Dict[str, str]]:
    return EVENT_CATALOG
