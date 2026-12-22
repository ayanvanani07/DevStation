"""Workflow orchestration engine: CRUD, duplication, validation, templates, execution, approvals."""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session, selectinload

from database.connection import get_session_factory
from src.automation.approvals import decide_approval, list_approvals
from src.automation.events import workflow_event_service
from src.automation.executor import workflow_executor
from src.automation.registry import action_registry
from src.automation.scheduler import compute_next_trigger_time, workflow_scheduler
from src.automation.validator import (
    build_dry_run_preview,
    validate_existing_workflow,
    validate_workflow_payload,
)
from src.models.activity import Activity
from src.models.automation import (
    AutomationApproval,
    AutomationExecution,
    AutomationStep,
    AutomationStepExecution,
    AutomationTrigger,
    AutomationVariable,
    AutomationWorkflow,
)
from src.models.project import Project
from src.models.workspace import Workspace
from src.utils.secret_vault import delete_secret, store_secret

MAX_EXECUTION_HISTORY_PER_WORKFLOW = 100

STARTER_TEMPLATES: List[Dict[str, Any]] = [
    {
        "template_id": "quality_check",
        "name": "Quality Check",
        "description": "Run static linting, type checking, project tests, and coverage analysis.",
        "steps": [
            {"name": "Run Linter", "action_type": "quality.run_lint", "configuration": {}, "continue_on_failure": True},
            {"name": "Run Type Check", "action_type": "quality.run_typecheck", "configuration": {}, "continue_on_failure": True},
            {"name": "Run Test Suite", "action_type": "quality.run_tests", "configuration": {}},
            {"name": "Measure Coverage", "action_type": "quality.run_coverage", "configuration": {}, "continue_on_failure": True},
        ],
    },
    {
        "template_id": "pre_commit_checks",
        "name": "Pre-Commit Checks",
        "description": "Inspect Git working tree status, run linter, execute tests, and emit a summary notification.",
        "steps": [
            {"name": "Inspect Git Status", "action_type": "git.status", "configuration": {}},
            {"name": "Run Linter", "action_type": "quality.run_lint", "configuration": {}},
            {"name": "Run Test Suite", "action_type": "quality.run_tests", "configuration": {}},
            {"name": "Notify Summary", "action_type": "notification.emit", "configuration": {"title": "Pre-Commit Checks Passed", "message": "Repository checks completed for {{project.name}}.", "level": "info"}},
        ],
    },
    {
        "template_id": "start_local_docker_stack",
        "name": "Start Local Development Stack",
        "description": "Check Docker Engine status, validate Compose configuration, start Compose services, and inspect stack status.",
        "steps": [
            {"name": "Check Docker Engine", "action_type": "docker.status", "configuration": {}},
            {"name": "Validate Compose Config", "action_type": "docker.compose", "configuration": {"operation": "inspect"}},
            {"name": "Start Compose Stack", "action_type": "docker.compose", "configuration": {"operation": "up"}},
            {"name": "Verify Compose Status", "action_type": "docker.compose", "configuration": {"operation": "inspect"}},
        ],
    },
    {
        "template_id": "build_and_verify",
        "name": "Build and Verify",
        "description": "Check required runtime tools, run tests, run approved build preset, and report completion.",
        "steps": [
            {"name": "Check Runtime Tools", "action_type": "env.check_tools", "configuration": {"required_tools": ["python", "node"]}},
            {"name": "Run Tests", "action_type": "quality.run_tests", "configuration": {}},
            {"name": "Build Application", "action_type": "command.run_preset", "configuration": {"preset": "npm_build"}},
            {"name": "Emit Result Notification", "action_type": "notification.emit", "configuration": {"title": "Build Verified", "message": "Build and verification succeeded for {{project.name}}.", "level": "info"}},
        ],
    },
    {
        "template_id": "deployment_preparation",
        "name": "Deployment Preparation",
        "description": "Run tests, inspect Git status, review recent hosting deploy status, and pause for explicit deployment approval.",
        "steps": [
            {"name": "Run Test Suite", "action_type": "quality.run_tests", "configuration": {}},
            {"name": "Inspect Git Status", "action_type": "git.status", "configuration": {}},
            {"name": "Check Latest Deploy Status", "action_type": "hosting.deployment_status", "configuration": {}},
            {"name": "Trigger Production Deploy", "action_type": "hosting.trigger_deployment", "configuration": {"environment": "production"}, "requires_approval": True},
        ],
    },
    {
        "template_id": "env_health_audit",
        "name": "Development Environment Audit",
        "description": "Verify local environment runtimes and notify workspace (note: Phase 4 dev-server auto-launch remains Planned).",
        "steps": [
            {"name": "Verify Environment Health", "action_type": "env.check_tools", "configuration": {"required_tools": ["python", "git"]}},
            {"name": "Notify Environment Status", "action_type": "notification.emit", "configuration": {"title": "Environment Audit", "message": "Development environment verified.", "level": "info"}},
        ],
    },
]


