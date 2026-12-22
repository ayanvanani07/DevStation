"""Phase 12 Workflow Automation package."""

from src.automation.approvals import decide_approval, list_approvals
from src.automation.engine import (
    STARTER_TEMPLATES,
    approve_and_resume,
    create_workflow,
    delete_workflow,
    duplicate_workflow,
    execute_workflow,
    install_starter_template,
    retry_execution,
    update_workflow,
)
from src.automation.events import EVENT_CATALOG, workflow_event_service
from src.automation.executor import workflow_executor
from src.automation.registry import action_registry
from src.automation.scheduler import (
    compute_next_cron_run,
    compute_next_trigger_time,
    validate_cron_expression,
    workflow_scheduler,
)
from src.automation.validator import (
    build_dry_run_preview,
    validate_existing_workflow,
    validate_workflow_payload,
)

__all__ = [
    "EVENT_CATALOG",
    "STARTER_TEMPLATES",
    "action_registry",
    "approve_and_resume",
    "build_dry_run_preview",
    "compute_next_cron_run",
    "compute_next_trigger_time",
    "create_workflow",
    "decide_approval",
    "delete_workflow",
    "duplicate_workflow",
    "execute_workflow",
    "install_starter_template",
    "list_approvals",
    "retry_execution",
    "update_workflow",
    "validate_cron_expression",
    "validate_existing_workflow",
    "validate_workflow_payload",
    "workflow_event_service",
    "workflow_executor",
    "workflow_scheduler",
]
