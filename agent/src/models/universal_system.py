"""SQLAlchemy models for Universal System Intelligence and Version/Release Management."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from database.base import Base, TimestampMixin


class SystemProfile(Base, TimestampMixin):
    """Persisted normalized snapshot of the local host OS, architecture, and privilege state."""

    __tablename__ = "system_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, default="active_host")
    platform_family: Mapped[str] = mapped_column(String(32), nullable=False)
    os_name: Mapped[str] = mapped_column(String(64), nullable=False)
    os_version: Mapped[str] = mapped_column(String(128), nullable=False)
    os_release: Mapped[str] = mapped_column(String(64), nullable=False)
    os_build: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    distro_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    distro_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    architecture: Mapped[str] = mapped_column(String(32), nullable=False)
    hostname: Mapped[str] = mapped_column(String(128), nullable=False)
    privilege_level: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")
    is_elevated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    wsl_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    display_server: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    runtime_verified_host: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    details_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PlatformAdapterStatus(Base, TimestampMixin):
    """Tracked status of registered OS platform adapters."""

    __tablename__ = "platform_adapter_statuses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    adapter_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    platform_family: Mapped[str] = mapped_column(String(32), nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    adapter_version: Mapped[str] = mapped_column(String(32), nullable=False, default="1.0.0")
    active_on_host: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    runtime_verified_on_host: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="contract_only")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CapabilityAssessmentRecord(Base, TimestampMixin):
    """Persisted capability evaluation snapshot across the current system."""

    __tablename__ = "capability_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    capability_id: Mapped[str] = mapped_column(String(96), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    module_owner: Mapped[str] = mapped_column(String(64), nullable=False)
    state: Mapped[str] = mapped_column(String(32), nullable=False)
    permission_category: Mapped[str] = mapped_column(String(48), nullable=False, default="none")
    available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    degraded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    implementation_backend: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    fallback_strategy: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    remediation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ReleaseChannelPreference(Base, TimestampMixin):
    """User-controlled release channel and update verification policy."""

    __tablename__ = "release_channel_preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    preference_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, default="default")
    channel: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    auto_check_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    allow_prerelease: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    require_signature: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_checked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_known_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)


class ReleaseNoteEntry(Base, TimestampMixin):
    """Structured release history & changelog metadata stored locally in SQLite."""

    __tablename__ = "release_note_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    channel: Mapped[str] = mapped_column(String(32), nullable=False, default="rc")
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    highlights_json: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    breaking_changes_json: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    min_schema_version: Mapped[str] = mapped_column(String(32), nullable=False, default="0016")
    released_at: Mapped[str] = mapped_column(String(32), nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
