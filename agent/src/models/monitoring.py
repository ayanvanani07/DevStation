"""Phase 13 SQLAlchemy models: activity events, monitoring alerts, preferences, and metric snapshots."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from database.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ActivityEvent(Base):
    """Structured DevStation operational activity event with severity and safe details."""

    __tablename__ = "monitoring_activity_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_module: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(96), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(24), default="info", nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    project_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    workspace_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("workspaces.id", ondelete="SET NULL"), nullable=True, index=True
    )
    entity_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(48), default="recorded", nullable=False, index=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False, index=True
    )


class MonitoringAlert(Base):
    """Deduplicated system and operational alerts with read/dismiss/resolved lifecycle."""

    __tablename__ = "monitoring_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dedupe_key: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    source_module: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(24), default="warning", nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    project_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    entity_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    is_dismissed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    occurrence_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False, index=True
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class MonitoringPreference(Base):
    """Singleton monitoring configuration: polling intervals, retention, and alert thresholds."""

    __tablename__ = "monitoring_preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    metrics_poll_interval_seconds: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    process_poll_interval_seconds: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    retention_days: Mapped[int] = mapped_column(Integer, default=14, nullable=False)
    max_snapshot_rows: Mapped[int] = mapped_column(Integer, default=720, nullable=False)
    max_activity_rows: Mapped[int] = mapped_column(Integer, default=2000, nullable=False)
    cpu_warning_threshold: Mapped[float] = mapped_column(Float, default=85.0, nullable=False)
    cpu_critical_threshold: Mapped[float] = mapped_column(Float, default=95.0, nullable=False)
    memory_warning_threshold: Mapped[float] = mapped_column(Float, default=85.0, nullable=False)
    memory_critical_threshold: Mapped[float] = mapped_column(Float, default=95.0, nullable=False)
    disk_warning_threshold: Mapped[float] = mapped_column(Float, default=88.0, nullable=False)
    disk_critical_threshold: Mapped[float] = mapped_column(Float, default=95.0, nullable=False)
    enable_resource_alerts: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    enable_docker_alerts: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    enable_desktop_notifications: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class SystemMetricSnapshot(Base):
    """Bounded historical system metric sample for monitoring charts."""

    __tablename__ = "monitoring_system_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cpu_percent: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    memory_percent: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    memory_used_mb: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    memory_total_mb: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    disk_percent: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    network_upload_bps: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    network_download_bps: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    active_processes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    devstation_processes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False, index=True
    )
