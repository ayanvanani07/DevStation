"""FastAPI HTTP routes for Phase 10 Testing & Code Quality Management."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from database.connection import get_db
from src.schema.quality_schema import (
    AnalysisRunRequest,
    AnalysisRunResponse,
    CoverageReportSchema,
    CoverageRunRequest,
    FormatRequest,
    FormatResponse,
    ProjectQualitySummarySchema,
    ProjectToolsResponse,
    QualityDashboardResponse,
    QualityExecutionSchema,
    QualityFindingSchema,
    QualityProfileCreate,
    QualityProfileRunRequest,
    QualityProfileSchema,
    QualityProfileUpdate,
    TestRunRequest,
    TestRunSchema,
)
from src.services import (
    coverage_service,
    formatter_service,
    lint_service,
    quality_detection_service,
    quality_profile_service,
    test_runner_service,
    type_check_service,
)

router = APIRouter(prefix="/quality", tags=["Testing & Code Quality"])


# --- Dashboard & Project Summary ---

@router.get("/dashboard", response_model=QualityDashboardResponse)
def get_quality_dashboard(db: Session = Depends(get_db)) -> QualityDashboardResponse:
    return quality_profile_service.get_quality_dashboard(db)


@router.get("/projects/{project_id}/summary", response_model=ProjectQualitySummarySchema)
def get_project_quality_summary(
    project_id: int,
    db: Session = Depends(get_db),
) -> ProjectQualitySummarySchema:
    return quality_profile_service.get_project_quality_summary(db, project_id)


# --- Tool Detection ---

@router.get("/projects/{project_id}/tools", response_model=ProjectToolsResponse)
def get_project_tools(
    project_id: int,
    db: Session = Depends(get_db),
) -> ProjectToolsResponse:
    return quality_detection_service.detect_tools_for_project(db, project_id, force_scan=False)


@router.post("/projects/{project_id}/scan", response_model=ProjectToolsResponse)
def scan_project_tools(
    project_id: int,
    db: Session = Depends(get_db),
) -> ProjectToolsResponse:
    return quality_detection_service.detect_tools_for_project(db, project_id, force_scan=True)


# --- Test Runner & History ---

@router.post("/projects/{project_id}/tests/run", response_model=TestRunSchema, status_code=201)
def run_project_tests(
    project_id: int,
    payload: TestRunRequest,
    db: Session = Depends(get_db),
) -> TestRunSchema:
    return test_runner_service.start_test_run(db, project_id, payload)


@router.get("/tests", response_model=List[TestRunSchema])
def list_test_runs(
    project_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> List[TestRunSchema]:
    return test_runner_service.list_test_runs(
        db,
        project_id=project_id,
        status=status,
        search=search,
        limit=limit,
    )


@router.get("/tests/{run_id}", response_model=TestRunSchema)
def get_test_run(run_id: int, db: Session = Depends(get_db)) -> TestRunSchema:
    return test_runner_service.get_test_run(db, run_id)


@router.post("/tests/{run_id}/cancel", response_model=TestRunSchema)
def cancel_test_run(run_id: int, db: Session = Depends(get_db)) -> TestRunSchema:
    return test_runner_service.cancel_test_run(db, run_id)


@router.post("/tests/{run_id}/rerun", response_model=TestRunSchema, status_code=201)
def rerun_test_run(
    run_id: int,
    async_run: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> TestRunSchema:
    return test_runner_service.rerun_test_run(db, run_id, async_run=async_run)


@router.delete("/tests/{run_id}")
def delete_test_run(run_id: int, db: Session = Depends(get_db)) -> dict:
    return test_runner_service.delete_test_run(db, run_id)


@router.delete("/tests")
def clear_test_history(
    project_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    return test_runner_service.clear_test_history(db, project_id=project_id)


# --- Coverage ---

@router.get("/projects/{project_id}/coverage", response_model=CoverageReportSchema)
def get_project_coverage(
    project_id: int,
    db: Session = Depends(get_db),
) -> CoverageReportSchema:
    return coverage_service.get_project_coverage(db, project_id)


@router.post("/projects/{project_id}/coverage/run", response_model=CoverageReportSchema)
def run_project_coverage(
    project_id: int,
    payload: CoverageRunRequest,
    db: Session = Depends(get_db),
) -> CoverageReportSchema:
    return coverage_service.run_project_coverage(db, project_id, payload)


# --- Linting & Findings ---

@router.post("/projects/{project_id}/lint/run", response_model=AnalysisRunResponse)
def run_project_lint(
    project_id: int,
    payload: AnalysisRunRequest,
    db: Session = Depends(get_db),
) -> AnalysisRunResponse:
    return lint_service.run_lint(db, project_id, payload)


@router.get("/projects/{project_id}/findings", response_model=List[QualityFindingSchema])
def list_project_findings(
    project_id: int,
    check_kind: Optional[str] = Query(default=None),
    tool_name: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    file_path: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[QualityFindingSchema]:
    return lint_service.list_project_findings(
        db,
        project_id=project_id,
        check_kind=check_kind,
        tool_name=tool_name,
        severity=severity,
        file_path=file_path,
        search=search,
    )


# --- Formatting ---

@router.post("/projects/{project_id}/format/check", response_model=FormatResponse)
def check_project_formatting(
    project_id: int,
    payload: FormatRequest,
    db: Session = Depends(get_db),
) -> FormatResponse:
    return formatter_service.execute_formatting(db, project_id, payload, write=False)


@router.post("/projects/{project_id}/format/run", response_model=FormatResponse)
def run_project_formatting(
    project_id: int,
    payload: FormatRequest,
    db: Session = Depends(get_db),
) -> FormatResponse:
    return formatter_service.execute_formatting(db, project_id, payload, write=True)


# --- Type Checking ---

@router.post("/projects/{project_id}/types/run", response_model=AnalysisRunResponse)
def run_project_type_check(
    project_id: int,
    payload: AnalysisRunRequest,
    db: Session = Depends(get_db),
) -> AnalysisRunResponse:
    return type_check_service.run_type_check(db, project_id, payload)


# --- Quality Profiles ---

@router.get("/profiles", response_model=List[QualityProfileSchema])
def list_quality_profiles(
    project_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[QualityProfileSchema]:
    return quality_profile_service.list_profiles(db, project_id=project_id)


@router.post("/profiles", response_model=QualityProfileSchema, status_code=201)
def create_quality_profile(
    payload: QualityProfileCreate,
    db: Session = Depends(get_db),
) -> QualityProfileSchema:
    return quality_profile_service.create_profile(db, payload)


@router.patch("/profiles/{profile_id}", response_model=QualityProfileSchema)
def update_quality_profile(
    profile_id: int,
    payload: QualityProfileUpdate,
    db: Session = Depends(get_db),
) -> QualityProfileSchema:
    return quality_profile_service.update_profile(db, profile_id, payload)


@router.delete("/profiles/{profile_id}")
def delete_quality_profile(profile_id: int, db: Session = Depends(get_db)) -> dict:
    return quality_profile_service.delete_profile(db, profile_id)


@router.post("/profiles/{profile_id}/run", response_model=QualityExecutionSchema)
def run_quality_profile(
    profile_id: int,
    payload: QualityProfileRunRequest,
    db: Session = Depends(get_db),
) -> QualityExecutionSchema:
    return quality_profile_service.run_profile(db, profile_id, payload)
