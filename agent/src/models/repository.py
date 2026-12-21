"""SQLAlchemy model for registered Git repositories."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from src.models.project import Project


class Repository(Base, TimestampMixin):
    """Represents a registered local Git repository linked optionally to a Project."""

    __tablename__ = "repositories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    repository_path: Mapped[str] = mapped_column(
        String(1024), unique=True, nullable=False, index=True
    )
    normalized_path: Mapped[str] = mapped_column(
        String(1024), unique=True, nullable=False, index=True
    )
    repository_name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    current_branch: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    default_branch: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    latest_commit_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    latest_commit_message: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    last_scanned_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    project: Mapped[Optional["Project"]] = relationship(
        "Project",
        back_populates="repositories",
    )
