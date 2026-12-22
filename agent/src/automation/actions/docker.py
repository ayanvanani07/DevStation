"""Docker and Compose workflow actions reusing Phase 9 services safely."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.automation.actions.base import ActionExecutionResult, ActionMetadata, WorkflowAction
from src.automation.context import ExecutionContext
from src.schema.docker_schema import ComposeActionRequest
from src.services import (
    docker_compose_service,
    docker_container_service,
    docker_environment_service,
)


class DockerStatusAction(WorkflowAction):
    metadata = ActionMetadata(
        action_type="docker.status",
        category="docker",
        display_name="Check Docker Engine Status",
        description="Verify Docker CLI, Compose availability, and daemon status without starting Docker Desktop.",
        sensitive=False,
        retryable=True,
        required_integrations=["docker"],
        config_schema={"type": "object", "properties": {}},
    )

    def execute(self, db: Session, config: Dict[str, Any], ctx: ExecutionContext, approved: bool = False) -> ActionExecutionResult:
        st = docker_environment_service.get_status()
        ok = st.daemon_running
        return ActionExecutionResult(
            success=ok,
            exit_code=0 if ok else 1,
            output_text=f"Docker Engine: {st.engine_status} (CLI {st.cli_version or 'missing'}, Compose {st.compose_version or 'missing'})",
            output_data={
                "engine_status": st.engine_status,
                "daemon_running": st.daemon_running,
                "active_context": st.active_context,
            },
            error_message=None if ok else (st.troubleshooting or f"Docker Engine is {st.engine_status}"),
        )


class DockerContainerInspectAction(WorkflowAction):
    metadata = ActionMetadata(
        action_type="docker.container_inspect",
        category="docker",
        display_name="Inspect Container & Logs",
        description="Inspect container state and bounded recent logs via Phase 9 Docker container service.",
        sensitive=False,
        retryable=True,
        required_integrations=["docker"],
        config_schema={
            "type": "object",
            "properties": {
                "container_id": {"type": "string"},
                "tail": {"type": "integer", "default": 50},
            },
            "required": ["container_id"],
        },
    )

    def execute(self, db: Session, config: Dict[str, Any], ctx: ExecutionContext, approved: bool = False) -> ActionExecutionResult:
        cid = str(config.get("container_id") or "").strip()
        if not cid:
            return ActionExecutionResult(success=False, exit_code=1, error_message="container_id is required.")
        try:
            detail = docker_container_service.inspect_container(cid)
            logs = docker_container_service.get_logs(cid, tail=max(10, min(int(config.get("tail") or 50), 500)))
            lines = "\n".join(logs.lines[:50])
            return ActionExecutionResult(
                success=True,
                exit_code=0,
                output_text=f"Container {detail.name} ({detail.state} / {detail.status})\n{lines}",
                output_data={"state": detail.state, "running": detail.running},
            )
        except HTTPException as exc:
            return ActionExecutionResult(success=False, exit_code=1, error_message=str(exc.detail))


class DockerComposeAction(WorkflowAction):
    metadata = ActionMetadata(
        action_type="docker.compose",
        category="docker",
        display_name="Manage Docker Compose Stack",
        description="Inspect or run Docker Compose operations (config, up, stop, restart, down) on registered project roots.",
        sensitive=False,
        retryable=False,
        required_integrations=["docker"],
        config_schema={
            "type": "object",
            "properties": {
                "project_id": {"type": "integer"},
                "operation": {"type": "string", "enum": ["inspect", "up", "stop", "restart", "down"]},
            },
            "required": ["operation"],
        },
    )

    def requires_approval(self, config: Dict[str, Any]) -> bool:
        return str(config.get("operation") or "").lower() == "down"

    def execute(self, db: Session, config: Dict[str, Any], ctx: ExecutionContext, approved: bool = False) -> ActionExecutionResult:
        pid = int(config.get("project_id") or ctx.project_id or 0)
        op = str(config.get("operation") or "inspect").lower()
        if not pid:
            return ActionExecutionResult(success=False, exit_code=1, error_message="project_id is required for Compose operations.")
        if op == "down" and not approved:
            return ActionExecutionResult(success=False, exit_code=1, error_message="docker.compose down requires explicit user approval.")
        try:
            if op == "inspect":
                det = docker_compose_service.inspect_compose_project(db, pid)
                return ActionExecutionResult(
                    success=True,
                    exit_code=0,
                    output_text=f"Compose '{det.compose_name}' ({len(det.services)} services) validated at {det.compose_file}.",
                    output_data={"compose_name": det.compose_name, "service_count": len(det.services)},
                )
            res = docker_compose_service.run_compose_operation(
                db,
                pid,
                op,
                ComposeActionRequest(confirm_action=True),
            )
            return ActionExecutionResult(
                success=res.success,
                exit_code=res.exit_code,
                output_text=res.output,
                output_data={"operation": op, "exit_code": res.exit_code},
                error_message=None if res.success else res.output,
            )
        except HTTPException as exc:
            return ActionExecutionResult(success=False, exit_code=1, error_message=str(exc.detail))