def _get_workflow_or_404(db: Session, workflow_id: int) -> AutomationWorkflow:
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
    return wf


def _persist_children(db: Session, wf: AutomationWorkflow, steps: list, variables: list, triggers: list) -> None:
    # Delete old DPAPI secrets before replacing variables cleanly
    for old_var in wf.variables:
        if old_var.is_sensitive and old_var.credential_reference:
            delete_secret(db, old_var.credential_reference)
    wf.steps.clear()
    wf.variables.clear()
    wf.triggers.clear()
    db.flush()

    for idx, st in enumerate(steps):
        wf.steps.append(
            AutomationStep(
                name=st["name"].strip(),
                action_type=st["action_type"],
                configuration=st.get("configuration") or {},
                step_order=st.get("step_order") if st.get("step_order") is not None else idx,
                timeout_seconds=max(5, min(int(st.get("timeout_seconds") or 120), 900)),
                retry_configuration=st.get("retry_configuration") or {},
                continue_on_failure=bool(st.get("continue_on_failure", False)),
                requires_approval=bool(st.get("requires_approval", False)),
                enabled=bool(st.get("enabled", True)),
            )
        )

    for v in variables:
        is_sec = bool(v.get("is_sensitive", False))
        raw_val = v.get("value")
        cred_ref = None
        stored_val = None
        if is_sec and raw_val:
            cred_ref = store_secret(db, str(raw_val))
        elif not is_sec:
            stored_val = None if raw_val is None else str(raw_val)
        wf.variables.append(
            AutomationVariable(
                key=v["key"].strip(),
                value_type=str(v.get("value_type") or "text"),
                value=stored_val,
                is_sensitive=is_sec,
                credential_reference=cred_ref,
            )
        )

    for tr in triggers:
        ttype = str(tr["trigger_type"])
        tcfg = tr.get("configuration") or {}
        enabled = bool(tr.get("enabled", False))
        nxt = compute_next_trigger_time(ttype, tcfg) if (enabled and ttype in ("interval", "cron", "once")) else None
        wf.triggers.append(
            AutomationTrigger(
                trigger_type=ttype,
                configuration=tcfg,
                enabled=enabled,
                next_run_at=nxt,
            )
        )


def create_workflow(db: Session, payload: dict) -> AutomationWorkflow:
    errors = validate_workflow_payload(
        db,
        name=payload["name"],
        project_id=payload.get("project_id"),
        workspace_id=payload.get("workspace_id"),
        steps=payload.get("steps") or [],
        variables=payload.get("variables") or [],
        triggers=payload.get("triggers") or [],
    )
    if errors:
        raise HTTPException(status_code=400, detail=" | ".join(errors))

    existing = db.query(AutomationWorkflow).filter(AutomationWorkflow.name == payload["name"].strip()).first()
    if existing is not None:
        raise HTTPException(status_code=409, detail=f"Workflow named '{payload['name']}' already exists.")

    wf = AutomationWorkflow(
        name=payload["name"].strip(),
        description=payload.get("description"),
        project_id=payload.get("project_id"),
        workspace_id=payload.get("workspace_id"),
        enabled=bool(payload.get("enabled", True)),
    )
    db.add(wf)
    db.flush()
    _persist_children(
        db,
        wf,
        payload.get("steps") or [],
        payload.get("variables") or [],
        payload.get("triggers") or [],
    )
    db.add(
        Activity(
            entity_type="automation",
            entity_id=wf.id,
            project_id=wf.project_id,
            action="automation.workflow_created",
            message=f"Created automation workflow '{wf.name}'.",
        )
    )
    db.commit()
    return _get_workflow_or_404(db, wf.id)


