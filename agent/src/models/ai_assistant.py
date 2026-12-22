"""Phase 21 SQLAlchemy models for Optional AI Assistant providers, conversations, usage & approvals."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base, TimestampMixin


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AIProviderConfig(Base, TimestampMixin):
    """Registered local or external AI provider configuration using DPAPI secret_ref."""

    __tablename__ = "ai_provider_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    provider_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    base_url: Mapped[str] = mapped_column(String(512), nullable=False)
    secret_ref: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    default_model: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    available_models: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_local: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="configured", nullable=False)
    last_tested_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class AISettings(Base):
    """Singleton global AI preferences and privacy boundary controls."""

    __tablename__ = "ai_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    default_provider_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("ai_provider_configs.id", ondelete="SET NULL"), nullable=True
    )
    default_model: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    temperature: Mapped[float] = mapped_column(Float, default=0.3, nullable=False)
    max_tokens: Mapped[int] = mapped_column(Integer, default=2048, nullable=False)
    timeout_seconds: Mapped[float] = mapped_column(Float, default=45.0, nullable=False)
    stream_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allow_external_providers: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allow_project_context: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    redact_secrets: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    max_context_chars: Mapped[int] = mapped_column(Integer, default=32000, nullable=False)
    retention_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    monthly_token_limit: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class AIConversation(Base, TimestampMixin):
    """Persisted AI assistant conversation scoped to mode, provider, and explicit context."""

    __tablename__ = "ai_conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False, default="New Conversation")
    mode: Mapped[str] = mapped_column(String(32), nullable=False, default="general")
    provider_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("ai_provider_configs.id", ondelete="SET NULL"), nullable=True
    )
    model_name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    project_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    workspace_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("workspaces.id", ondelete="SET NULL"), nullable=True, index=True
    )
    context_scope: Mapped[str] = mapped_column(String(32), default="project", nullable=False)
    context_config: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    last_message_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    messages: Mapped[List["AIMessage"]] = relationship(
        "AIMessage",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="AIMessage.id",
        passive_deletes=True,
    )


class AIMessage(Base):
    """Single conversation message with transparent sent-context metadata and proposed diffs."""

    __tablename__ = "ai_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("ai_conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    mode: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    provider_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    model_name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="completed", nullable=False)
    input_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    tokens_estimated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    estimated_cost_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    context_summary: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    tool_calls: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    proposed_edits: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    conversation: Mapped["AIConversation"] = relationship("AIConversation", back_populates="messages")


class AIUsageRecord(Base):
    """Per-request AI usage, token accounting, latency, and outcome record."""

    __tablename__ = "ai_usage_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("ai_provider_configs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    provider_name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider_type: Mapped[str] = mapped_column(String(48), nullable=False)
    model_name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    conversation_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("ai_conversations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_estimated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    estimated_cost_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    success: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    error_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)


class AIApprovalRequest(Base):
    """Approval gate for AI-proposed DevStation actions and assisted file edits."""

    __tablename__ = "ai_approval_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("ai_conversations.id", ondelete="CASCADE"), nullable=True, index=True
    )
    action_type: Mapped[str] = mapped_column(String(48), nullable=False)
    tool_id: Mapped[Optional[str]] = mapped_column(String(96), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    arguments_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    diff_preview: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    target_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False, index=True)
    result_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
