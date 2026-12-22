"""Service layer for quality check profiles and transparent project quality status aggregation."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session, selectinload

from src.models.activity import Activity
from src.models.project import Project
from src.models.quality import (
    CoverageReport,
    QualityExecution,
    QualityProfile,
    TestRun,
)
from src.schema.quality_schema import (
    AnalysisRunRequest,
    CoverageRunRequest,
    FormatRequest,
    ProjectQualitySummarySchema,
    QualityDashboardResponse,
    QualityExecutionSchema,
    QualityProfileCreate,
    QualityProfileRunRequest,
    QualityProfileSchema,
    QualityProfileUpdate,
    TestRunRequest,
    TestRunSchema,
)
from src.services.coverage_service import run_project_coverage
from src.services.formatter_service import execute_formatting
from src.services.lint_service import run_lint
from src.services.quality_detection_service import detect_tools_for_project
from src.services.test_runner_service import _serialize_run, start_test_run
from src.services.type_check_service import run_type_check


def _serialize_profile(profile: QualityProfile, project_name: Optional[str] = None) -> QualityProfileSchema:
    return QualityProfileSchema(
        id=profile.id,
        name=profile.name,
        description=profile.description,
        project_id=profile.project_id,
        project_name=project_name,
        configuration=profile.configuration or {},
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


def _serialize_execution(row: QualityExecution, project_name: Optional[str] = None) -> QualityExecutionSchema:
    return QualityExecutionSchema(
        id=row.id,
        profile_id=row.profile_id,
        project_id=row.project_id,
        project_name=project_name,
        check_kind=row.check_kind,
        tool_name=row.tool_name,
        status=row.status,
        error_count=row.error_count,
        warning_count=row.warning_count,
        summary=row.summary or {},
        started_at=row.started_at,
        completed_at=row.completed_at,
        duration=row.duration,
    )


def list_profiles(db: Session, project_id: Optional[int] = None) -> List[QualityProfileSchema]:
    query = db.query(QualityProfile)
    if project_id is not None:
        query = query.filter(QualityProfile.project_id == project_id)
    rows = query.order_by(QualityProfile.updated_at.desc()).all()
    names = {p.id: p.name for p in db.query(Project.id, Project.name).all()}
    return [_serialize_profile(r, names.get(r.project_id)) for r in rows]


def create_profile(db: Session, payload: QualityProfileCreate) -> QualityProfileSchema:
    existing = db.query(QualityProfile).filter(QualityProfile.name == payload.name.strip()).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Quality profile '{payload.name}' already exists.")
    project_name = None
    if payload.project_id is not None:
        proj = db.query(Project).filter(Project.id == payload.project_id).first()
        if proj is None:
            raise HTTPException(status_code=404, detail=f"Project {payload.project_id} not found.")
        project_name = proj.name

    row = QualityProfile(
        name=payload.name.strip(),
        description=payload.description,
        project_id=payload.project_id,
        configuration=payload.configuration.model_dump(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _serialize_profile(row, project_name)


def update_profile(db: Session, profile_id: int, payload: QualityProfileUpdate) -> QualityProfileSchema:
    row = db.query(QualityProfile).filter(QualityProfile.id == profile_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Quality profile {profile_id} not found.")
    if payload.name is not None:
        conflict = (
            db.query(QualityProfile)
            .filter(QualityProfile.name == payload.name.strip(), QualityProfile.id != profile_id)
            .first()
        )
        if conflict:
            raise HTTPException(status_code=409, detail=f"Profile name '{payload.name}' already exists.")
        row.name = payload.name.strip()
    if payload.description is not None:
        row.description = payload.description
    if payload.project_id is not None:
        proj = db.query(Project).filter(Project.id == payload.project_id).first()
        if proj is None:
            raise HTTPException(status_code=404, detail=f"Project {payload.project_id} not found.")
        row.project_id = payload.project_id
    if payload.configuration is not None:
        row.configuration = payload.configuration.model_dump()
    db.commit()
    db.refresh(row)
    proj_name = (
        db.query(Project.name).filter(Project.id == row.project_id).scalar()
        if row.project_id is not None
        else None
    )
    return _serialize_profile(row, proj_name)


def delete_profile(db: Session, profile_id: int) -> dict:
    row = db.query(QualityProfile).filter(QualityProfile.id == profile_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Quality profile {profile_id} not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "profile_id": profile_id}


def run_profile(
    db: Session,
    profile_id: int,
    payload: QualityProfileRunRequest,
) -> QualityExecutionSchema:
    """Execute configured checks in order for a project with validation and real failure tracking."""
    profile = db.query(QualityProfile).filter(QualityProfile.id == profile_id).first()
    if profile is None:
        raise HTTPException(status_code=404, detail=f"Quality profile {profile_id} not found.")

    target_project_id = payload.project_id or profile.project_id
    if not target_project_id:
        raise HTTPException(status_code=400, detail="Project ID is required to run an unassigned profile.")
    project = db.query(Project).filter(Project.id == target_project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail=f"Project {target_project_id} not found.")

    cfg = profile.configuration or {}
    timeout_sec = int(cfg.get("timeout_seconds") or 180)
    custom_test_cmd = cfg.get("test_command")
    if custom_test_cmd and not payload.confirm_custom_command:
        raise HTTPException(
            status_code=409,
            detail="Profile defines a custom test command and requires explicit confirmation (confirm_custom_command=true).",
        )

    steps = cfg.get("steps_order") or ["test", "lint", "format_check", "typecheck"]
    started_at = datetime.now(timezone.utc)
    t0 = time.monotonic()

    step_results: Dict[str, Any] = {}
    any_failed = False
    total_errors = 0
    total_warnings = 0

    for step in steps:
        if step == "test" and (cfg.get("test_framework") or custom_test_cmd):
            try:
                res = start_test_run(
                    db,
                    target_project_id,
                    TestRunRequest(
                        framework=cfg.get("test_framework"),
                        custom_command=custom_test_cmd,
                        confirm_custom_command=payload.confirm_custom_command,
                        timeout_seconds=timeout_sec,
                    ),
                )
                step_results["test"] = {"status": res.status, "run_id": res.id, "failed_tests": res.failed_tests}
                if res.status != "Passed":
                    any_failed = True
                    total_errors += res.failed_tests or 1
            except HTTPException as exc:
                step_results["test"] = {"status": "Error", "detail": exc.detail}
                any_failed = True
                total_errors += 1

        elif step == "lint" and cfg.get("lint_tool"):
            try:
                res = run_lint(
                    db,
                    target_project_id,
                    AnalysisRunRequest(tool_id=cfg.get("lint_tool"), timeout_seconds=timeout_sec),
                )
                step_results["lint"] = {"status": res.status, "errors": res.error_count, "warnings": res.warning_count}
                total_errors += res.error_count
                total_warnings += res.warning_count
                if res.status != "Passed":
                    any_failed = True
            except HTTPException as exc:
                step_results["lint"] = {"status": "Error", "detail": exc.detail}
                any_failed = True
                total_errors += 1

        elif step == "format_check" and cfg.get("format_tool"):
            try:
                res = execute_formatting(
                    db,
                    target_project_id,
                    FormatRequest(tool_id=cfg.get("format_tool"), timeout_seconds=timeout_sec),
                    write=False,
                )
                step_results["format_check"] = {"status": res.status, "changed_files": res.changed_files}
                if res.status != "Clean":
                    any_failed = True
            except HTTPException as exc:
                step_results["format_check"] = {"status": "Error", "detail": exc.detail}
                any_failed = True

        elif step == "typecheck" and cfg.get("typecheck_tool"):
            try:
                res = run_type_check(
                    db,
                    target_project_id,
                    AnalysisRunRequest(tool_id=cfg.get("typecheck_tool"), timeout_seconds=timeout_sec),
                )
                step_results["typecheck"] = {"status": res.status, "errors": res.error_count}
                total_errors += res.error_count
                total_warnings += res.warning_count
                if res.status != "Passed":
                    any_failed = True
            except HTTPException as exc:
                step_results["typecheck"] = {"status": "Error", "detail": exc.detail}
                any_failed = True
                total_errors += 1

        elif step == "coverage" and cfg.get("coverage_tool"):
            try:
                res = run_project_coverage(
                    db,
                    target_project_id,
                    CoverageRunRequest(tool_id=cfg.get("coverage_tool"), timeout_seconds=timeout_sec),
                )
                step_results["coverage"] = {"status": "Passed", "line_coverage": res.line_coverage}
            except HTTPException as exc:
                step_results["coverage"] = {"status": "Error", "detail": exc.detail}
                any_failed = True

    overall_status = "Failed" if any_failed else ("Passed" if step_results else "Error")
    exec_row = QualityExecution(
        profile_id=profile.id,
        project_id=target_project_id,
        check_kind="profile",
        tool_name=profile.name,
        status=overall_status,
        error_count=total_errors,
        warning_count=total_warnings,
        summary={"steps": step_results},
        started_at=started_at,
        completed_at=datetime.now(timezone.utc),
        duration=round(time.monotonic() - t0, 3),
    )
    db.add(exec_row)
    db.add(
        Activity(
            entity_type="quality",
            project_id=target_project_id,
            action=f"quality.profile_{overall_status.lower()}",
            message=f"Quality profile '{profile.name}' finished with status {overall_status}.",
        )
    )
    db.commit()
    db.refresh(exec_row)
    return _serialize_execution(exec_row, project.name)


def compute_project_quality_summary(db: Session, project: Project, include_tool_scan: bool = False) -> ProjectQualitySummarySchema:
    """Transparently calculate Healthy | Needs Attention | Failing | Not Checked from real checks."""
    latest_test = (
        db.query(TestRun)
        .options(selectinload(TestRun.findings))
        .filter(TestRun.project_id == project.id)
        .order_by(TestRun.started_at.desc(), TestRun.id.desc())
        .first()
    )
    latest_cov = (
        db.query(CoverageReport)
        .filter(CoverageReport.project_id == project.id)
        .order_by(CoverageReport.generated_at.desc(), CoverageReport.id.desc())
        .first()
    )
    latest_lint = (
        db.query(QualityExecution)
        .filter(QualityExecution.project_id == project.id, QualityExecution.check_kind == "lint")
        .order_by(QualityExecution.started_at.desc(), QualityExecution.id.desc())
        .first()
    )
    latest_type = (
        db.query(QualityExecution)
        .filter(QualityExecution.project_id == project.id, QualityExecution.check_kind == "typecheck")
        .order_by(QualityExecution.started_at.desc(), QualityExecution.id.desc())
        .first()
    )
    latest_format = (
        db.query(QualityExecution)
        .filter(QualityExecution.project_id == project.id, QualityExecution.check_kind == "format")
        .order_by(QualityExecution.started_at.desc(), QualityExecution.id.desc())
        .first()
    )

    contributing: List[str] = []
    timestamps: List[datetime] = []

    if latest_test is not None:
        contributing.append(f"Tests: {latest_test.status} ({latest_test.framework})")
        timestamps.append(latest_test.completed_at or latest_test.started_at)
    if latest_lint is not None:
        contributing.append(
            f"Lint ({latest_lint.tool_name}): {latest_lint.error_count} errors, {latest_lint.warning_count} warnings"
        )
        timestamps.append(latest_lint.completed_at or latest_lint.started_at)
    if latest_type is not None:
        contributing.append(
            f"Types ({latest_type.tool_name}): {latest_type.status} ({latest_type.error_count} errors)"
        )
        timestamps.append(latest_type.completed_at or latest_type.started_at)
    if latest_format is not None:
        contributing.append(f"Format ({latest_format.tool_name}): {latest_format.status}")
        timestamps.append(latest_format.completed_at or latest_format.started_at)
    if latest_cov is not None:
        contributing.append(f"Coverage: {latest_cov.line_coverage}%")
        timestamps.append(latest_cov.generated_at)

    lint_errors = latest_lint.error_count if latest_lint else 0
    lint_warnings = latest_lint.warning_count if latest_lint else 0
    type_errors = latest_type.error_count if latest_type else 0
    type_warnings = latest_type.warning_count if latest_type else 0

    if not contributing:
        status = "Not Checked"
    elif (
        (latest_test and latest_test.status in ("Failed", "Error"))
        or (latest_lint and (latest_lint.status in ("Failed", "Error") or latest_lint.error_count > 0))
        or (latest_type and (latest_type.status in ("Failed", "Error") or latest_type.error_count > 0))
    ):
        status = "Failing"
    elif (
        lint_warnings > 0
        or type_warnings > 0
        or (latest_test and latest_test.status in ("Canceled", "Unknown", "Queued", "Running"))
        or (latest_format and latest_format.status != "Passed")
    ):
        status = "Needs Attention"
    elif latest_test is None and latest_lint is None and latest_type is None:
        # Only coverage snapshot exists, no executable verification yet
        status = "Not Checked"
    else:
        status = "Healthy"

    installed_tools = 0
    if include_tool_scan:
        try:
            installed_tools = detect_tools_for_project(db, project.id).installed_count
        except HTTPException:
            installed_tools = 0

    return ProjectQualitySummarySchema(
        project_id=project.id,
        project_name=project.name,
        project_path=project.path,
        primary_technology=project.primary_technology,
        quality_status=status,
        contributing_checks=contributing,
        latest_test_run=_serialize_run(latest_test, project.name) if latest_test else None,
        coverage_percentage=latest_cov.line_coverage if latest_cov else None,
        lint_errors=lint_errors,
        lint_warnings=lint_warnings,
        type_errors=type_errors,
        type_warnings=type_warnings,
        last_quality_check_at=max(timestamps) if timestamps else None,
        installed_tools_count=installed_tools,
    )


def get_project_quality_summary(db: Session, project_id: int) -> ProjectQualitySummarySchema:
    project = db.query(Project).filter(Project.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found.")
    return compute_project_quality_summary(db, project, include_tool_scan=True)


def get_quality_dashboard(db: Session) -> QualityDashboardResponse:
    projects = db.query(Project).order_by(Project.updated_at.desc()).all()
    names = {p.id: p.name for p in projects}
    summaries = [compute_project_quality_summary(db, p, include_tool_scan=False) for p in projects]

    recent_tests_rows = (
        db.query(TestRun)
        .options(selectinload(TestRun.findings))
        .order_by(TestRun.started_at.desc(), TestRun.id.desc())
        .limit(15)
        .all()
    )
    recent_tests: List[TestRunSchema] = [
        _serialize_run(r, names.get(r.project_id)) for r in recent_tests_rows
    ]

    recent_exec_rows = (
        db.query(QualityExecution)
        .order_by(QualityExecution.started_at.desc(), QualityExecution.id.desc())
        .limit(20)
        .all()
    )
    recent_execs = [_serialize_execution(r, names.get(r.project_id)) for r in recent_exec_rows]

    activities = (
        db.query(Activity)
        .filter(Activity.entity_type == "quality")
        .order_by(Activity.created_at.desc())
        .limit(20)
        .all()
    )
    recent_activity = [
        {
            "id": a.id,
            "project_id": a.project_id,
            "action": a.action,
            "message": a.message,
            "created_at": a.created_at.isoformat(),
        }
        for a in activities
    ]

    return QualityDashboardResponse(
        projects=summaries,
        recent_tests=recent_tests,
        recent_executions=recent_execs,
        recent_activity=recent_activity,
    )
