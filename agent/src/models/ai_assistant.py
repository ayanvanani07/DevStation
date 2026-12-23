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
    is_free_tier: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    priority_order: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    rate_limit_rpm: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    capabilities_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    pricing_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    role_tags: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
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
    default_execution_mode: Mapped[str] = mapped_column(String(24), default="assist", nullable=False)
    explanation_level: Mapped[str] = mapped_column(String(24), default="intermediate", nullable=False)
    offline_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    fallback_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    role_routes_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    fallback_order: Mapped[List[int]] = mapped_column(JSON, default=list, nullable=False)
    system_prompt_prefix: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    redaction_patterns_json: Mapped[List[Dict[str, str]]] = mapped_column(JSON, default=list, nullable=False)
    aiignore_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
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
    pinned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    branch_from_message_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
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
    reasoning_content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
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


class AIModelRecord(Base, TimestampMixin):
    """Discovered local/hosted AI model metadata (never fabricated)."""

    __tablename__ = "ai_models"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("ai_provider_configs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    model_id: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    is_local: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_free: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    quantization: Mapped[Optional[str]] = mapped_column(String(48), nullable=True)
    context_length: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    supports_vision: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    supports_tools: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    supports_streaming: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    estimated_ram_mb: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    estimated_vram_mb: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_loaded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    tuning_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    last_benchmark_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)


class AITask(Base, TimestampMixin):
    """Structured Universal AI autonomous task lifecycle record."""

    __tablename__ = "ai_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    user_request: Mapped[str] = mapped_column(Text, nullable=False)
    task_category: Mapped[str] = mapped_column(String(48), default="general", nullable=False)
    execution_mode: Mapped[str] = mapped_column(String(24), default="assist", nullable=False)
    explanation_level: Mapped[str] = mapped_column(String(24), default="intermediate", nullable=False)
    lifecycle_stage: Mapped[str] = mapped_column(String(48), default="understand", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="planned", nullable=False, index=True)
    provider_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("ai_provider_configs.id", ondelete="SET NULL"), nullable=True
    )
    model_name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    project_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    conversation_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("ai_conversations.id", ondelete="SET NULL"), nullable=True
    )
    max_steps: Mapped[int] = mapped_column(Integer, default=6, nullable=False)
    current_step: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    plan_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    verification_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    final_report: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    steps: Mapped[List["AITaskStep"]] = relationship(
        "AITaskStep",
        back_populates="task",
        cascade="all, delete-orphan",
        order_by="AITaskStep.step_index",
        passive_deletes=True,
    )


class AITaskStep(Base):
    """Individual planned/executed step inside an AITask with verification status."""

    __tablename__ = "ai_task_steps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("ai_tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_index: Mapped[int] = mapped_column(Integer, nullable=False)
    stage: Mapped[str] = mapped_column(String(48), default="execute", nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    tool_id: Mapped[Optional[str]] = mapped_column(String(96), nullable=True)
    risk_level: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    arguments_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    approval_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("ai_approval_requests.id", ondelete="SET NULL"), nullable=True
    )
    result_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    user_edited: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    skipped_by_user: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    executed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    task: Mapped["AITask"] = relationship("AITask", back_populates="steps")


class AIToolPermission(Base, TimestampMixin):
    """Per-tool permission configuration (Level 3 NEVER skips confirmation)."""

    __tablename__ = "ai_tool_permissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tool_id: Mapped[str] = mapped_column(String(96), nullable=False, index=True)
    project_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True
    )
    risk_level: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    trusted_auto_approve: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)


class AIToolExecution(Base):
    """Immutable audit trail of every AI tool invocation and outcome."""

    __tablename__ = "ai_tool_executions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tool_id: Mapped[str] = mapped_column(String(96), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    risk_level: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    task_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("ai_tasks.id", ondelete="SET NULL"), nullable=True, index=True
    )
    conversation_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("ai_conversations.id", ondelete="SET NULL"), nullable=True
    )
    approval_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("ai_approval_requests.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    arguments_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    result_summary_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    duration_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)


class AIMemory(Base, TimestampMixin):
    """User-controlled, scoped AI memory rejecting embedded credentials."""

    __tablename__ = "ai_memories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    memory_type: Mapped[str] = mapped_column(String(32), default="preference", nullable=False, index=True)
    project_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    user_approved: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="approved", nullable=False, index=True)


class AIBrowserPermission(Base, TimestampMixin):
    """Explicit authorized website domain/host allowlist for browser control."""

    __tablename__ = "ai_browser_permissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    domain_pattern: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    allow_read: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allow_interact: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    allow_screenshots: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)


class AIIntegration(Base, TimestampMixin):
    """Software application connectors and MCP servers registered under Universal AI."""

    __tablename__ = "ai_integrations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    integration_type: Mapped[str] = mapped_column(String(24), nullable=False, index=True)  # software | mcp
    connector_kind: Mapped[str] = mapped_column(String(48), nullable=False)  # vscode|git|docker|terminal|browser|database|mcp_stdio|mcp_http
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    endpoint_or_command: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    health_status: Mapped[str] = mapped_column(String(32), default="untested", nullable=False)
    permissions_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    tools_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    last_checked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class AIProjectChunk(Base):
    """Local project code/doc index chunk for lightweight local retrieval (no paid embeddings)."""

    __tablename__ = "ai_project_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relative_path: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    chunk_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    symbols: Mapped[str] = mapped_column(Text, default="", nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    line_start: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    line_end: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class AIFileSnapshot(Base):
    """Pre/post snapshot for AI-applied file edits supporting diff audit & one-click undo."""

    __tablename__ = "ai_file_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    approval_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("ai_approval_requests.id", ondelete="SET NULL"), nullable=True, index=True
    )
    relative_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_existed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    before_content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    after_content: Mapped[str] = mapped_column(Text, nullable=False)
    backup_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    reverted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reverted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
