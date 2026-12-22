"""Hosting and deployment workflow actions reusing Phase 8 deployment_service."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.automation.actions.base import ActionExecutionResult, ActionMetadata, WorkflowAction
from src.automation.context import ExecutionContext
from src.schema.hosting_schema import TriggerDeploymentRequest
from src.services import deployment_service


class HostingDeploymentStatusAction(WorkflowAction):
    metadata = ActionMetadata(
        action_type="hosting.deployment_status",
        category="hosting",
        display_name="Check Hosting Deployment Status",
        description="Inspect recent Phase 8 deployments for a hosted project.",
        sensitive=False,
        retryable=True,
        required_integrations=["hosting"],
        config_schema={"type": "object", "properties": {"hosted_project_id": {"type": "integer"}}},
    )

    def execute(self, db: Session, config: Dict[str, Any], ctx: ExecutionContext, approved: bool = False) -> ActionExecutionResult:
        hp_id = int(config["hosted_project_id"]) if config.get("hosted_project_id") else None
        items = deployment_service.list_deployments(db, project_id=hp_id, limit=5)
        if not items:
            return ActionExecutionResult(
                success=True,
                exit_code=0,
                output_text="No deployment records found yet.",
                output_data={"count": 0},
            )
        latest = items[0]
        return ActionExecutionResult(
            success=True,
            exit_code=0,
            output_text=f"Latest deployment #{latest.id} ({latest.environment}): {latest.deployment_status} [{latest.provider}]",
            output_data={"latest_status": latest.deployment_status, "deployment_id": latest.id},
        )


class HostingTriggerDeployAction(WorkflowAction):
    metadata = ActionMetadata(
        action_type="hosting.trigger_deployment",
        category="hosting",
        display_name="Trigger Hosting Deployment",
        description="Deploy a hosted project via Phase 8 provider adapter (ALWAYS requires explicit approval).",
        sensitive=True,
        retryable=False,
        required_integrations=["hosting"],
        config_schema={
            "type": "object",
            "properties": {
                "hosted_project_id": {"type": "integer"},
                "branch": {"type": "string"},
                "environment": {"type": "string", "default": "production"},
            },
            "required": ["hosted_project_id"],
        },
    )

    def requires_approval(self, config: Dict[str, Any]) -> bool:
        return True

    def execute(self, db: Session, config: Dict[str, Any], ctx: ExecutionContext, approved: bool = False) -> ActionExecutionResult:
        if not approved:
            return ActionExecutionResult(
                success=False,
                exit_code=1,
                error_message="Production and automated hosting deployments strictly require explicit user approval.",
            )
        hp_id = int(config.get("hosted_project_id") or 0)
        if not hp_id:
            return ActionExecutionResult(success=False, exit_code=1, error_message="hosted_project_id is required.")
        try:
            dep = deployment_service.trigger_deployment(
                db,
                hp_id,
                TriggerDeploymentRequest(
                    branch=config.get("branch"),
                    environment=str(config.get("environment") or "production"),
                    confirm_deploy=True,
                ),
            )
            return ActionExecutionResult(
                success=True,
                exit_code=0,
                output_text=f"Triggered deployment #{dep.id} ({dep.environment}) -> {dep.deployment_status} {dep.deployment_url or ''}",
                output_data={"deployment_id": dep.id, "status": dep.deployment_status},
            )
        except HTTPException as exc:
            return ActionExecutionResult(success=False, exit_code=1, error_message=str(exc.detail))
