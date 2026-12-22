"""Pydantic schemas for AI Assistant providers, conversations, context, tools, approvals & usage."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


ProviderType = Literal["ollama", "openai", "anthropic", "gemini", "openai_compatible"]
AssistantMode = Literal[
    "general",
    "code",
    "debug",
    "review",
    "docs",
    "testing",
    "architecture",
    "learning",
]
ContextScope = Literal["message", "conversation", "project", "workspace"]


class AIProviderCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    provider_type: ProviderType
    base_url: Optional[str] = Field(default=None, max_length=512)
    api_key: Optional[str] = Field(default=None, max_length=1024)
    default_model: Optional[str] = Field(default=None, max_length=160)
    is_default: bool = False
    is_enabled: bool = True


class AIProviderUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    base_url: Optional[str] = Field(default=None, max_length=512)
    api_key: Optional[str] = Field(default=None, max_length=1024)
    default_model: Optional[str] = Field(default=None, max_length=160)
    is_default: Optional[bool] = None
    is_enabled: Optional[bool] = None


class AIProviderSchema(BaseModel):
    id: int
    name: str
    provider_type: str
    base_url: str
    api_key_configured: bool
    default_model: Optional[str] = None
    available_models: List[str] = Field(default_factory=list)
    is_default: bool
    is_enabled: bool
    is_local: bool
    status: str
    last_tested_at: Optional[datetime] = None
    last_error: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class AIProviderTestResult(BaseModel):
    provider_id: int
    name: str
    provider_type: str
    connected: bool
    status: str
    models_discovered: List[str] = Field(default_factory=list)
    latency_ms: Optional[float] = None
    message: str


class AIModelEntry(BaseModel):
    provider_id: int
    provider_name: str
    provider_type: str
    model_id: str
    is_local: bool
    is_default: bool = False


class AISettingsSchema(BaseModel):
    enabled: bool
    default_provider_id: Optional[int] = None
    default_model: Optional[str] = None
    temperature: float
    max_tokens: int
    timeout_seconds: float
    stream_enabled: bool
    allow_external_providers: bool
    allow_project_context: bool
    redact_secrets: bool
    max_context_chars: int
    retention_days: int
    monthly_token_limit: Optional[int] = None
    updated_at: datetime


class AISettingsUpdate(BaseModel):
    enabled: Optional[bool] = None
    default_provider_id: Optional[int] = None
    default_model: Optional[str] = Field(default=None, max_length=160)
    temperature: Optional[float] = Field(default=None, ge=0.0, le=2.0)
    max_tokens: Optional[int] = Field(default=None, ge=64, le=32768)
    timeout_seconds: Optional[float] = Field(default=None, ge=5.0, le=180.0)
    stream_enabled: Optional[bool] = None
    allow_external_providers: Optional[bool] = None
    allow_project_context: Optional[bool] = None
    redact_secrets: Optional[bool] = None
    max_context_chars: Optional[int] = Field(default=None, ge=1000, le=200000)
    retention_days: Optional[int] = Field(default=None, ge=1, le=3650)
    monthly_token_limit: Optional[int] = Field(default=None, ge=0)


class ContextSelectionConfig(BaseModel):
    project_ids: List[int] = Field(default_factory=list)
    workspace_id: Optional[int] = None
    file_paths: List[str] = Field(default_factory=list)
    selected_code: Optional[str] = Field(default=None, max_length=32000)
    error_text: Optional[str] = Field(default=None, max_length=16000)
    include_git_diff: bool = False
    include_terminal_output: bool = False
    include_server_logs: bool = False
    include_test_results: bool = False
    include_docs: bool = False
    server_id: Optional[int] = None
    terminal_session_uid: Optional[str] = None


class ContextPreviewRequest(BaseModel):
    project_id: Optional[int] = None
    workspace_id: Optional[int] = None
    context_scope: ContextScope = "project"
    config: ContextSelectionConfig = Field(default_factory=ContextSelectionConfig)


class ContextItemPreview(BaseModel):
    source_type: str
    label: str
    path: Optional[str] = None
    char_count: int
    redacted_count: int = 0
    truncated: bool = False
    preview_excerpt: str


class ContextPreviewResponse(BaseModel):
    allowed: bool
    external_data_warning: Optional[str] = None
    total_chars: int
    total_redactions: int
    excluded_files: List[str] = Field(default_factory=list)
    items: List[ContextItemPreview] = Field(default_factory=list)
    rendered_context: str = ""


class AIConversationCreate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    mode: AssistantMode = "general"
    provider_id: Optional[int] = None
    model_name: Optional[str] = Field(default=None, max_length=160)
    project_id: Optional[int] = None
    workspace_id: Optional[int] = None
    context_scope: ContextScope = "project"
    context_config: ContextSelectionConfig = Field(default_factory=ContextSelectionConfig)


class AIConversationUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    mode: Optional[AssistantMode] = None
    provider_id: Optional[int] = None
    model_name: Optional[str] = Field(default=None, max_length=160)
    project_id: Optional[int] = None
    workspace_id: Optional[int] = None
    context_scope: Optional[ContextScope] = None
    context_config: Optional[ContextSelectionConfig] = None


class AIMessageSchema(BaseModel):
    id: int
    conversation_id: int
    role: str
    content: str
    mode: Optional[str] = None
    provider_name: Optional[str] = None
    model_name: Optional[str] = None
    status: str
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    tokens_estimated: bool = False
    estimated_cost_usd: Optional[float] = None
    latency_ms: Optional[float] = None
    context_summary: List[Dict[str, Any]] = Field(default_factory=list)
    tool_calls: List[Dict[str, Any]] = Field(default_factory=list)
    proposed_edits: List[Dict[str, Any]] = Field(default_factory=list)
    error_message: Optional[str] = None
    created_at: datetime


class AIConversationSchema(BaseModel):
    id: int
    title: str
    mode: str
    provider_id: Optional[int] = None
    model_name: Optional[str] = None
    project_id: Optional[int] = None
    workspace_id: Optional[int] = None
    context_scope: str
    context_config: Dict[str, Any] = Field(default_factory=dict)
    last_message_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    message_count: int = 0


class AIConversationDetailSchema(AIConversationSchema):
    messages: List[AIMessageSchema] = Field(default_factory=list)


class AISendMessageRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=32000)
    mode: Optional[AssistantMode] = None
    provider_id: Optional[int] = None
    model_name: Optional[str] = Field(default=None, max_length=160)
    context_config: Optional[ContextSelectionConfig] = None
    regenerate_from_message_id: Optional[int] = None


class AIToolDefinitionSchema(BaseModel):
    tool_id: str
    category: str
    description: str
    requires_approval: bool
    read_only: bool
    parameters_schema: Dict[str, Any] = Field(default_factory=dict)


class AIToolExecuteRequest(BaseModel):
    arguments: Dict[str, Any] = Field(default_factory=dict)
    conversation_id: Optional[int] = None


class AIProposedFileEditRequest(BaseModel):
    project_id: int
    relative_path: str = Field(..., min_length=1, max_length=512)
    new_content: str = Field(..., max_length=524288)
    summary: str = Field(default="Apply AI-proposed code change", max_length=400)
    conversation_id: Optional[int] = None


class AIApprovalSchema(BaseModel):
    id: int
    conversation_id: Optional[int] = None
    action_type: str
    tool_id: Optional[str] = None
    title: str
    summary: str
    arguments_json: Dict[str, Any] = Field(default_factory=dict)
    diff_preview: Optional[str] = None
    target_path: Optional[str] = None
    status: str
    result_json: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None


class AIUsageRecordSchema(BaseModel):
    id: int
    provider_id: Optional[int] = None
    provider_name: str
    provider_type: str
    model_name: Optional[str] = None
    conversation_id: Optional[int] = None
    input_tokens: int
    output_tokens: int
    tokens_estimated: bool
    estimated_cost_usd: Optional[float] = None
    latency_ms: Optional[float] = None
    success: bool
    error_summary: Optional[str] = None
    recorded_at: datetime


class AIUsageSummarySchema(BaseModel):
    total_requests: int
    successful_requests: int
    failed_requests: int
    total_input_tokens: int
    total_output_tokens: int
    total_tokens: int
    estimated_cost_usd: Optional[float] = None
    monthly_token_limit: Optional[int] = None
    limit_warning: Optional[str] = None
    by_provider: List[Dict[str, Any]] = Field(default_factory=list)
