"""Supported DevStation event-trigger dispatcher (no unrestricted filesystem watcher)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional

from sqlalchemy.orm import Session

from src.models.automation import AutomationTrigger, AutomationWorkflow

EVENT_CATALOG = [
    {
        "event_name": "quality.run_completed",
        "description": "Emitted when a Phase 10 test or quality run completes.",
    },
    {
        "event_name": "git.action_completed",
        "description": "Emitted when a Git fetch, pull, or commit operation finishes.",
    },
    {
        "event_name": "hosting.deployment_updated",
        "description": "Emitted when a hosting deployment status changes.",
    },
    {
        "event_name": "documentation.saved",
        "description": "Emitted when documentation files are created or updated.",
    },
    {
        "event_name": "automation.manual_event",
        "description": "Explicitly dispatched test/custom internal DevStation event.",
    },
]


class WorkflowEventService:
    """Matches enabled event triggers cleanly against real internal DevStation events."""

    def __init__(self) -> None:
        self._dispatcher: Optional[Callable[[int, str], None]] = None

    def set_dispatcher(self, fn: Callable[[int, str], None]) -> None:
        self._dispatcher = fn

    def emit_event(
        self,
        db: Session,
        event_name: str,
        *,
        project_id: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> int:
        triggers = (
            db.query(AutomationTrigger)
            .join(AutomationWorkflow, AutomationTrigger.workflow_id == AutomationWorkflow.id)
            .filter(
                AutomationWorkflow.enabled.is_(True),
                AutomationTrigger.enabled.is_(True),
                AutomationTrigger.trigger_type == "event",
            )
            .all()
        )
        dispatched = 0
        now = datetime.now(timezone.utc)
        for trig in triggers:
            cfg = trig.configuration or {}
            if str(cfg.get("event_name") or "") != event_name:
                continue
            filter_pid = cfg.get("project_id")
            if filter_pid and project_id is not None and int(filter_pid) != int(project_id):
                continue
            trig.last_triggered_at = now
            db.commit()
            if self._dispatcher is not None:
                self._dispatcher(trig.workflow_id, f"event:{event_name}")
                dispatched += 1
        return dispatched


workflow_event_service = WorkflowEventService()
