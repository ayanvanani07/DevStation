"""Approved project command preset execution (reuses Phase 10 controlled argument-array runner)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from src.automation.actions.base import ActionExecutionResult, ActionMetadata, WorkflowAction
from src.automation.context import ExecutionContext
from src.integrations.quality.base import QualityIntegrationError, parse_safe_command_tokens
from src.integrations.quality.process_manager import run_quality_command
from src.services.quality_detection_service import (
    detect_tools_for_project,
    resolve_project_and_root,
)

# Strictly allowlisted preset commands mapped cleanly to safe argument arrays
APPROVED_PRESETS: Dict[str, Dict[str, Any]] = {
    "npm_test": {"bin": "npm", "args": ["test"], "desc": "Run npm test"},
    "npm_lint": {"bin": "npm", "args": ["run", "lint"], "desc": "Run npm run lint"},
    "npm_build": {"bin": "npm", "args": ["run", "build"], "desc": "Run npm run build"},
    "pytest": {"bin": "pytest", "args": [], "desc": "Run pytest suite"},
    "python_version": {"bin": "python", "args": ["--version"], "desc": "Inspect Python version"},
    "node_version": {"bin": "node", "args": ["--version"], "desc": "Inspect Node version"},
}


class CommandRunPresetAction(WorkflowAction):
    metadata = ActionMetadata(
        action_type="command.run_preset",
        category="command",
        display_name="Run Approved Project Command",
        description="Execute an allowlisted preset (or approved tool command) inside the registered project root using argument arrays.",
        sensitive=False,
        retryable=True,
        required_integrations=["process_manager"],
        config_schema={
            "type": "object",
            "properties": {
                "preset": {
                    "type": "string",
                    "enum": list(APPROVED_PRESETS.keys()),
                    "description": "Approved command preset",
                },
                "custom_command": {
                    "type": "string",
                    "description": "Optional tool-allowlisted custom command (requires approval)",
                },
                "timeout_seconds": {"type": "integer", "default": 120},
            },
        },
    )

    def requires_approval(self, config: Dict[str, Any]) -> bool:
        return bool(config.get("custom_command"))

    def execute(
        self,
        db: Session,
        config: Dict[str, Any],
        ctx: ExecutionContext,
        approved: bool = False,
    ) -> ActionExecutionResult:
        if not ctx.project_id:
            return ActionExecutionResult(
                success=False,
                exit_code=1,
                error_message="command.run_preset requires an associated registered project.",
            )

        _, root = resolve_project_and_root(db, ctx.project_id)
        timeout = max(5, min(int(config.get("timeout_seconds") or 120), 600))
        custom_cmd = (config.get("custom_command") or "").strip()

        if custom_cmd:
            if not approved:
                return ActionExecutionResult(
                    success=False,
                    exit_code=1,
                    error_message="Custom commands require explicit approval before execution.",
                )
            tools_res = detect_tools_for_project(db, ctx.project_id)
            allowed = []
            for t in tools_res.tools:
                if t.installed and t.executable_path:
                    allowed.append(Path(t.executable_path).name)
                    allowed.append(t.tool_id)
            allowed.extend(["npm", "node", "python", "pytest"])
            try:
                cmd = parse_safe_command_tokens(custom_cmd, allowed)
            except QualityIntegrationError as exc:
                return ActionExecutionResult(success=False, exit_code=1, error_message=exc.message)
        else:
            preset_key = str(config.get("preset") or "").strip()
            spec = APPROVED_PRESETS.get(preset_key)
            if spec is None:
                return ActionExecutionResult(
                    success=False,
                    exit_code=1,
                    error_message=f"Unknown or unapproved command preset '{preset_key}'. Allowed: {', '.join(APPROVED_PRESETS)}.",
                )
            exe = shutil.which(spec["bin"])
            if not exe:
                return ActionExecutionResult(
                    success=False,
                    exit_code=1,
                    error_message=f"Required binary '{spec['bin']}' not found on PATH.",
                )
            cmd = [exe, *spec["args"]]

        try:
            proc_res = run_quality_command(cmd, cwd=root, timeout_seconds=timeout)
        except QualityIntegrationError as exc:
            return ActionExecutionResult(success=False, exit_code=1, error_message=exc.message)

        combined = "\n".join(p for p in (proc_res.stdout, proc_res.stderr) if p)
        return ActionExecutionResult(
            success=(proc_res.status == "Passed"),
            exit_code=proc_res.exit_code,
            output_text=combined,
            output_data={"command": " ".join(cmd), "status": proc_res.status, "duration": proc_res.duration_seconds},
            error_message=None if proc_res.status == "Passed" else (proc_res.stderr or f"Command exited with code {proc_res.exit_code}"),
        )
