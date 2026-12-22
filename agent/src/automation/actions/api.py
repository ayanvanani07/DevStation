"""API Workbench workflow action reusing Phase 6 execute_saved_request_by_id & SSRF protections."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.automation.actions.base import ActionExecutionResult, ActionMetadata, WorkflowAction
from src.automation.context import ExecutionContext
from src.services import api_request_service


class ApiExecuteSavedRequestAction(WorkflowAction):
    metadata = ActionMetadata(
        action_type="api.execute_saved",
        category="api",
        display_name="Execute Saved API Request",
        description="Run a saved Phase 6 API Workbench request under an optional API environment.",
        sensitive=False,
        retryable=True,
        required_integrations=["api_workbench"],
        config_schema={
            "type": "object",
            "properties": {
                "saved_request_id": {"type": "integer"},
                "environment_id": {"type": "integer"},
            },
            "required": ["saved_request_id"],
        },
    )

    def execute(self, db: Session, config: Dict[str, Any], ctx: ExecutionContext, approved: bool = False) -> ActionExecutionResult:
        req_id = config.get("saved_request_id")
        if not req_id:
            return ActionExecutionResult(success=False, exit_code=1, error_message="saved_request_id is required.")
        env_id = int(config["environment_id"]) if config.get("environment_id") else None
        try:
            res = api_request_service.execute_saved_request_by_id(
                db,
                int(req_id),
                environment_id=env_id,
                client_context="local_desktop",
            )
            ok = bool(res.status_code and 200 <= res.status_code < 400 and res.assertions_failed == 0)
            body_preview = (res.body_text or "")[:2000]
            return ActionExecutionResult(
                success=ok,
                exit_code=0 if ok else 1,
                output_text=f"HTTP {res.status_code} ({res.duration_ms}ms) -> {res.final_url}\n{body_preview}",
                output_data={
                    "status_code": res.status_code,
                    "duration_ms": res.duration_ms,
                    "assertions_passed": res.assertions_passed,
                    "assertions_failed": res.assertions_failed,
                },
                error_message=None if ok else (res.error_message or f"API request returned HTTP {res.status_code}"),
            )
        except HTTPException as exc:
            return ActionExecutionResult(success=False, exit_code=1, error_message=str(exc.detail))
