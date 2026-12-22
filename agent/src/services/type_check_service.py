"""Service layer for static type-checking tools (TypeScript, mypy, Pyright, PHPStan)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.integrations.quality.base import QualityIntegrationError, validate_target_subpath
from src.integrations.quality.parsers import parse_typecheck_output
from src.integrations.quality.process_manager import run_quality_command
from src.models.activity import Activity
from src.models.quality import QualityExecution, QualityFinding
from src.schema.quality_schema import (
    AnalysisRunRequest,
    AnalysisRunResponse,
    QualityFindingSchema,
)
from src.services.quality_detection_service import (
    detect_tools_for_project,
    pick_installed_tool,
    resolve_project_and_root,
)


def _build_typecheck_command(tool_id: str, exe_path: str, safe_target: Optional[str]) -> List[str]:
    tid = tool_id.lower()
    if tid == "tsc":
        cmd = [exe_path, "--noEmit", "--pretty", "false"]
        if safe_target and safe_target.endswith(".json"):
            cmd.extend(["-p", safe_target])
        return cmd
    if tid == "mypy":
        return [exe_path, safe_target or ".", "--output", "json"]
    if tid == "pyright":
        return [exe_path, *([safe_target] if safe_target else []), "--outputjson"]
    if tid == "phpstan":
        return [exe_path, "analyse", safe_target or ".", "--error-format=json"]
    raise HTTPException(status_code=400, detail=f"Unsupported type-check tool '{tool_id}'.")


def run_type_check(db: Session, project_id: int, payload: AnalysisRunRequest) -> AnalysisRunResponse:
    """Execute an installed type checker and persist normalized type-check findings."""
    project, root = resolve_project_and_root(db, project_id)
    tools_res = detect_tools_for_project(db, project_id)
    tool = pick_installed_tool(tools_res.tools, "typechecking", payload.tool_id)
    if not tool.executable_path:
        raise HTTPException(status_code=400, detail=f"Executable missing for {tool.name}.")

    try:
        safe_target = validate_target_subpath(root, payload.target_path)
    except QualityIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    cmd = _build_typecheck_command(tool.tool_id, tool.executable_path, safe_target)
    started_at = datetime.now(timezone.utc)
    run_uid = str(uuid.uuid4())

    try:
        proc_res = run_quality_command(cmd, cwd=root, timeout_seconds=payload.timeout_seconds)
        # Fallback cleanly if an older mypy rejects `--output json`
        if tool.tool_id == "mypy" and proc_res.exit_code == 2 and "unrecognized arguments: --output" in proc_res.stderr:
            proc_res = run_quality_command(
                [tool.executable_path, safe_target or ".", "--show-column-numbers"],
                cwd=root,
                timeout_seconds=payload.timeout_seconds,
            )
    except QualityIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    findings = parse_typecheck_output(tool.tool_id, proc_res.stdout, proc_res.stderr, project_root=root)

    db.query(QualityFinding).filter(
        QualityFinding.project_id == project.id,
        QualityFinding.check_kind == "typecheck",
        QualityFinding.tool_name == tool.tool_id,
    ).delete(synchronize_session=False)

    stored_models: List[QualityFinding] = []
    for item in findings:
        model = QualityFinding(
            project_id=project.id,
            run_id=run_uid,
            check_kind="typecheck",
            tool_name=tool.tool_id,
            file_path=item.file_path,
            line_number=item.line_number,
            column_number=item.column_number,
            severity=item.severity,
            rule_id=item.rule_id,
            message=item.message,
        )
        db.add(model)
        stored_models.append(model)

    error_count = sum(1 for f in findings if f.severity == "Error")
    warning_count = sum(1 for f in findings if f.severity == "Warning")

    if proc_res.timed_out or proc_res.exit_code is None:
        status = "Error"
    elif proc_res.exit_code == 0 and error_count == 0:
        status = "Passed"
    else:
        status = "Failed"

    exec_row = QualityExecution(
        profile_id=None,
        project_id=project.id,
        check_kind="typecheck",
        tool_name=tool.tool_id,
        status=status,
        error_count=error_count,
        warning_count=warning_count,
        summary={"run_id": run_uid, "finding_count": len(findings), "exit_code": proc_res.exit_code},
        started_at=started_at,
        completed_at=datetime.now(timezone.utc),
        duration=proc_res.duration_seconds,
    )
    db.add(exec_row)
    db.add(
        Activity(
            entity_type="quality",
            project_id=project.id,
            action=f"quality.typecheck_{status.lower()}",
            message=f"Type check ({tool.name}) for '{project.name}': {error_count} errors, {warning_count} warnings.",
        )
    )
    db.commit()
    db.refresh(exec_row)
    for m in stored_models:
        db.refresh(m)

    return AnalysisRunResponse(
        execution_id=exec_row.id,
        run_id=run_uid,
        project_id=project.id,
        check_kind="typecheck",
        tool_name=tool.tool_id,
        status=status,
        exit_code=proc_res.exit_code,
        error_count=error_count,
        warning_count=warning_count,
        findings=[QualityFindingSchema.model_validate(m) for m in stored_models],
        raw_output=f"{proc_res.stdout}\n{proc_res.stderr}".strip()[:16000],
        duration=proc_res.duration_seconds,
    )
