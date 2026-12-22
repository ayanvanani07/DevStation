"""FastAPI routes for Phase 12 Workflow Automation (/api/v1/automation)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from database.connection import get_db
from src.automation import delete_workflow, workflow_event_service
from src.schema.automation_schema import (
    ApprovalDecisionRequest,
    AutomationApprovalSchema,
    AutomationExecutionSchema,
    AutomationTriggerInput,
    AutomationTriggerSchema,
    AutomationWorkflowPayload,
    AutomationWorkflowSchema,
    EmitEventRequest,
    ExecuteWorkflowRequest,
    TemplateInstallRequest,
)
from src.services import automation_service

router = APIRouter(prefix="/automation", tags=["Workflow Automation"])


@router.get("/dashboard")
def get_automation_dashboard(db: Session = Depends(get_db)) -> Dict[str, Any]:
    return automation_service.get_dashboard_summary(db)


# --- Workflows ---

@router.get("/workflows", response_model=List[AutomationWorkflowSchema])
def list_workflows(
    project_id: Optional[int] = Query(default=None),
    enabled: Optional[bool] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[AutomationWorkflowSchema]:
    return automation_service.list_workflows(db, project_id=project_id, enabled=enabled, search=search)


@router.post("/workflows", response_model=AutomationWorkflowSchema, status_code=201)
def create_workflow(
    payload: AutomationWorkflowPayload,
    db: Session = Depends(get_db),
) -> AutomationWorkflowSchema:
    return automation_service.create_workflow_dto(db, payload)


@router.get("/workflows/{workflow_id}", response_model=AutomationWorkflowSchema)
def get_workflow(workflow_id: int, db: Session = Depends(get_db)) -> AutomationWorkflowSchema:
    return automation_service.get_workflow_detail(db, workflow_id)


@router.put("/workflows/{workflow_id}", response_model=AutomationWorkflowSchema)
def update_workflow(
    workflow_id: int,
    payload: AutomationWorkflowPayload,
    db: Session = Depends(get_db),
) -> AutomationWorkflowSchema:
    return automation_service.update_workflow_dto(db, workflow_id, payload)


@router.delete("/workflows/{workflow_id}")
def remove_workflow(workflow_id: int, db: Session = Depends(get_db)) -> dict:
    return delete_workflow(db, workflow_id)


@router.post("/workflows/{workflow_id}/duplicate", response_model=AutomationWorkflowSchema, status_code=201)
def duplicate_workflow(workflow_id: int, db: Session = Depends(get_db)) -> AutomationWorkflowSchema:
    return automation_service.duplicate_workflow_dto(db, workflow_id)


@router.post("/workflows/{workflow_id}/validate")
def validate_workflow(workflow_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    return automation_service.validate_workflow_dto(db, workflow_id)


@router.post("/workflows/{workflow_id}/dry-run")
def dry_run_workflow(workflow_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    return automation_service.dry_run_workflow_dto(db, workflow_id)


# --- Executions ---

@router.post("/workflows/{workflow_id}/execute", response_model=AutomationExecutionSchema, status_code=201)
def execute_workflow(
    workflow_id: int,
    payload: ExecuteWorkflowRequest,
    db: Session = Depends(get_db),
) -> AutomationExecutionSchema:
    return automation_service.execute_workflow_dto(db, workflow_id, payload)


@router.get("/executions", response_model=List[AutomationExecutionSchema])
def list_executions(
    workflow_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> List[AutomationExecutionSchema]:
    return automation_service.list_executions_dto(db, workflow_id=workflow_id, status=status, limit=limit)


@router.get("/executions/{execution_id}", response_model=AutomationExecutionSchema)
def get_execution(execution_id: int, db: Session = Depends(get_db)) -> AutomationExecutionSchema:
    return automation_service.get_execution_dto(db, execution_id)


@router.post("/executions/{execution_id}/cancel", response_model=AutomationExecutionSchema)
def cancel_execution(execution_id: int, db: Session = Depends(get_db)) -> AutomationExecutionSchema:
    return automation_service.cancel_execution_dto(db, execution_id)


@router.post("/executions/{execution_id}/retry", response_model=AutomationExecutionSchema, status_code=201)
def retry_execution(
    execution_id: int,
    async_run: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> AutomationExecutionSchema:
    return automation_service.retry_execution_dto(db, execution_id, async_run=async_run)


# --- Actions ---

@router.get("/actions")
def list_actions() -> List[Dict[str, Any]]:
    return automation_service.list_actions_metadata()


@router.get("/actions/{action_type}/schema")
def get_action_schema(action_type: str) -> Dict[str, Any]:
    return automation_service.get_action_schema(action_type)


# --- Triggers & Events ---

@router.get("/events")
def list_supported_events() -> List[Dict[str, str]]:
    return automation_service.list_events_catalog()


@router.post("/events/emit")
def emit_automation_event(payload: EmitEventRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    count = workflow_event_service.emit_event(
        db,
        payload.event_name,
        project_id=payload.project_id,
        metadata=payload.metadata,
    )
    return {"emitted": payload.event_name, "triggered_workflows": count}


@router.get("/triggers", response_model=List[AutomationTriggerSchema])
def list_triggers(db: Session = Depends(get_db)) -> List[AutomationTriggerSchema]:
    return automation_service.list_triggers_dto(db)


@router.post("/workflows/{workflow_id}/triggers", response_model=AutomationTriggerSchema, status_code=201)
def create_trigger(
    workflow_id: int,
    payload: AutomationTriggerInput,
    db: Session = Depends(get_db),
) -> AutomationTriggerSchema:
    return automation_service.create_trigger_dto(db, workflow_id, payload)


@router.put("/triggers/{trigger_id}", response_model=AutomationTriggerSchema)
def update_trigger(
    trigger_id: int,
    payload: AutomationTriggerInput,
    db: Session = Depends(get_db),
) -> AutomationTriggerSchema:
    return automation_service.update_trigger_dto(db, trigger_id, payload)


@router.delete("/triggers/{trigger_id}")
def delete_trigger(trigger_id: int, db: Session = Depends(get_db)) -> dict:
    return automation_service.delete_trigger_dto(db, trigger_id)


@router.post("/triggers/{trigger_id}/enable", response_model=AutomationTriggerSchema)
def enable_trigger(trigger_id: int, db: Session = Depends(get_db)) -> AutomationTriggerSchema:
    return automation_service.toggle_trigger_dto(db, trigger_id, True)


@router.post("/triggers/{trigger_id}/disable", response_model=AutomationTriggerSchema)
def disable_trigger(trigger_id: int, db: Session = Depends(get_db)) -> AutomationTriggerSchema:
    return automation_service.toggle_trigger_dto(db, trigger_id, False)


# --- Approvals ---

@router.get("/approvals", response_model=List[AutomationApprovalSchema])
def list_approvals(
    status: Optional[str] = Query(default=None),
    workflow_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[AutomationApprovalSchema]:
    return automation_service.list_approvals_dto(db, status=status, workflow_id=workflow_id)


@router.post("/approvals/{approval_id}/approve", response_model=AutomationApprovalSchema)
def approve_action(
    approval_id: int,
    payload: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
) -> AutomationApprovalSchema:
    return automation_service.approve_dto(db, approval_id, payload)


@router.post("/approvals/{approval_id}/reject", response_model=AutomationApprovalSchema)
def reject_action(
    approval_id: int,
    payload: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
) -> AutomationApprovalSchema:
    return automation_service.reject_dto(db, approval_id, payload)


# --- Templates ---

@router.get("/templates")
def list_templates() -> List[Dict[str, Any]]:
    return automation_service.list_templates_catalog()


@router.post("/templates/{template_id}/install", response_model=AutomationWorkflowSchema, status_code=201)
def install_template(
    template_id: str,
    payload: TemplateInstallRequest,
    db: Session = Depends(get_db),
) -> AutomationWorkflowSchema:
    return automation_service.install_template_dto(db, template_id, payload)
