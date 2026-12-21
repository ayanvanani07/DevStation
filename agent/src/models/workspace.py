"""SQLAlchemy models for workspaces and many-to-many project memberships."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base, TimestampMixin, utc_now

if TYPE_CHECKING:
    from src.models.project import Project


class Workspace(Base, TimestampMixin):
    """Logical group of registered development projects."""

    __tablename__ = "workspaces"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    last_used_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )

    project_links: Mapped[List["WorkspaceProject"]] = relationship(
        "WorkspaceProject",
        back_populates="workspace",
        cascade="all, delete-orphan",
    )
    projects: Mapped[List["Project"]] = relationship(
        "Project",
        secondary="workspace_projects",
        back_populates="workspaces",
        viewonly=True,
    )


class WorkspaceProject(Base):
    """Association entity linking a workspace to a registered project."""

    __tablename__ = "workspace_projects"
    __table_args__ = (
        UniqueConstraint("workspace_id", "project_id", name="uq_workspace_project"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    added_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    workspace: Mapped["Workspace"] = relationship("Workspace", back_populates="project_links")
    project: Mapped["Project"] = relationship("Project", back_populates="workspace_links")
