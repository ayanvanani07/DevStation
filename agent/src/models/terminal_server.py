"""Phase 4 SQLAlchemy models: Terminal profiles/sessions/history/presets & Local servers/groups."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base, TimestampMixin


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TerminalProfile(Base, TimestampMixin):
    """Saved terminal shell, directory, safe env vars, and font appearance profile."""

    __tablename__ = "terminal_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    shell_type: Mapped[str] = mapped_column(String(48), nullable=False)
    starting_directory: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    env_vars: Mapped[Dict[str, str]] = mapped_column(JSON, default=dict, nullable=False)
    startup_command: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    startup_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    font_size: Mapped[int] = mapped_column(Integer, default=13, nullable=False)
    font_family: Mapped[str] = mapped_column(String(160), default="'JetBrains Mono', monospace", nullable=False)
    theme_mode: Mapped[str] = mapped_column(String(32), default="monochrome-dark", nullable=False)


class TerminalSession(Base):
    """Persisted metadata for interactive/managed terminal tabs and split layouts."""

    __tablename__ = "terminal_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_uid: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    shell_type: Mapped[str] = mapped_column(String(48), nullable=False)
    shell_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    working_directory: Mapped[str] = mapped_column(String(1024), nullable=False)
    project_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    profile_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("terminal_profiles.id", ondelete="SET NULL"), nullable=True
    )
    pty_backend: Mapped[str] = mapped_column(String(24), default="conpty", nullable=False)
    pid: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="starting", nullable=False, index=True)
    exit_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cols: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    rows: Mapped[int] = mapped_column(Integer, default=28, nullable=False)
    split_group: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class TerminalCommandHistory(Base):
    """Redacted command history executed via DevStation terminals."""

    __tablename__ = "terminal_command_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_uid: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    project_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    shell_type: Mapped[str] = mapped_column(String(48), nullable=False)
    working_directory: Mapped[str] = mapped_column(String(1024), nullable=False)
    command_redacted: Mapped[str] = mapped_column(Text, nullable=False)
    exit_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="submitted", nullable=False)
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)


class CommandPreset(Base):
    """Configurable development command presets."""

    __tablename__ = "command_presets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="general")
    technology: Mapped[str] = mapped_column(String(64), nullable=False, default="any")
    command: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class LocalServer(Base, TimestampMixin):
    """Persistent configuration and verified runtime state for local development servers."""

    __tablename__ = "local_servers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    project_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    workspace_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("workspaces.id", ondelete="SET NULL"), nullable=True, index=True
    )
    server_type: Mapped[str] = mapped_column(String(64), default="custom", nullable=False)
    working_directory: Mapped[str] = mapped_column(String(1024), nullable=False)
    startup_command: Mapped[str] = mapped_column(Text, nullable=False)
    stop_signal: Mapped[str] = mapped_column(String(24), default="terminate", nullable=False)
    env_vars: Mapped[Dict[str, str]] = mapped_column(JSON, default=dict, nullable=False)
    expected_port: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    host: Mapped[str] = mapped_column(String(64), default="127.0.0.1", nullable=False)
    health_check_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    health_check_type: Mapped[str] = mapped_column(String(16), default="http", nullable=False)
    expected_status_code: Mapped[int] = mapped_column(Integer, default=200, nullable=False)
    health_interval_seconds: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    health_timeout_seconds: Mapped[float] = mapped_column(Float, default=3.0, nullable=False)
    failure_threshold: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="stopped", nullable=False, index=True)
    pid: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    exit_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    health_status: Mapped[str] = mapped_column(String(24), default="unknown", nullable=False)
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_health_check_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_healthy_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_response_time_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    stopped_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class ServerGroup(Base, TimestampMixin):
    """Named stack of registered local servers with ordered startup dependencies."""

    __tablename__ = "server_groups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    project_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    workspace_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("workspaces.id", ondelete="SET NULL"), nullable=True, index=True
    )

    members: Mapped[List["ServerGroupMember"]] = relationship(
        "ServerGroupMember",
        back_populates="group",
        cascade="all, delete-orphan",
        order_by="ServerGroupMember.startup_order",
        passive_deletes=True,
    )


class ServerGroupMember(Base):
    """Ordered server entry inside a ServerGroup with explicit dependency target."""

    __tablename__ = "server_group_members"
    __table_args__ = (
        UniqueConstraint("group_id", "server_id", name="uq_server_group_member"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    group_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("server_groups.id", ondelete="CASCADE"), nullable=False, index=True
    )
    server_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("local_servers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    startup_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    depends_on_server_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("local_servers.id", ondelete="SET NULL"), nullable=True
    )
    wait_for_ready: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    group: Mapped["ServerGroup"] = relationship("ServerGroup", back_populates="members")


class ServerLogMetadata(Base):
    """Metadata pointing to bounded rotating server log file on disk."""

    __tablename__ = "server_log_metadata"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    server_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("local_servers.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    log_file_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    total_lines: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_write_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
