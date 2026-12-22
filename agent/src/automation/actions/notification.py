"""In-app notification step action reusing Activity table and /ws/v1/events."""

from __future__ import annotations

from typing import Any, Dict

from sqlalchemy.orm import Session

from src.automation.actions.base import ActionExecutionResult, ActionMetadata, WorkflowAction
from src.automation.context import ExecutionContext
from src.core.ws_events import ws_event_hub
from src.models.activity import Activity


class NotificationEmitAction(WorkflowAction):
    metadata = ActionMetadata(
        action_type="notification.emit",
        category="notification",
        display_name="Send In-App Notification",
        description="Persist an audit entry in Activity and broadcast a real-time notification over /ws/v1/events.",
        sensitive=False,
        retryable=False,
        required_integrations=["notifications"],
        config_schema={
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "message": {"type": "string"},
                "level": {"type": "string", "enum": ["info", "warning", "error"], "default": "info"},
            },
            "required": ["message"],
        },
    )

    def execute(self, db: Session, config: Dict[str, Any], ctx: ExecutionContext, approved: bool = False) -> ActionExecutionResult:
        title = str(config.get("title") or ctx.workflow_name)
        message = str(config.get("message") or f"Workflow '{ctx.workflow_name}' step completed.")
        level = str(config.get("level") or "info")

        db.add(
            Activity(
                entity_type="automation",
                entity_id=ctx.execution_id,
                project_id=ctx.project_id,
                action=f"automation.notification.{level}",
                message=f"[{title}] {message}",
            )
        )
        db.commit()
        ws_event_hub.publish(
            "automation.notification",
            {
                "workflow_id": ctx.workflow_id,
                "execution_id": ctx.execution_id,
                "title": title,
                "message": message,
                "level": level,
            },
        )
        return ActionExecutionResult(
            success=True,
            exit_code=0,
            output_text=f"In-app notification [{level}] {title}: {message}",
            output_data={"title": title, "level": level},
        )
