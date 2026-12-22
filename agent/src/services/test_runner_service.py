"""Service layer for executing, streaming, canceling, and retaining real project test runs."""

from __future__ import annotations

import os
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session, selectinload

from database.connection import get_session_factory
from src.integrations.quality.base import (
    MAX_STORED_RUNS_PER_PROJECT,
    QualityIntegrationError,
    parse_safe_command_tokens,
    redact_quality_output,
    validate_target_subpath,
    validate_test_selector,
)
from src.integrations.quality.process_manager import (
    cancel_managed_run,
    run_quality_command,
)
from src.models.activity import Activity
from src.models.project import Project
from src.models.quality import TestFinding, TestRun
from src.schema.quality_schema import TestFindingSchema, TestRunRequest, TestRunSchema
from src.services.quality_detection_service import (
    detect_tools_for_project,
    pick_installed_tool,
    resolve_project_and_root,
)
from src.services.test_result_parser_service import evaluate_test_execution


def _serialize_run(run: TestRun, project_name: Optional[str] = None) -> TestRunSchema:
    return TestRunSchema(
        id=run.id,
        project_id=run.project_id,
        project_name=project_name,
        framework=run.framework,
        command=run.command,
        target_path=run.target_path,
        test_selector=run.test_selector,
        status=run.status,
        exit_code=run.exit_code,
        total_tests=run.total_tests,
        passed_tests=run.passed_tests,
        failed_tests=run.failed_tests,
        skipped_tests=run.skipped_tests,
        pending_tests=run.pending_tests,
        parsed_available=run.parsed_available,
        duration=run.duration,
        stdout_excerpt=run.stdout_excerpt,
        stderr_excerpt=run.stderr_excerpt,
        output_truncated=run.output_truncated,
        owner_pid=run.owner_pid,
        started_at=run.started_at,
        completed_at=run.completed_at,
        findings=[TestFindingSchema.model_validate(f) for f in (run.findings or [])],
    )


def _enforce_history_retention(db: Session, project_id: int) -> None:
    """Keep test history bounded per project according to DevStation retention policy."""
    overflow_ids = [
        row[0]
        for row in (
            db.query(TestRun.id)
            .filter(TestRun.project_id == project_id)
            .order_by(TestRun.started_at.desc(), TestRun.id.desc())
            .offset(MAX_STORED_RUNS_PER_PROJECT)
            .all()
        )
    ]
    if overflow_ids:
        db.query(TestRun).filter(TestRun.id.in_(overflow_ids)).delete(synchronize_session=False)


def _build_framework_command(
    tool_id: str,
    exe_path: str,
    target_path: Optional[str],
    selector: Optional[str],
    report_temp_path: Optional[Path],
) -> tuple[List[str], Optional[str]]:
    """Build argument-array command and structured report kind for the selected framework."""
    report_kind: Optional[str] = None
    tid = tool_id.lower()

    if tid == "pytest":
        cmd = [exe_path]
        if target_path:
            cmd.append(target_path)
        if selector:
            cmd.extend(["-k", selector])
        if report_temp_path:
            cmd.append(f"--junitxml={report_temp_path}")
            report_kind = "junit"
        return cmd, report_kind

    if tid == "unittest":
        cmd = [exe_path, "-m", "unittest"]
        if target_path:
            cmd.append(target_path)
        else:
            cmd.append("discover")
        if selector:
            cmd.extend(["-k", selector])
        return cmd, None

    if tid == "vitest":
        cmd = [exe_path, "run"]
        if target_path:
            cmd.append(target_path)
        if selector:
            cmd.extend(["-t", selector])
        if report_temp_path:
            cmd.extend(["--reporter=json", f"--outputFile={report_temp_path}"])
            report_kind = "vitest_json"
        return cmd, report_kind

    if tid == "jest":
        cmd = [exe_path]
        if target_path:
            cmd.append(target_path)
        if selector:
            cmd.extend(["-t", selector])
        if report_temp_path:
            cmd.extend(["--json", f"--outputFile={report_temp_path}"])
            report_kind = "vitest_json"
        return cmd, report_kind

    if tid == "playwright":
        cmd = [exe_path, "test"]
        if target_path:
            cmd.append(target_path)
        if selector:
            cmd.extend(["-g", selector])
        return cmd, None

    if tid == "mocha":
        cmd = [exe_path]
        if target_path:
            cmd.append(target_path)
        if selector:
            cmd.extend(["-g", selector])
        return cmd, None

    if tid == "go-test":
        cmd = [exe_path, "test", f"./{target_path}" if target_path else "./...", "-v"]
        if selector:
            cmd.extend(["-run", selector])
        return cmd, None

    if tid == "cargo-test":
        cmd = [exe_path, "test"]
        if selector:
            cmd.append(selector)
        return cmd, None

    if tid == "phpunit":
        cmd = [exe_path]
        if target_path:
            cmd.append(target_path)
        if selector:
            cmd.extend(["--filter", selector])
        return cmd, None

    if tid == "junit":
        cmd = [exe_path, "test"]
        if selector:
            cmd.append(f"-Dtest={selector}")
        return cmd, None

    raise HTTPException(status_code=400, detail=f"Unsupported test framework '{tool_id}'.")


