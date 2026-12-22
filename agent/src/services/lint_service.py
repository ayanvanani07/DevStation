"""Service layer for static analysis / linting tools and normalized finding storage."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.integrations.quality.base import QualityIntegrationError, validate_target_subpath
from src.integrations.quality.parsers import parse_lint_output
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


def _build_lint_command(tool_id: str, exe_path: str, safe_target: Optional[str]) -> List[str]:
    target = safe_target or "."
    tid = tool_id.lower()
    if tid == "eslint":
        return [exe_path, target, "--format", "json"]
    if tid == "ruff":
        return [exe_path, "check", target, "--output-format", "json"]
    if tid == "flake8":
        return [exe_path, target]
    if tid == "pylint":
        return [exe_path, target, "--output-format=json2"]
    if tid == "phpcs":
        return [exe_path, target]
    if tid == "go-vet":
        return [exe_path, "vet", f"./{safe_target}" if safe_target else "./..."]
    if tid == "golangci-lint":
        return [exe_path, "run", "--out-format", "json", *([safe_target] if safe_target else [])]
    if tid == "clippy":
        return [exe_path, "clippy", "--message-format=json"]
    if tid == "biome":
        return [exe_path, "lint", target]
    raise HTTPException(status_code=400, detail=f"Unsupported lint tool '{tool_id}'.")


def run_lint(db: Session, project_id: int, payload: AnalysisRunRequest) -> AnalysisRunResponse:
    """Run an installed linter read-only and persist normalized QualityFinding records."""
    project, root = resolve_project_and_root(db, project_id)
    tools_res = detect_tools_for_project(db, project_id)
    tool = pick_installed_tool(tools_res.tools, "linting", payload.tool_id)
    if not tool.executable_path:
        raise HTTPException(status_code=400, detail=f"Executable missing for {tool.name}.")

    try:
        safe_target = validate_target_subpath(root, payload.target_path)
    except QualityIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    cmd = _build_lint_command(tool.tool_id, tool.executable_path, safe_target)
    started_at = datetime.now(timezone.utc)
    run_uid = str(uuid.uuid4())

    try:
        proc_res = run_quality_command(cmd, cwd=root, timeout_seconds=payload.timeout_seconds)
    except QualityIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    findings = parse_lint_output(tool.tool_id, proc_res.stdout, proc_res.stderr, project_root=root)

    # Clear previous findings for the same tool so dashboard counts reflect the latest real run cleanly
    db.query(QualityFinding).filter(
        QualityFinding.project_id == project.id,
        QualityFinding.check_kind == "lint",
        QualityFinding.tool_name == tool.tool_id,
    ).delete(synchronize_session=False)

    stored_models: List[QualityFinding] = []
    for item in findings:
        model = QualityFinding(
            project_id=project.id,
            run_id=run_uid,
            check_kind="lint",
            tool_name=tool.tool_id,
            file_path=item.file_path,
            line_number=item.line_number,
            column_number=item.column_number,
            severity=item.severity,
            rule_id=item.rule_id,
            message=item.message,
            suggestion=item.suggestion,
        )
        db.add(model)
        stored_models.append(model)

    error_count = sum(1 for f in findings if f.severity == "Error")
    warning_count = sum(1 for f in findings if f.severity == "Warning")

    if proc_res.timed_out:
        status = "Error"
    elif proc_res.exit_code is None:
        status = "Error"
    elif error_count > 0 or (proc_res.exit_code != 0 and not findings):
        status = "Failed"
    else:
        status = "Passed"

    exec_row = QualityExecution(
        profile_id=None,
        project_id=project.id,
        check_kind="lint",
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
            action=f"quality.lint_{status.lower()}",
            message=f"Lint check ({tool.name}) for '{project.name}': {error_count} errors, {warning_count} warnings.",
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
        check_kind="lint",
        tool_name=tool.tool_id,
        status=status,
        exit_code=proc_res.exit_code,
        error_count=error_count,
        warning_count=warning_count,
        findings=[QualityFindingSchema.model_validate(m) for m in stored_models],
        raw_output=(proc_res.stderr or proc_res.stdout)[:16000],
        duration=proc_res.duration_seconds,
    )


def list_project_findings(
    db: Session,
    project_id: int,
    check_kind: Optional[str] = None,
    tool_name: Optional[str] = None,
    severity: Optional[str] = None,
    file_path: Optional[str] = None,
    search: Optional[str] = None,
) -> List[QualityFindingSchema]:
    resolve_project_and_root(db, project_id)
    query = db.query(QualityFinding).filter(QualityFinding.project_id == project_id)
    if check_kind:
        query = query.filter(QualityFinding.check_kind == check_kind)
    if tool_name:
        query = query.filter(QualityFinding.tool_name == tool_name)
    if severity:
        query = query.filter(QualityFinding.severity == severity)
    if file_path:
        query = query.filter(QualityFinding.file_path.ilike(f"%{file_path.strip()}%"))
    if search:
        pat = f"%{search.strip()}%"
        query = query.filter((QualityFinding.message.ilike(pat)) | (QualityFinding.rule_id.ilike(pat)))
    rows = query.order_by(QualityFinding.created_at.desc(), QualityFinding.id.asc()).limit(500).all()
    return [QualityFindingSchema.model_validate(r) for r in rows]
