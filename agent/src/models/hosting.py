"""SQLAlchemy models for Phase 8 Hosting & Deployment Management."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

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


class HostingConnection(Base, TimestampMixin):
    """Connected external hosting provider account (Vercel, Netlify, GitHub Pages)."""

    __tablename__ = "hosting_connections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    account_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    account_name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    account_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    credential_reference: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    connection_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="disconnected", index=True
    )
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    connected_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )

    hosted_projects: Mapped[List["HostedProject"]] = relationship(
        "HostedProject",
        back_populates="hosting_connection",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class HostedProject(Base, TimestampMixin):
    """Registered hosted project or site synced from a connected provider."""

    __tablename__ = "hosted_projects"
    __table_args__ = (
        UniqueConstraint(
            "hosting_connection_id",
            "provider_project_id",
            name="uq_hosted_project_provider_id",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hosting_connection_id: Mapped[int] = mapped_column(
        ForeignKey("hosting_connections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    local_project_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    provider_project_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    repository_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    production_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    framework: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    production_branch: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    configuration_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    hosting_connection: Mapped["HostingConnection"] = relationship(
        "HostingConnection",
        back_populates="hosted_projects",
    )
    deployments: Mapped[List["Deployment"]] = relationship(
        "Deployment",
        back_populates="hosted_project",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    environment_variables: Mapped[List["EnvironmentVariableReference"]] = relationship(
        "EnvironmentVariableReference",
        back_populates="hosted_project",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class Deployment(Base):
    """Persisted deployment record synchronized from or triggered through a provider."""

    __tablename__ = "deployments"
    __table_args__ = (
        UniqueConstraint(
            "hosted_project_id",
            "provider_deployment_id",
            name="uq_deployment_project_provider_id",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hosted_project_id: Mapped[int] = mapped_column(
        ForeignKey("hosted_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider_deployment_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    branch: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    commit_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    environment: Mapped[str] = mapped_column(
        String(48), nullable=False, default="production", index=True
    )
    deployment_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="Unknown", index=True
    )
    provider_status: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    deployment_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    trigger_type: Mapped[str] = mapped_column(String(48), nullable=False, default="manual")
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    hosted_project: Mapped["HostedProject"] = relationship(
        "HostedProject",
        back_populates="deployments",
    )
    log_references: Mapped[List["DeploymentLogReference"]] = relationship(
        "DeploymentLogReference",
        back_populates="deployment",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class DeploymentLogReference(Base, TimestampMixin):
    """Metadata reference to remote provider deployment logs (never duplicates unlimited raw secrets)."""

    __tablename__ = "deployment_log_references"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deployment_id: Mapped[int] = mapped_column(
        ForeignKey("deployments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider_log_endpoint: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    log_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_fetched_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    deployment: Mapped["Deployment"] = relationship(
        "Deployment",
        back_populates="log_references",
    )


class EnvironmentVariableReference(Base, TimestampMixin):
    """Provider environment variable metadata reference (never stores plaintext secret values)."""

    __tablename__ = "environment_variable_references"
    __table_args__ = (
        UniqueConstraint(
            "hosted_project_id",
            "variable_name",
            "environment",
            name="uq_env_var_project_name_env",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hosted_project_id: Mapped[int] = mapped_column(
        ForeignKey("hosted_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider_variable_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    variable_name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    environment: Mapped[str] = mapped_column(String(48), nullable=False, default="production")
    is_secret: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    hosted_project: Mapped["HostedProject"] = relationship(
        "HostedProject",
        back_populates="environment_variables",
    )