def _execute_and_finalize_run(
    run_id: int,
    command: List[str],
    project_root: Path,
    timeout_seconds: int,
    report_kind: Optional[str],
    report_temp_path: Optional[Path],
    stream_events: bool,
) -> None:
    """Execute process and update TestRun + TestFinding rows safely."""
    SessionLocal = get_session_factory()
    try:
        try:
            proc_res = run_quality_command(
                command=command,
                cwd=project_root,
                timeout_seconds=timeout_seconds,
                run_id=run_id,
                stream_events=stream_events,
            )
            xml_text = None
            json_text = None
            if report_temp_path and report_temp_path.is_file():
                try:
                    raw = report_temp_path.read_text(encoding="utf-8", errors="replace")
                    if report_kind == "junit":
                        xml_text = raw
                    elif report_kind == "vitest_json":
                        json_text = raw
                except OSError:
                    pass

            status, parsed, cleaned_stderr = evaluate_test_execution(
                exit_code=proc_res.exit_code,
                timed_out=proc_res.timed_out,
                canceled=proc_res.canceled,
                stdout=proc_res.stdout,
                stderr=proc_res.stderr,
                junit_xml_text=xml_text,
                vitest_json_text=json_text,
                project_root=project_root,
            )
            with SessionLocal() as db:
                record = db.query(TestRun).filter(TestRun.id == run_id).first()
                if record is not None:
                    record.status = status
                    record.exit_code = proc_res.exit_code
                    record.total_tests = parsed.total_tests
                    record.passed_tests = parsed.passed_tests
                    record.failed_tests = parsed.failed_tests
                    record.skipped_tests = parsed.skipped_tests
                    record.pending_tests = parsed.pending_tests
                    record.parsed_available = parsed.parsed_available
                    record.duration = parsed.duration_seconds or proc_res.duration_seconds
                    record.stdout_excerpt = proc_res.stdout
                    record.stderr_excerpt = cleaned_stderr
                    record.output_truncated = proc_res.output_truncated
                    record.owner_pid = proc_res.owner_pid
                    record.completed_at = datetime.now(timezone.utc)
                    for finding in parsed.findings:
                        db.add(
                            TestFinding(
                                test_run_id=record.id,
                                test_name=finding["test_name"],
                                file_path=finding.get("file_path"),
                                line_number=finding.get("line_number"),
                                severity=finding.get("severity", "Error"),
                                message=finding["message"],
                                stack_trace=finding.get("stack_trace"),
                            )
                        )
                    db.add(
                        Activity(
                            entity_type="quality",
                            entity_id=record.id,
                            project_id=record.project_id,
                            action=f"quality.test_{status.lower()}",
                            message=f"{record.framework} run #{record.id} finished with status {status}.",
                        )
                    )
                    _enforce_history_retention(db, record.project_id)
                    db.commit()
        except QualityIntegrationError as exc:
            with SessionLocal() as db:
                record = db.query(TestRun).filter(TestRun.id == run_id).first()
                if record is not None:
                    record.status = "Error"
                    record.stderr_excerpt = redact_quality_output(exc.message)
                    record.completed_at = datetime.now(timezone.utc)
                    db.commit()
    finally:
        if report_temp_path and report_temp_path.exists():
            try:
                os.unlink(report_temp_path)
            except OSError:
                pass


