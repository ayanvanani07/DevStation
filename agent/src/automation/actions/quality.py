"""Testing, linting, type-checking, coverage, and quality profile actions (reuses Phase 10)."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.automation.actions.base import ActionExecutionResult, ActionMetadata, WorkflowAction
from src.automation.context import ExecutionContext
from src.schema.quality_schema import (
    AnalysisRunRequest,
    CoverageRunRequest,
    QualityProfileRunRequest,
    TestRunRequest,
)
from src.services import (
    coverage_service,
    lint_service,
    quality_profile_service,
    test_runner_service,
    type_check_service,
)


def _pid(config: Dict[str, Any], ctx: ExecutionContext) -> int:
    return int(config.get("project_id") or ctx.project_id or 0)


class QualityRunTestsAction(WorkflowAction):
    metadata = ActionMetadata(
        action_type="quality.run_tests",
        category="quality",
        display_name="Run Project Test Suite",
        description="Execute configured tests via Phase 10 test_runner_service.",
        sensitive=False,
        retryable=True,
        required_integrations=["quality"],
        config_schema={
            "type": "object",
            "properties": {
                "project_id": {"type": "integer"},
                "framework": {"type": "string"},
                "target_path": {"type": "string"},
                "test_selector": {"type": "string"},
            },
        },
    )

    def execute(self, db: Session, config: Dict[str, Any], ctx: ExecutionContext, approved: bool = False) -> ActionExecutionResult:
        pid = _pid(config, ctx)
        if not pid:
            return ActionExecutionResult(success=False, exit_code=1, error_message="project_id is required to run tests.")
        try:
            run = test_runner_service.start_test_run(
                db,
                pid,
                TestRunRequest(
                    framework=config.get("framework"),
                    target_path=config.get("target_path"),
                    test_selector=config.get("test_selector"),
                    async_run=False,
                ),
            )
            ok = run.status == "Passed"
            return ActionExecutionResult(
                success=ok,
                exit_code=run.exit_code,
                output_text="\n".join(p for p in (run.stdout_excerpt, run.stderr_excerpt) if p) or f"Status: {run.status}",
                output_data={
                    "run_id": run.id,
                    "status": run.status,
                    "total_tests": run.total_tests,
                    "passed_tests": run.passed_tests,
                    "failed_tests": run.failed_tests,
                },
                error_message=None if ok else (run.stderr_excerpt or f"Tests finished with status {run.status}"),
            )
        except HTTPException as exc:
            return ActionExecutionResult(success=False, exit_code=1, error_message=str(exc.detail))


class QualityRunLintAction(WorkflowAction):
    metadata = ActionMetadata(
        action_type="quality.run_lint",
        category="quality",
        display_name="Run Linter",
        description="Run static linting via Phase 10 lint_service.",
        sensitive=False,
        retryable=True,
        required_integrations=["quality"],
        config_schema={"type": "object", "properties": {"project_id": {"type": "integer"}, "tool_id": {"type": "string"}}},
    )

    def execute(self, db: Session, config: Dict[str, Any], ctx: ExecutionContext, approved: bool = False) -> ActionExecutionResult:
        pid = _pid(config, ctx)
        if not pid:
            return ActionExecutionResult(success=False, exit_code=1, error_message="project_id is required for linting.")
        try:
            res = lint_service.run_lint(db, pid, AnalysisRunRequest(tool_id=config.get("tool_id")))
            ok = res.status == "Passed"
            return ActionExecutionResult(
                success=ok,
                exit_code=res.exit_code,
                output_text=f"Lint ({res.tool_name}): {res.error_count} errors, {res.warning_count} warnings.\n{res.raw_output}",
                output_data={"error_count": res.error_count, "warning_count": res.warning_count},
                error_message=None if ok else f"Lint reported {res.error_count} errors.",
            )
        except HTTPException as exc:
            return ActionExecutionResult(success=False, exit_code=1, error_message=str(exc.detail))


class QualityRunTypecheckAction(WorkflowAction):
    metadata = ActionMetadata(
        action_type="quality.run_typecheck",
        category="quality",
        display_name="Run Type Checker",
        description="Run static type checking via Phase 10 type_check_service.",
        sensitive=False,
        retryable=True,
        required_integrations=["quality"],
        config_schema={"type": "object", "properties": {"project_id": {"type": "integer"}, "tool_id": {"type": "string"}}},
    )

    def execute(self, db: Session, config: Dict[str, Any], ctx: ExecutionContext, approved: bool = False) -> ActionExecutionResult:
        pid = _pid(config, ctx)
        if not pid:
            return ActionExecutionResult(success=False, exit_code=1, error_message="project_id is required for type checking.")
        try:
            res = type_check_service.run_type_check(db, pid, AnalysisRunRequest(tool_id=config.get("tool_id")))
            ok = res.status == "Passed"
            return ActionExecutionResult(
                success=ok,
                exit_code=res.exit_code,
                output_text=f"TypeCheck ({res.tool_name}): {res.error_count} errors.\n{res.raw_output}",
                output_data={"error_count": res.error_count, "warning_count": res.warning_count},
                error_message=None if ok else f"Type check failed with {res.error_count} errors.",
            )
        except HTTPException as exc:
            return ActionExecutionResult(success=False, exit_code=1, error_message=str(exc.detail))


class QualityRunCoverageAction(WorkflowAction):
    metadata = ActionMetadata(
        action_type="quality.run_coverage",
        category="quality",
        display_name="Run Coverage Analysis",
        description="Measure test coverage via Phase 10 coverage_service.",
        sensitive=False,
        retryable=True,
        required_integrations=["quality"],
        config_schema={"type": "object", "properties": {"project_id": {"type": "integer"}, "tool_id": {"type": "string"}}},
    )

    def execute(self, db: Session, config: Dict[str, Any], ctx: ExecutionContext, approved: bool = False) -> ActionExecutionResult:
        pid = _pid(config, ctx)
        if not pid:
            return ActionExecutionResult(success=False, exit_code=1, error_message="project_id is required for coverage.")
        try:
            res = coverage_service.run_project_coverage(db, pid, CoverageRunRequest(tool_id=config.get("tool_id")))
            return ActionExecutionResult(
                success=True,
                exit_code=0,
                output_text=f"Coverage ({res.report_format}): line={res.line_coverage}% ({res.covered_lines}/{res.total_lines})",
                output_data={"line_coverage": res.line_coverage, "report_format": res.report_format},
            )
        except HTTPException as exc:
            return ActionExecutionResult(success=False, exit_code=1, error_message=str(exc.detail))


class QualityRunProfileAction(WorkflowAction):
    metadata = ActionMetadata(
        action_type="quality.run_profile",
        category="quality",
        display_name="Run Saved Quality Profile",
        description="Execute a saved Phase 10 QualityProfile.",
        sensitive=False,
        retryable=False,
        required_integrations=["quality"],
        config_schema={
            "type": "object",
            "properties": {"profile_id": {"type": "integer"}, "project_id": {"type": "integer"}},
            "required": ["profile_id"],
        },
    )

    def execute(self, db: Session, config: Dict[str, Any], ctx: ExecutionContext, approved: bool = False) -> ActionExecutionResult:
        profile_id = int(config.get("profile_id") or 0)
        pid = _pid(config, ctx)
        if not profile_id:
            return ActionExecutionResult(success=False, exit_code=1, error_message="profile_id is required.")
        try:
            res = quality_profile_service.run_profile(
                db,
                profile_id,
                QualityProfileRunRequest(project_id=pid or None, confirm_custom_command=approved),
            )
            ok = res.status == "Passed"
            return ActionExecutionResult(
                success=ok,
                exit_code=0 if ok else 1,
                output_text=f"Quality Profile execution #{res.id}: {res.status} ({res.error_count} errors)",
                output_data={"execution_id": res.id, "summary": res.summary},
                error_message=None if ok else f"Profile '{res.tool_name}' ended with status {res.status}.",
            )
        except HTTPException as exc:
            return ActionExecutionResult(success=False, exit_code=1, error_message=str(exc.detail))
