"""Service layer for executing coverage checks and parsing real coverage reports."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.integrations.quality.base import QualityIntegrationError, validate_target_subpath
from src.integrations.quality.parsers import (
    discover_coverage_report,
    parse_coverage_json,
)
from src.integrations.quality.process_manager import run_quality_command
from src.models.activity import Activity
from src.models.quality import CoverageReport, TestRun
from src.schema.quality_schema import (
    CoverageFileSchema,
    CoverageReportSchema,
    CoverageRunRequest,
)
from src.services.quality_detection_service import (
    detect_tools_for_project,
    resolve_project_and_root,
)


def _serialize_report(
    report: CoverageReport,
    is_stale: bool = False,
    diagnostic: Optional[str] = None,
) -> CoverageReportSchema:
    return CoverageReportSchema(
        id=report.id,
        project_id=report.project_id,
        test_run_id=report.test_run_id,
        has_report=True,
        is_stale=is_stale,
        report_format=report.report_format,
        report_path=report.report_path,
        line_coverage=report.line_coverage,
        statement_coverage=report.statement_coverage,
        branch_coverage=report.branch_coverage,
        function_coverage=report.function_coverage,
        covered_lines=report.covered_lines,
        total_lines=report.total_lines,
        file_breakdown=[
            CoverageFileSchema(**entry)
            for entry in (report.file_breakdown or [])
            if isinstance(entry, dict)
        ],
        generated_at=report.generated_at,
        diagnostic=diagnostic,
    )


def get_project_coverage(db: Session, project_id: int) -> CoverageReportSchema:
    """Return latest coverage report (persisted or discovered on disk), distinguishing missing vs 0%."""
    _project, root = resolve_project_and_root(db, project_id)

    latest_db = (
        db.query(CoverageReport)
        .filter(CoverageReport.project_id == project_id)
        .order_by(CoverageReport.generated_at.desc(), CoverageReport.id.desc())
        .first()
    )
    disk_parsed = discover_coverage_report(root)

    # Persist discovered on-disk report if newer than latest DB snapshot
    if disk_parsed is not None and (
        latest_db is None or disk_parsed.generated_at > latest_db.generated_at
    ):
        record = CoverageReport(
            project_id=project_id,
            test_run_id=None,
            report_format=disk_parsed.report_format,
            report_path=disk_parsed.report_path,
            line_coverage=disk_parsed.line_coverage,
            statement_coverage=disk_parsed.statement_coverage,
            branch_coverage=disk_parsed.branch_coverage,
            function_coverage=disk_parsed.function_coverage,
            covered_lines=disk_parsed.covered_lines,
            total_lines=disk_parsed.total_lines,
            file_breakdown=disk_parsed.file_breakdown,
            generated_at=disk_parsed.generated_at,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        latest_db = record

    if latest_db is None:
        return CoverageReportSchema(
            project_id=project_id,
            has_report=False,
            is_stale=False,
            diagnostic="No coverage report has been generated or detected for this project yet.",
        )

    latest_test = (
        db.query(TestRun)
        .filter(TestRun.project_id == project_id)
        .order_by(TestRun.started_at.desc(), TestRun.id.desc())
        .first()
    )
    is_stale = bool(
        latest_test is not None
        and latest_test.completed_at is not None
        and latest_test.completed_at > latest_db.generated_at
    )
    diagnostic = (
        "Coverage report is older than the latest test execution."
        if is_stale
        else None
    )
    return _serialize_report(latest_db, is_stale=is_stale, diagnostic=diagnostic)


def run_project_coverage(
    db: Session,
    project_id: int,
    payload: CoverageRunRequest,
) -> CoverageReportSchema:
    """Execute a real coverage-enabled test run and persist parsed metrics."""
    project, root = resolve_project_and_root(db, project_id)
    tools_res = detect_tools_for_project(db, project_id)

    try:
        safe_target = validate_target_subpath(root, payload.target_path)
    except QualityIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    installed = {t.tool_id: t for t in tools_res.tools if t.installed}
    chosen = (payload.tool_id or "").lower().strip()

    tmp_cov_json: Optional[Path] = None
    report_format_label = ""
    cmd = []

    if (chosen in ("", "pytest-cov", "pytest") and "pytest" in installed and "pytest-cov" in installed):
        fd, tmp_name = tempfile.mkstemp(prefix="devstation_cov_", suffix=".json")
        os.close(fd)
        tmp_cov_json = Path(tmp_name)
        cmd = [
            installed["pytest"].executable_path,
            *([safe_target] if safe_target else []),
            "--cov=.",
            f"--cov-report=json:{tmp_cov_json}",
        ]
        report_format_label = "coverage.py-json"
    elif chosen in ("", "coverage") and "coverage" in installed and "pytest" in installed:
        cov_exe = installed["coverage"].executable_path
        fd, tmp_name = tempfile.mkstemp(prefix="devstation_cov_", suffix=".json")
        os.close(fd)
        tmp_cov_json = Path(tmp_name)
        # Run pytest under coverage, then generate JSON cleanly
        run_res = run_quality_command(
            [cov_exe, "run", "-m", "pytest", *([safe_target] if safe_target else [])],
            cwd=root,
            timeout_seconds=payload.timeout_seconds,
        )
        if run_res.timed_out:
            raise HTTPException(status_code=504, detail="Coverage run timed out.")
        cmd = [cov_exe, "json", "-o", str(tmp_cov_json)]
        report_format_label = "coverage.py-json"
    elif chosen in ("", "vitest") and "vitest" in installed:
        cmd = [
            installed["vitest"].executable_path,
            "run",
            *([safe_target] if safe_target else []),
            "--coverage",
            "--coverage.reporter=json-summary",
        ]
        report_format_label = "istanbul-summary-json"
    elif chosen in ("", "jest") and "jest" in installed:
        cmd = [
            installed["jest"].executable_path,
            *([safe_target] if safe_target else []),
            "--coverage",
            "--coverageReporters=json-summary",
        ]
        report_format_label = "istanbul-summary-json"
    else:
        raise HTTPException(
            status_code=400,
            detail="No supported coverage runner (pytest-cov, coverage.py, Vitest, or Jest) is installed for this project.",
        )

    try:
        proc_res = run_quality_command(cmd, cwd=root, timeout_seconds=payload.timeout_seconds)
        if proc_res.timed_out:
            raise HTTPException(status_code=504, detail="Coverage command timed out.")

        parsed = None
        if tmp_cov_json and tmp_cov_json.is_file():
            parsed = parse_coverage_json(tmp_cov_json, root)
        if parsed is None:
            parsed = discover_coverage_report(root)
        if parsed is None:
            raise HTTPException(
                status_code=400,
                detail=f"Coverage execution completed (exit {proc_res.exit_code}) but no parseable coverage report was produced. Ensure the project coverage plugin is configured. Output: {proc_res.stderr or proc_res.stdout}",
            )

        record = CoverageReport(
            project_id=project.id,
            test_run_id=None,
            report_format=parsed.report_format or report_format_label,
            report_path=parsed.report_path,
            line_coverage=parsed.line_coverage,
            statement_coverage=parsed.statement_coverage,
            branch_coverage=parsed.branch_coverage,
            function_coverage=parsed.function_coverage,
            covered_lines=parsed.covered_lines,
            total_lines=parsed.total_lines,
            file_breakdown=parsed.file_breakdown,
            generated_at=parsed.generated_at,
        )
        db.add(record)
        db.add(
            Activity(
                entity_type="quality",
                project_id=project.id,
                action="quality.coverage_analyzed",
                message=f"Analyzed coverage for '{project.name}': line coverage {parsed.line_coverage}%.",
            )
        )
        db.commit()
        db.refresh(record)
        return _serialize_report(record, is_stale=False)
    except QualityIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    finally:
        if tmp_cov_json and tmp_cov_json.exists():
            try:
                os.unlink(tmp_cov_json)
            except OSError:
                pass
