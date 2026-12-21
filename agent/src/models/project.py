"""SQLAlchemy models for registered development projects and detected technologies."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from src.models.repository import Repository
    from src.models.workspace import Workspace, WorkspaceProject


class Project(Base, TimestampMixin):
    """Represents a locally registered development project."""

    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    path: Mapped[str] = mapped_column(String(1024), unique=True, nullable=False, index=True)
    normalized_path: Mapped[str] = mapped_column(
        String(1024), unique=True, nullable=False, index=True
    )
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(
        String(80), nullable=False, default="application", index=True
    )
    primary_technology: Mapped[str] = mapped_column(
        String(80), nullable=False, default="unknown", index=True
    )
    detected_technologies: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    detected_frameworks: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    package_manager: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    tags: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    has_git: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    git_branch: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    git_remote_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    is_favorite: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    last_opened_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )

    technologies: Mapped[List["ProjectTechnology"]] = relationship(
        "ProjectTechnology",
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="ProjectTechnology.id",
    )
    workspace_links: Mapped[List["WorkspaceProject"]] = relationship(
        "WorkspaceProject",
        back_populates="project",
        cascade="all, delete-orphan",
    )
    workspaces: Mapped[List["Workspace"]] = relationship(
        "Workspace",
        secondary="workspace_projects",
        back_populates="projects",
        viewonly=True,
    )
    repositories: Mapped[List["Repository"]] = relationship(
        "Repository",
        back_populates="project",
    )


class ProjectTechnology(Base):
    """Normalized technology/framework detection item belonging to a project."""

    __tablename__ = "project_technologies"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "name",
            "category",
            "detection_source",
            name="uq_project_tech_source",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    detection_source: Mapped[str] = mapped_column(String(255), nullable=False)

    project: Mapped["Project"] = relationship("Project", back_populates="technologies")
