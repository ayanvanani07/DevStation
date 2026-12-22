"""SQLAlchemy models for Phase 10 Testing & Code Quality Management."""

from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base, TimestampMixin, utc_now


class TestRun(Base):
    """Persisted test execution record with bounded stdout/stderr retention."""

    __tablename__ = "test_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    framework: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    command: Mapped[str] = mapped_column(Text, nullable=False)
    target_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    test_selector: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Queued", index=True)
    exit_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_tests: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    passed_tests: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    failed_tests: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    skipped_tests: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    pending_tests: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    parsed_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    duration: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    stdout_excerpt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    stderr_excerpt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    output_truncated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    owner_pid: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )

    findings: Mapped[List["TestFinding"]] = relationship(
        "TestFinding",
        back_populates="test_run",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    coverage_reports: Mapped[List["CoverageReport"]] = relationship(
        "CoverageReport",
        back_populates="test_run",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class TestFinding(Base):
    """Individual failed or notable test case result extracted from structured reports."""

    __tablename__ = "test_findings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    test_run_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("test_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    test_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    line_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="Error")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    stack_trace: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    test_run: Mapped["TestRun"] = relationship("TestRun", back_populates="findings")


class CoverageReport(Base):
    """Parsed code coverage summary and per-file breakdown."""

    __tablename__ = "coverage_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    test_run_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("test_runs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    report_format: Mapped[str] = mapped_column(String(48), nullable=False)
    report_path: Mapped[str] = mapped_column(String(512), nullable=False)
    line_coverage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    statement_coverage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    branch_coverage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    function_coverage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    covered_lines: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_lines: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    file_breakdown: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )

    test_run: Mapped[Optional["TestRun"]] = relationship(
        "TestRun", back_populates="coverage_reports"
    )


class QualityFinding(Base):
    """Lint or type-checking finding normalized from real tool output."""

    __tablename__ = "quality_findings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    run_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    check_kind: Mapped[str] = mapped_column(
        String(32), nullable=False, default="lint", index=True
    )  # lint | typecheck
    tool_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    file_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    line_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    column_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="Warning", index=True)
    rule_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    suggestion: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )


class QualityProfile(TimestampMixin, Base):
    """Reusable project quality check profile."""

    __tablename__ = "quality_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, unique=True, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    project_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    configuration: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    executions: Mapped[List["QualityExecution"]] = relationship(
        "QualityExecution",
        back_populates="profile",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class QualityExecution(Base):
    """Recorded execution of a quality profile or standalone lint/type check."""

    __tablename__ = "quality_executions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("quality_profiles.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    project_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    check_kind: Mapped[str] = mapped_column(
        String(32), nullable=False, default="profile", index=True
    )  # profile | lint | typecheck | format
    tool_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Queued", index=True)
    error_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    warning_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    summary: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    profile: Mapped[Optional["QualityProfile"]] = relationship(
        "QualityProfile", back_populates="executions"
    )