def update_workflow(db: Session, workflow_id: int, payload: dict) -> AutomationWorkflow:
    wf = _get_workflow_or_404(db, workflow_id)
    errors = validate_workflow_payload(
        db,
        name=payload["name"],
        project_id=payload.get("project_id"),
        workspace_id=payload.get("workspace_id"),
        steps=payload.get("steps") or [],
        variables=payload.get("variables") or [],
        triggers=payload.get("triggers") or [],
    )
    if errors:
        raise HTTPException(status_code=400, detail=" | ".join(errors))

    conflict = (
        db.query(AutomationWorkflow)
        .filter(AutomationWorkflow.name == payload["name"].strip(), AutomationWorkflow.id != workflow_id)
        .first()
    )
    if conflict is not None:
        raise HTTPException(status_code=409, detail=f"Workflow named '{payload['name']}' already exists.")

    wf.name = payload["name"].strip()
    wf.description = payload.get("description")
    wf.project_id = payload.get("project_id")
    wf.workspace_id = payload.get("workspace_id")
    wf.enabled = bool(payload.get("enabled", True))
    _persist_children(
        db,
        wf,
        payload.get("steps") or [],
        payload.get("variables") or [],
        payload.get("triggers") or [],
    )
    db.commit()
    return _get_workflow_or_404(db, wf.id)


def duplicate_workflow(db: Session, workflow_id: int) -> AutomationWorkflow:
    orig = _get_workflow_or_404(db, workflow_id)
    base_name = f"{orig.name} (Copy)"
    candidate = base_name
    suffix = 2
    while db.query(AutomationWorkflow).filter(AutomationWorkflow.name == candidate).first() is not None:
        candidate = f"{orig.name} (Copy {suffix})"
        suffix += 1

    return create_workflow(
        db,
        {
            "name": candidate,
            "description": orig.description,
            "project_id": orig.project_id,
            "workspace_id": orig.workspace_id,
            "enabled": orig.enabled,
            "steps": [
                {
                    "name": s.name,
                    "action_type": s.action_type,
                    "configuration": s.configuration or {},
                    "step_order": s.step_order,
                    "timeout_seconds": s.timeout_seconds,
                    "retry_configuration": s.retry_configuration or {},
                    "continue_on_failure": s.continue_on_failure,
                    "requires_approval": s.requires_approval,
                    "enabled": s.enabled,
                }
                for s in orig.steps
            ],
            "variables": [
                {
                    "key": v.key,
                    "value_type": v.value_type,
                    "value": "" if v.is_sensitive else v.value,
                    "is_sensitive": v.is_sensitive,
                }
                for v in orig.variables
            ],
            "triggers": [],  # Never auto-copy enabled schedules/triggers onto duplicates
        },
    )


def delete_workflow(db: Session, workflow_id: int) -> dict:
    wf = _get_workflow_or_404(db, workflow_id)
    for var in wf.variables:
        if var.is_sensitive and var.credential_reference:
            delete_secret(db, var.credential_reference)
    db.delete(wf)
    db.commit()
    return {"deleted": True, "workflow_id": workflow_id}


