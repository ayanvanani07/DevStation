"""SQLAlchemy models for Phase 7 Database Management."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base, TimestampMixin


class DatabaseConnection(Base, TimestampMixin):
    """Saved database connection profile (SQLite, PostgreSQL, or MySQL)."""

    __tablename__ = "database_connections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    database_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    host: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    port: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    database_name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    username: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    sqlite_file_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    credential_reference: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    ssl_configuration: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    is_read_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_connected_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )

    history_entries: Mapped[List["DatabaseQueryHistory"]] = relationship(
        "DatabaseQueryHistory",
        back_populates="connection",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    saved_queries: Mapped[List["SavedQuery"]] = relationship(
        "SavedQuery",
        back_populates="connection",
        passive_deletes=True,
    )


class DatabaseQueryHistory(Base):
    """Execution history log for SQL queries (credentials and params excluded)."""

    __tablename__ = "database_query_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    connection_id: Mapped[int] = mapped_column(
        ForeignKey("database_connections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    query_text: Mapped[str] = mapped_column(Text, nullable=False)
    execution_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    execution_duration: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    returned_row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    executed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    connection: Mapped["DatabaseConnection"] = relationship(
        "DatabaseConnection",
        back_populates="history_entries",
    )


class SavedQuery(Base, TimestampMixin):
    """Persisted user SQL queries grouped by folder."""

    __tablename__ = "saved_queries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    query_text: Mapped[str] = mapped_column(Text, nullable=False)
    connection_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("database_connections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    folder_name: Mapped[str] = mapped_column(
        String(120), nullable=False, default="General", index=True
    )

    connection: Mapped[Optional["DatabaseConnection"]] = relationship(
        "DatabaseConnection",
        back_populates="saved_queries",
    )
