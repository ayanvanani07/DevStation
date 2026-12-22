"""SQLAlchemy models for Phase 6 API Workbench (collections, requests, environments, secrets, history)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base, TimestampMixin, utc_now

if TYPE_CHECKING:
    from src.models.workspace import Workspace


class ApiSecret(Base, TimestampMixin):
    """Encrypted credential blob stored separately from plaintext request/env rows."""

    __tablename__ = "api_secrets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    secret_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    encrypted_blob: Mapped[str] = mapped_column(Text, nullable=False)
    encryption_scheme: Mapped[str] = mapped_column(String(32), nullable=False, default="dpapi")


class ApiCollection(Base, TimestampMixin):
    """Collection grouping folders and saved HTTP requests."""

    __tablename__ = "api_collections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    workspace_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("workspaces.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    workspace: Mapped[Optional["Workspace"]] = relationship("Workspace")
    folders: Mapped[List["ApiFolder"]] = relationship(
        "ApiFolder",
        back_populates="collection",
        cascade="all, delete-orphan",
        order_by="ApiFolder.position, ApiFolder.id",
    )
    requests: Mapped[List["ApiSavedRequest"]] = relationship(
        "ApiSavedRequest",
        back_populates="collection",
        cascade="all, delete-orphan",
        order_by="ApiSavedRequest.position, ApiSavedRequest.id",
    )


class ApiFolder(Base, TimestampMixin):
    """Nested folder inside an API collection."""

    __tablename__ = "api_folders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    collection_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("api_collections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    parent_folder_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("api_folders.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    collection: Mapped["ApiCollection"] = relationship("ApiCollection", back_populates="folders")
    requests: Mapped[List["ApiSavedRequest"]] = relationship(
        "ApiSavedRequest",
        back_populates="folder",
        order_by="ApiSavedRequest.position, ApiSavedRequest.id",
    )


class ApiSavedRequest(Base, TimestampMixin):
    """Saved HTTP request configuration with optional assertions and collection/folder membership."""

    __tablename__ = "api_saved_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    collection_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("api_collections.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    folder_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("api_folders.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    method: Mapped[str] = mapped_column(String(16), nullable=False, default="GET", index=True)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    request_configuration: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    collection: Mapped[Optional["ApiCollection"]] = relationship(
        "ApiCollection", back_populates="requests"
    )
    folder: Mapped[Optional["ApiFolder"]] = relationship("ApiFolder", back_populates="requests")


class ApiEnvironment(Base, TimestampMixin):
    """Named variable environment (global, active environment, or collection-scoped)."""

    __tablename__ = "api_environments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    scope: Mapped[str] = mapped_column(
        String(32), nullable=False, default="environment", index=True
    )
    collection_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("api_collections.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    variables: Mapped[List["ApiEnvironmentVariable"]] = relationship(
        "ApiEnvironmentVariable",
        back_populates="environment",
        cascade="all, delete-orphan",
        order_by="ApiEnvironmentVariable.id",
    )


class ApiEnvironmentVariable(Base, TimestampMixin):
    """Key-value variable inside an ApiEnvironment; sensitive values use vault references."""

    __tablename__ = "api_environment_variables"
    __table_args__ = (
        UniqueConstraint("environment_id", "key", name="uq_api_env_var_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    environment_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("api_environments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    key: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    plain_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    value_reference: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    is_sensitive: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    environment: Mapped["ApiEnvironment"] = relationship(
        "ApiEnvironment", back_populates="variables"
    )


class ApiRequestHistory(Base):
    """Redacted execution log for HTTP requests run in API Workbench."""

    __tablename__ = "api_request_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    saved_request_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("api_saved_requests.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    collection_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("api_collections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    request_name: Mapped[str] = mapped_column(String(200), nullable=False, default="Ad-hoc Request")
    method: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    redacted_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    status_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    duration_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    response_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    response_content_type: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    execution_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    redacted_request_snapshot: Mapped[Dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    assertions_summary: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    executed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