def execute_workflow(
    db: Session,
    workflow_id: int,
    *,
    trigger_source: str = "manual",
    async_run: bool = False,
) -> AutomationExecution:
    wf = _get_workflow_or_404(db, workflow_id)
    if not wf.enabled:
        raise HTTPException(status_code=400, detail=f"Workflow '{wf.name}' is disabled.")

    errors = validate_existing_workflow(db, wf)
    if errors:
        raise HTTPException(status_code=400, detail=" | ".join(errors))

    workflow_executor.reserve_execution_slot(wf.id)
    exec_row = AutomationExecution(
        workflow_id=wf.id,
        project_id=wf.project_id,
        workspace_id=wf.workspace_id,
        trigger_source=trigger_source,
        status="Queued",
        started_at=datetime.now(timezone.utc),
    )
    db.add(exec_row)
    db.flush()

    for idx, step in enumerate(sorted(wf.steps, key=lambda s: s.step_order)):
        db.add(
            AutomationStepExecution(
                execution_id=exec_row.id,
                step_id=step.id,
                step_name=step.name,
                action_type=step.action_type,
                step_order=idx,
                status="Pending",
            )
        )

    # Retention cap per workflow
    overflow = [
        row[0]
        for row in (
            db.query(AutomationExecution.id)
            .filter(AutomationExecution.workflow_id == wf.id)
            .order_by(AutomationExecution.started_at.desc(), AutomationExecution.id.desc())
            .offset(MAX_EXECUTION_HISTORY_PER_WORKFLOW)
            .all()
        )
    ]
    if overflow:
        db.query(AutomationExecution).filter(AutomationExecution.id.in_(overflow)).delete(
            synchronize_session=False
        )

    db.commit()
    exec_id = exec_row.id

    if async_run:
        t = threading.Thread(target=workflow_executor.run_execution, args=(exec_id,), daemon=True)
        t.start()
    else:
        workflow_executor.run_execution(exec_id)
        db.expire_all()

    return (
        db.query(AutomationExecution)
        .options(
            selectinload(AutomationExecution.step_executions),
            selectinload(AutomationExecution.approvals),
        )
        .filter(AutomationExecution.id == exec_id)
        .first()
    )


def dispatch_from_background(workflow_id: int, trigger_source: str) -> None:
    """Dispatcher callback invoked by WorkflowScheduler & WorkflowEventService."""
    SessionLocal = get_session_factory()
    with SessionLocal() as db:
        execute_workflow(db, workflow_id, trigger_source=trigger_source, async_run=True)


workflow_scheduler.set_dispatcher(dispatch_from_background)
workflow_event_service.set_dispatcher(dispatch_from_background)


def retry_execution(db: Session, execution_id: int, async_run: bool = False) -> AutomationExecution:
    prev = db.query(AutomationExecution).filter(AutomationExecution.id == execution_id).first()
    if prev is None:
        raise HTTPException(status_code=404, detail=f"Execution {execution_id} not found.")
    return execute_workflow(db, prev.workflow_id, trigger_source="retry", async_run=async_run)


def approve_and_resume(db: Session, approval_id: int, note: Optional[str] = None, async_run: bool = False) -> AutomationApproval:
    approval = decide_approval(db, approval_id, approve=True, note=note)
    exec_id = approval.execution_id
    step_exec_id = approval.step_execution_id

    if async_run:
        t = threading.Thread(
            target=workflow_executor.run_execution,
            kwargs={"execution_id": exec_id, "approved_step_execution_id": step_exec_id},
            daemon=True,
        )
        t.start()
    else:
        workflow_executor.run_execution(exec_id, approved_step_execution_id=step_exec_id)
        db.expire_all()
        approval = db.query(AutomationApproval).filter(AutomationApproval.id == approval_id).first()
        assert approval is not None
    return approval


def install_starter_template(
    db: Session,
    template_id: str,
    *,
    project_id: Optional[int] = None,
    name: Optional[str] = None,
) -> AutomationWorkflow:
    tpl = next((t for t in STARTER_TEMPLATES if t["template_id"] == template_id), None)
    if tpl is None:
        raise HTTPException(status_code=404, detail=f"Starter template '{template_id}' not found.")

    desired_name = (name or tpl["name"]).strip()
    candidate = desired_name
    counter = 2
    while db.query(AutomationWorkflow).filter(AutomationWorkflow.name == candidate).first() is not None:
        candidate = f"{desired_name} ({counter})"
        counter += 1

    # Never auto-run when installing templates
    return create_workflow(
        db,
        {
            "name": candidate,
            "description": tpl["description"],
            "project_id": project_id,
            "enabled": True,
            "steps": tpl["steps"],
            "variables": [],
            "triggers": [],
        },
    )
