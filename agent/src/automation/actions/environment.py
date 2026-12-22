"""Environment manager step actions (reuses Phase 3 environment_service)."""

from __future__ import annotations

from typing import Any, Dict, List

from sqlalchemy.orm import Session

from src.automation.actions.base import ActionExecutionResult, ActionMetadata, WorkflowAction
from src.automation.context import ExecutionContext
from src.services.environment_service import environment_service


class EnvironmentCheckToolsAction(WorkflowAction):
    metadata = ActionMetadata(
        action_type="env.check_tools",
        category="environment",
        display_name="Check Development Environment",
        description="Inspect installed runtimes and verify required tools via Phase 3 Environment Manager.",
        sensitive=False,
        retryable=True,
        required_integrations=["environment"],
        config_schema={
            "type": "object",
            "properties": {
                "required_tools": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Tool IDs that must be available (e.g. python, node, git).",
                },
                "force_scan": {"type": "boolean", "default": False},
            },
        },
    )

    def execute(
        self,
        db: Session,
        config: Dict[str, Any],
        ctx: ExecutionContext,
        approved: bool = False,
    ) -> ActionExecutionResult:
        overview = environment_service.scan(
            force=bool(config.get("force_scan", False))
        )
        required: List[str] = [str(t).strip().lower() for t in (config.get("required_tools") or []) if t]
        tools_by_id = {t.tool_id.lower(): t for t in overview.tools}

        missing: List[str] = []
        checked: Dict[str, str] = {}
        for req in required:
            tool = tools_by_id.get(req)
            if tool is None or not tool.installed:
                missing.append(req)
                checked[req] = "missing"
            elif tool.health in ("error", "missing"):
                missing.append(req)
                checked[req] = tool.health
            else:
                checked[req] = f"{tool.health} ({tool.version or 'installed'})"

        lines = [
            f"Detected tools: {overview.summary.available_count}/{overview.summary.total_tools} available "
            f"(warnings: {overview.summary.warning_count}, missing: {overview.summary.missing_count})."
        ]
        for k, v in checked.items():
            lines.append(f"  {k}: {v}")

        if missing:
            return ActionExecutionResult(
                success=False,
                exit_code=1,
                output_text="\n".join(lines),
                output_data={"missing_tools": missing, "checked": checked},
                error_message=f"Required environment tools unavailable: {', '.join(missing)}",
            )

        return ActionExecutionResult(
            success=True,
            exit_code=0,
            output_text="\n".join(lines),
            output_data={
                "available_tools": overview.summary.available_count,
                "checked": checked,
            },
        )
