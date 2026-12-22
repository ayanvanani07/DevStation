"""Workflow configuration validation and dry-run preview builder."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from src.automation.context import ExecutionContext
from src.automation.registry import action_registry
from src.automation.scheduler import compute_next_trigger_time, validate_cron_expression
from src.automation.variables import (
    load_workflow_variables,
    redact_dict_for_display,
    validate_variable_key,
    validate_variable_references,
)
from src.models.automation import AutomationWorkflow
from src.models.project import Project
from src.models.workspace import Workspace

ALLOWED_TRIGGER_TYPES = {"manual", "interval", "once", "cron", "event"}
ALLOWED_EVENTS = {
    "quality.run_completed",
    "git.action_completed",
    "hosting.deployment_updated",
    "documentation.saved",
    "automation.manual_event",
}


def validate_workflow_payload(
    db: Session,
    *,
    name: str,
    project_id: Optional[int],
    workspace_id: Optional[int],
    steps: List[Dict[str, Any]],
    variables: List[Dict[str, Any]],
    triggers: List[Dict[str, Any]],
) -> List[str]:
    """Validate workflow metadata, context, actions, variable expressions, and triggers."""
    errors: List[str] = []

    if not (name or "").strip():
        errors.append("Workflow name cannot be empty.")

    if project_id is not None and db.query(Project).filter(Project.id == project_id).first() is None:
        errors.append(f"Referenced project {project_id} does not exist.")

    if workspace_id is not None and db.query(Workspace).filter(Workspace.id == workspace_id).first() is None:
        errors.append(f"Referenced workspace {workspace_id} does not exist.")

    var_keys: List[str] = []
    for var in variables:
        try:
            k = validate_variable_key(str(var.get("key") or ""))
            if k in var_keys:
                errors.append(f"Duplicate workflow variable key '{k}'.")
            var_keys.append(k)
        except Exception as exc:
            errors.append(str(exc))

    if not steps:
        errors.append("Workflow must define at least one step.")

    for idx, step in enumerate(steps):
        action_type = str(step.get("action_type") or "")
        step_name = str(step.get("name") or f"Step {idx + 1}")
        if not action_registry.is_registered(action_type):
            errors.append(f"Step '{step_name}': unregistered or disallowed action_type '{action_type}'.")
            continue

        action = action_registry.get(action_type)
        cfg = step.get("configuration") or {}
        if not isinstance(cfg, dict):
            errors.append(f"Step '{step_name}': configuration must be an object.")
            continue

        errors.extend(validate_variable_references(cfg, var_keys))

        retry_cfg = step.get("retry_configuration") or {}
        max_retries = int(retry_cfg.get("max_retries") or 0) if isinstance(retry_cfg, dict) else 0
        if max_retries > 3:
            errors.append(f"Step '{step_name}': max_retries cannot exceed 3.")
        if max_retries > 0 and not action.metadata.retryable:
            errors.append(
                f"Step '{step_name}': retries are forbidden on action '{action_type}' due to non-idempotent side effects."
            )

    for trig in triggers:
        ttype = str(trig.get("trigger_type") or "")
        if ttype not in ALLOWED_TRIGGER_TYPES:
            errors.append(f"Unsupported trigger_type '{ttype}'.")
            continue
        tcfg = trig.get("configuration") or {}
        if ttype == "cron":
            try:
                validate_cron_expression(str(tcfg.get("cron") or ""))
            except ValueError as exc:
                errors.append(f"Invalid cron trigger: {exc}")
        elif ttype in ("interval", "once"):
            try:
                compute_next_trigger_time(ttype, tcfg)
            except Exception as exc:
                errors.append(f"Invalid schedule trigger: {exc}")
        elif ttype == "event":
            ev = str(tcfg.get("event_name") or "")
            if ev not in ALLOWED_EVENTS:
                errors.append(f"Unsupported event subscription '{ev}'.")

    return errors


def validate_existing_workflow(db: Session, workflow: AutomationWorkflow) -> List[str]:
    return validate_workflow_payload(
        db,
        name=workflow.name,
        project_id=workflow.project_id,
        workspace_id=workflow.workspace_id,
        steps=[
            {
                "name": s.name,
                "action_type": s.action_type,
                "configuration": s.configuration or {},
                "retry_configuration": s.retry_configuration or {},
            }
            for s in workflow.steps
        ],
        variables=[{"key": v.key} for v in workflow.variables],
        triggers=[
            {"trigger_type": t.trigger_type, "configuration": t.configuration or {}}
            for t in workflow.triggers
        ],
    )


def build_dry_run_preview(db: Session, workflow: AutomationWorkflow) -> Dict[str, Any]:
    """Generate a non-executing dry-run plan detailing affected targets, integrations, and approval gates."""
    errors = validate_existing_workflow(db, workflow)
    project = db.query(Project).filter(Project.id == workflow.project_id).first() if workflow.project_id else None
    workspace = db.query(Workspace).filter(Workspace.id == workflow.workspace_id).first() if workflow.workspace_id else None

    resolved_vars, secret_vals = load_workflow_variables(db, workflow.variables)
    ctx = ExecutionContext(
        workflow_id=workflow.id,
        workflow_name=workflow.name,
        execution_id=0,
        trigger_source="dry_run",
        started_at=datetime.now(timezone.utc),
        project_id=project.id if project else None,
        project_name=project.name if project else None,
        project_path=project.path if project else None,
        workspace_id=workspace.id if workspace else None,
        workspace_name=workspace.name if workspace else None,
        variables=resolved_vars,
        secret_values=secret_vals,
    )

    step_previews: List[Dict[str, Any]] = []
    integrations: set[str] = set()
    approval_count = 0

    for step in sorted(workflow.steps, key=lambda s: s.step_order):
        if not action_registry.is_registered(step.action_type):
            step_previews.append(
                {
                    "step_name": step.name,
                    "action_type": step.action_type,
                    "enabled": step.enabled,
                    "valid": False,
                    "error": f"Unregistered action '{step.action_type}'",
                }
            )
            continue

        action = action_registry.get(step.action_type)
        cfg = redact_dict_for_display(step.configuration or {}, secret_vals)
        desc = action.describe_dry_run(cfg, ctx)
        needs_approval = bool(step.requires_approval or action.requires_approval(step.configuration or {}))
        desc["requires_approval"] = needs_approval
        desc["step_name"] = step.name
        desc["enabled"] = step.enabled
        desc["step_order"] = step.step_order
        step_previews.append(desc)

        if step.enabled:
            integrations.update(desc.get("required_integrations") or [])
            if needs_approval:
                approval_count += 1

    return {
        "workflow_id": workflow.id,
        "workflow_name": workflow.name,
        "valid": len(errors) == 0,
        "validation_errors": errors,
        "project_name": project.name if project else None,
        "workspace_name": workspace.name if workspace else None,
        "required_integrations": sorted(integrations),
        "approval_gates_count": approval_count,
        "steps": step_previews,
        "executed": False,
    }
