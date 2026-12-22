"""Pydantic schemas for Phase 10 Testing & Code Quality endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class DetectedQualityToolSchema(BaseModel):
    tool_id: str
    name: str
    ecosystem: str
    category: str
    installed: bool
    scope: str
    executable_path: Optional[str] = None
    version: Optional[str] = None
    config_files: List[str] = Field(default_factory=list)
    available_scripts: List[str] = Field(default_factory=list)
    diagnostic: Optional[str] = None
    supports_file_target: bool = True
    supports_test_selector: bool = False
    supports_coverage: bool = False


class ProjectToolsResponse(BaseModel):
    project_id: int
    project_name: str
    project_path: str
    scanned_at: datetime
    installed_count: int
    missing_count: int
    tools: List[DetectedQualityToolSchema]


class TestRunRequest(BaseModel):
    framework: Optional[str] = Field(default=None, max_length=64)
    target_path: Optional[str] = Field(default=None, max_length=512)
    test_selector: Optional[str] = Field(default=None, max_length=200)
    custom_command: Optional[str] = Field(default=None, max_length=512)
    confirm_custom_command: bool = False
    timeout_seconds: int = Field(default=180, ge=5, le=900)
    async_run: bool = False


class TestFindingSchema(BaseModel):
    id: int
    test_run_id: int
    test_name: str
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    severity: str
    message: str
    stack_trace: Optional[str] = None

    model_config = {"from_attributes": True}


class TestRunSchema(BaseModel):
    id: int
    project_id: int
    project_name: Optional[str] = None
    framework: str
    command: str
    target_path: Optional[str] = None
    test_selector: Optional[str] = None
    status: str
    exit_code: Optional[int] = None
    total_tests: Optional[int] = None
    passed_tests: Optional[int] = None
    failed_tests: Optional[int] = None
    skipped_tests: Optional[int] = None
    pending_tests: Optional[int] = None
    parsed_available: bool
    duration: Optional[float] = None
    stdout_excerpt: Optional[str] = None
    stderr_excerpt: Optional[str] = None
    output_truncated: bool = False
    owner_pid: Optional[int] = None
    started_at: datetime
    completed_at: Optional[datetime] = None
    findings: List[TestFindingSchema] = Field(default_factory=list)


class CoverageFileSchema(BaseModel):
    file_path: Optional[str] = None
    line_coverage: Optional[float] = None
    covered_lines: Optional[int] = None
    total_lines: Optional[int] = None
    uncovered_lines: List[int] = Field(default_factory=list)


class CoverageReportSchema(BaseModel):
    id: Optional[int] = None
    project_id: int
    test_run_id: Optional[int] = None
    has_report: bool = True
    is_stale: bool = False
    report_format: Optional[str] = None
    report_path: Optional[str] = None
    line_coverage: Optional[float] = None
    statement_coverage: Optional[float] = None
    branch_coverage: Optional[float] = None
    function_coverage: Optional[float] = None
    covered_lines: Optional[int] = None
    total_lines: Optional[int] = None
    file_breakdown: List[CoverageFileSchema] = Field(default_factory=list)
    generated_at: Optional[datetime] = None
    diagnostic: Optional[str] = None


class CoverageRunRequest(BaseModel):
    tool_id: Optional[str] = Field(default=None, max_length=64)
    target_path: Optional[str] = Field(default=None, max_length=512)
    timeout_seconds: int = Field(default=180, ge=5, le=900)


class QualityFindingSchema(BaseModel):
    id: int
    project_id: int
    run_id: str
    check_kind: str
    tool_name: str
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    column_number: Optional[int] = None
    severity: str
    rule_id: Optional[str] = None
    message: str
    suggestion: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class AnalysisRunRequest(BaseModel):
    tool_id: Optional[str] = Field(default=None, max_length=64)
    target_path: Optional[str] = Field(default=None, max_length=512)
    timeout_seconds: int = Field(default=120, ge=5, le=900)


class AnalysisRunResponse(BaseModel):
    execution_id: int
    run_id: str
    project_id: int
    check_kind: str
    tool_name: str
    status: str
    exit_code: Optional[int] = None
    error_count: int
    warning_count: int
    findings: List[QualityFindingSchema] = Field(default_factory=list)
    raw_output: str = ""
    duration: float


class FormatRequest(BaseModel):
    tool_id: Optional[str] = Field(default=None, max_length=64)
    target_path: Optional[str] = Field(default=None, max_length=512)
    confirm_format: bool = False
    timeout_seconds: int = Field(default=120, ge=5, le=600)


class FormatResponse(BaseModel):
    project_id: int
    tool_name: str
    mode: str  # check | format
    status: str  # Clean | Needs Formatting | Formatted | Error
    changed_files: List[str] = Field(default_factory=list)
    preview_diff: str = ""
    raw_output: str = ""
    exit_code: Optional[int] = None
    duration: float


class QualityProfileConfiguration(BaseModel):
    test_framework: Optional[str] = None
    test_command: Optional[str] = None
    lint_tool: Optional[str] = None
    lint_command: Optional[str] = None
    format_tool: Optional[str] = None
    typecheck_tool: Optional[str] = None
    typecheck_command: Optional[str] = None
    coverage_tool: Optional[str] = None
    steps_order: List[str] = Field(
        default_factory=lambda: ["test", "lint", "format_check", "typecheck"]
    )
    timeout_seconds: int = Field(default=180, ge=5, le=900)


class QualityProfileCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: Optional[str] = Field(default=None, max_length=1000)
    project_id: Optional[int] = None
    configuration: QualityProfileConfiguration = Field(default_factory=QualityProfileConfiguration)


class QualityProfileUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    description: Optional[str] = Field(default=None, max_length=1000)
    project_id: Optional[int] = None
    configuration: Optional[QualityProfileConfiguration] = None


class QualityProfileRunRequest(BaseModel):
    project_id: Optional[int] = None
    confirm_custom_command: bool = False


class QualityProfileSchema(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    project_id: Optional[int] = None
    project_name: Optional[str] = None
    configuration: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class QualityExecutionSchema(BaseModel):
    id: int
    profile_id: Optional[int] = None
    project_id: int
    project_name: Optional[str] = None
    check_kind: str
    tool_name: Optional[str] = None
    status: str
    error_count: int
    warning_count: int
    summary: Dict[str, Any] = Field(default_factory=dict)
    started_at: datetime
    completed_at: Optional[datetime] = None
    duration: Optional[float] = None


class ProjectQualitySummarySchema(BaseModel):
    project_id: int
    project_name: str
    project_path: str
    primary_technology: Optional[str] = None
    quality_status: str  # Healthy | Needs Attention | Failing | Not Checked
    contributing_checks: List[str] = Field(default_factory=list)
    latest_test_run: Optional[TestRunSchema] = None
    coverage_percentage: Optional[float] = None
    lint_errors: int = 0
    lint_warnings: int = 0
    type_errors: int = 0
    type_warnings: int = 0
    last_quality_check_at: Optional[datetime] = None
    installed_tools_count: int = 0


class QualityDashboardResponse(BaseModel):
    projects: List[ProjectQualitySummarySchema]
    recent_tests: List[TestRunSchema]
    recent_executions: List[QualityExecutionSchema]
    recent_activity: List[Dict[str, Any]]