def start_test_run(db: Session, project_id: int, payload: TestRunRequest) -> TestRunSchema:
    """Validate project, build safe command array, and execute test suite synchronously or async."""
    project, root = resolve_project_and_root(db, project_id)
    tools_res = detect_tools_for_project(db, project_id)

    try:
        safe_target = validate_target_subpath(root, payload.target_path)
        safe_selector = validate_test_selector(payload.test_selector)
    except QualityIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    report_temp_path: Optional[Path] = None
    report_kind: Optional[str] = None

    if payload.custom_command:
        if not payload.confirm_custom_command:
            raise HTTPException(
                status_code=409,
                detail="Running a custom test command requires explicit confirmation (confirm_custom_command=true).",
            )
        installed_names = []
        for t in tools_res.tools:
            if t.installed and t.executable_path:
                installed_names.append(Path(t.executable_path).name)
                installed_names.append(t.tool_id)
        try:
            cmd = parse_safe_command_tokens(payload.custom_command, installed_names)
        except QualityIntegrationError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
        framework_label = payload.framework or Path(cmd[0]).stem
    else:
        tool = pick_installed_tool(tools_res.tools, "testing", payload.framework)
        if not tool.executable_path:
            raise HTTPException(status_code=400, detail=f"No executable resolved for '{tool.name}'.")
        if tool.tool_id in ("pytest", "vitest", "jest"):
            suffix = ".xml" if tool.tool_id == "pytest" else ".json"
            fd, tmp_name = tempfile.mkstemp(prefix="devstation_test_", suffix=suffix)
            os.close(fd)
            report_temp_path = Path(tmp_name)
        cmd, report_kind = _build_framework_command(
            tool.tool_id,
            tool.executable_path,
            safe_target,
            safe_selector,
            report_temp_path,
        )
        framework_label = tool.tool_id

    run = TestRun(
        project_id=project.id,
        framework=framework_label,
        command=redact_quality_output(" ".join(cmd)),
        target_path=safe_target,
        test_selector=safe_selector,
        status="Running",
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    if payload.async_run:
        t = threading.Thread(
            target=_execute_and_finalize_run,
            args=(run.id, cmd, root, payload.timeout_seconds, report_kind, report_temp_path, True),
            daemon=True,
        )
        t.start()
        return _serialize_run(run, project.name)

    _execute_and_finalize_run(run.id, cmd, root, payload.timeout_seconds, report_kind, report_temp_path, True)
    db.expire_all()
    refreshed = (
        db.query(TestRun)
        .options(selectinload(TestRun.findings))
        .filter(TestRun.id == run.id)
        .first()
    )
    assert refreshed is not None
    return _serialize_run(refreshed, project.name)


def cancel_test_run(db: Session, run_id: int) -> TestRunSchema:
    """Cancel an active DevStation-owned test run safely."""
    run = db.query(TestRun).options(selectinload(TestRun.findings)).filter(TestRun.id == run_id).first()
    if run is None:
        raise HTTPException(status_code=404, detail=f"Test run {run_id} not found.")
    project = db.query(Project).filter(Project.id == run.project_id).first()

    if run.status not in ("Queued", "Running"):
        raise HTTPException(
            status_code=409,
            detail=f"Test run {run_id} is already '{run.status}' and cannot be canceled.",
        )

    cancel_managed_run(run_id)
    run.status = "Canceled"
    if run.completed_at is None:
        run.completed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(run)
    return _serialize_run(run, project.name if project else None)


def rerun_test_run(db: Session, run_id: int, async_run: bool = False) -> TestRunSchema:
    """Re-execute an equivalent previous test run."""
    previous = db.query(TestRun).filter(TestRun.id == run_id).first()
    if previous is None:
        raise HTTPException(status_code=404, detail=f"Test run {run_id} not found.")
    req = TestRunRequest(
        framework=previous.framework,
        target_path=previous.target_path,
        test_selector=previous.test_selector,
        async_run=async_run,
    )
    return start_test_run(db, previous.project_id, req)


def list_test_runs(
    db: Session,
    project_id: Optional[int] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 50,
) -> List[TestRunSchema]:
    query = db.query(TestRun).options(selectinload(TestRun.findings))
    if project_id is not None:
        query = query.filter(TestRun.project_id == project_id)
    if status:
        query = query.filter(TestRun.status == status)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter((TestRun.command.ilike(pattern)) | (TestRun.framework.ilike(pattern)))

    runs = query.order_by(TestRun.started_at.desc(), TestRun.id.desc()).limit(max(1, min(limit, 200))).all()
    project_names = {
        p.id: p.name
        for p in db.query(Project.id, Project.name).all()
    }
    return [_serialize_run(r, project_names.get(r.project_id)) for r in runs]


def get_test_run(db: Session, run_id: int) -> TestRunSchema:
    run = db.query(TestRun).options(selectinload(TestRun.findings)).filter(TestRun.id == run_id).first()
    if run is None:
        raise HTTPException(status_code=404, detail=f"Test run {run_id} not found.")
    project = db.query(Project).filter(Project.id == run.project_id).first()
    return _serialize_run(run, project.name if project else None)


def delete_test_run(db: Session, run_id: int) -> dict:
    run = db.query(TestRun).filter(TestRun.id == run_id).first()
    if run is None:
        raise HTTPException(status_code=404, detail=f"Test run {run_id} not found.")
    db.delete(run)
    db.commit()
    return {"deleted": True, "run_id": run_id}


def clear_test_history(db: Session, project_id: Optional[int] = None) -> dict:
    query = db.query(TestRun)
    if project_id is not None:
        query = query.filter(TestRun.project_id == project_id)
    count = query.count()
    query.delete(synchronize_session=False)
    db.commit()
    return {"cleared": True, "deleted_count": count}
