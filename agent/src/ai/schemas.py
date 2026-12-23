"""Pydantic schemas for AI Assistant providers, conversations, context, tools, approvals & usage."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


ProviderType = Literal[
    "ollama",
    "lmstudio",
    "llamacpp",
    "openai_compatible",
    "groq",
    "openrouter",
    "openai",
    "anthropic",
    "gemini",
]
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
ExecutionMode = Literal["ask", "assist", "agent", "observe"]
ExplanationLevel = Literal["beginner", "intermediate", "advanced"]


class AIProviderCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    provider_type: ProviderType
    base_url: Optional[str] = Field(default=None, max_length=512)
    api_key: Optional[str] = Field(default=None, max_length=1024)
    default_model: Optional[str] = Field(default=None, max_length=160)
    is_default: bool = False
    is_enabled: bool = True
    is_free_tier: bool = False
    priority_order: int = Field(default=100, ge=1, le=1000)
    rate_limit_rpm: Optional[int] = Field(default=None, ge=1, le=100000)
    pricing_json: Dict[str, Any] = Field(default_factory=dict)
    role_tags: List[str] = Field(default_factory=list)


class AIProviderUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    base_url: Optional[str] = Field(default=None, max_length=512)
    api_key: Optional[str] = Field(default=None, max_length=1024)
    default_model: Optional[str] = Field(default=None, max_length=160)
    is_default: Optional[bool] = None
    is_enabled: Optional[bool] = None
    is_free_tier: Optional[bool] = None
    priority_order: Optional[int] = Field(default=None, ge=1, le=1000)
    rate_limit_rpm: Optional[int] = Field(default=None, ge=1, le=100000)
    pricing_json: Optional[Dict[str, Any]] = None
    role_tags: Optional[List[str]] = None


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
    is_free_tier: bool = False
    priority_order: int = 100
    rate_limit_rpm: Optional[int] = None
    capabilities_json: Dict[str, Any] = Field(default_factory=dict)
    pricing_json: Dict[str, Any] = Field(default_factory=dict)
    role_tags: List[str] = Field(default_factory=list)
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
    default_execution_mode: str = "assist"
    explanation_level: str = "intermediate"
    offline_mode: bool = False
    fallback_enabled: bool = True
    role_routes_json: Dict[str, Any] = Field(default_factory=dict)
    fallback_order: List[int] = Field(default_factory=list)
    system_prompt_prefix: Optional[str] = None
    redaction_patterns_json: List[Dict[str, str]] = Field(default_factory=list)
    aiignore_enabled: bool = True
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
    default_execution_mode: Optional[ExecutionMode] = None
    explanation_level: Optional[ExplanationLevel] = None
    offline_mode: Optional[bool] = None
    fallback_enabled: Optional[bool] = None
    role_routes_json: Optional[Dict[str, Any]] = None
    fallback_order: Optional[List[int]] = None
    system_prompt_prefix: Optional[str] = Field(default=None, max_length=8000)
    redaction_patterns_json: Optional[List[Dict[str, str]]] = None
    aiignore_enabled: Optional[bool] = None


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
    pinned: Optional[bool] = None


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
    reasoning_content: Optional[str] = None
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
    pinned: bool = False
    branch_from_message_id: Optional[int] = None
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
    risk_level: int = 0
    requires_approval: bool
    read_only: bool
    timeout_seconds: float = 30.0
    parameters_schema: Dict[str, Any] = Field(default_factory=dict)
    output_schema: Dict[str, Any] = Field(default_factory=dict)
    enabled: bool = True
    trusted_auto_approve: bool = False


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
    by_model: List[Dict[str, Any]] = Field(default_factory=list)
    by_day: List[Dict[str, Any]] = Field(default_factory=list)
    local_requests: int = 0
    hosted_requests: int = 0


# --- Universal AI: Local Engines, Hardware & Models ---

class AIModelRecordSchema(BaseModel):
    id: int
    provider_id: int
    provider_type: Optional[str] = None
    model_id: str
    display_name: str
    is_local: bool
    is_free: bool
    size_bytes: Optional[int] = None
    quantization: Optional[str] = None
    context_length: Optional[int] = None
    supports_vision: bool
    supports_tools: bool
    supports_streaming: bool
    estimated_ram_mb: Optional[int] = None
    estimated_vram_mb: Optional[int] = None
    is_loaded: bool
    metadata_json: Dict[str, Any] = Field(default_factory=dict)
    tuning_json: Dict[str, Any] = Field(default_factory=dict)
    last_benchmark_json: Optional[Dict[str, Any]] = None


class LocalEngineStatusSchema(BaseModel):
    engine: str
    label: str
    default_url: str
    cli_path: Optional[str] = None
    running: bool
    reachable: bool
    models: List[str] = Field(default_factory=list)
    memory_mb: Optional[float] = None
    notes: str = ""


class HardwareProfileSchema(BaseModel):
    os_name: str
    cpu_cores_logical: int
    cpu_cores_physical: Optional[int] = None
    ram_total_mb: int
    ram_available_mb: int
    disk_free_gb: float
    gpu_detected: bool
    gpu_name: Optional[str] = None
    gpu_vram_total_mb: Optional[int] = None
    gpu_vram_free_mb: Optional[int] = None
    gpu_driver: Optional[str] = None
    gpu_utilization_percent: Optional[float] = None
    warnings: List[str] = Field(default_factory=list)


class ModelRecommendationSchema(BaseModel):
    model_id: str
    tier: str
    fit_mode: str  # gpu_fit | partial_gpu_hybrid | cpu_fallback
    estimated_download_gb: float
    recommended_ram_gb: int
    recommended_vram_gb: Optional[int] = None
    notes: str
    warning: Optional[str] = None


# --- Universal AI: Tasks, Tools Permissions & Audit ---

class AITaskCreate(BaseModel):
    user_request: str = Field(..., min_length=2, max_length=16000)
    title: Optional[str] = Field(default=None, max_length=200)
    execution_mode: ExecutionMode = "assist"
    explanation_level: ExplanationLevel = "intermediate"
    provider_id: Optional[int] = None
    model_name: Optional[str] = Field(default=None, max_length=160)
    project_id: Optional[int] = None
    conversation_id: Optional[int] = None
    max_steps: int = Field(default=6, ge=1, le=12)
    auto_plan: bool = True


class AITaskStepSchema(BaseModel):
    id: int
    task_id: int
    step_index: int
    stage: str
    title: str
    tool_id: Optional[str] = None
    risk_level: int
    arguments_json: Dict[str, Any] = Field(default_factory=dict)
    status: str
    approval_id: Optional[int] = None
    result_json: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    user_edited: bool = False
    skipped_by_user: bool = False
    executed_at: Optional[datetime] = None


class AITaskStepUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    arguments_json: Optional[Dict[str, Any]] = None
    skipped_by_user: Optional[bool] = None


class AITaskSchema(BaseModel):
    id: int
    title: str
    user_request: str
    task_category: str
    execution_mode: str
    explanation_level: str
    lifecycle_stage: str
    status: str
    provider_id: Optional[int] = None
    model_name: Optional[str] = None
    project_id: Optional[int] = None
    conversation_id: Optional[int] = None
    max_steps: int
    current_step: int
    plan_json: List[Dict[str, Any]] = Field(default_factory=list)
    verification_json: Optional[Dict[str, Any]] = None
    final_report: Optional[str] = None
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    steps: List[AITaskStepSchema] = Field(default_factory=list)


class AIToolPermissionUpdate(BaseModel):
    enabled: Optional[bool] = None
    trusted_auto_approve: Optional[bool] = None
    notes: Optional[str] = Field(default=None, max_length=300)
    project_id: Optional[int] = None


class AIToolPermissionSchema(BaseModel):
    tool_id: str
    project_id: Optional[int] = None
    category: str
    description: str
    risk_level: int
    requires_approval: bool
    enabled: bool
    trusted_auto_approve: bool
    notes: Optional[str] = None


class AIToolExecutionSchema(BaseModel):
    id: int
    tool_id: str
    category: str
    risk_level: int
    task_id: Optional[int] = None
    conversation_id: Optional[int] = None
    approval_id: Optional[int] = None
    status: str
    arguments_json: Dict[str, Any] = Field(default_factory=dict)
    result_summary_json: Optional[Dict[str, Any]] = None
    duration_ms: Optional[float] = None
    error_message: Optional[str] = None
    executed_at: datetime


# --- Universal AI: Memory, Browser Control & Software/MCP Integrations ---

class AIMemoryCreate(BaseModel):
    memory_type: Literal["preference", "project", "long_term", "task"] = "preference"
    project_id: Optional[int] = None
    title: str = Field(..., min_length=1, max_length=160)
    content: str = Field(..., min_length=1, max_length=8000)
    enabled: bool = True
    user_approved: bool = True
    status: Literal["approved", "proposed"] = "approved"


class AIMemoryUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=160)
    content: Optional[str] = Field(default=None, min_length=1, max_length=8000)
    enabled: Optional[bool] = None
    user_approved: Optional[bool] = None


class AIMemorySchema(BaseModel):
    id: int
    memory_type: str
    project_id: Optional[int] = None
    title: str
    content: str
    enabled: bool
    user_approved: bool
    status: str = "approved"
    created_at: datetime
    updated_at: datetime


class AIBrowserPermissionCreate(BaseModel):
    domain_pattern: str = Field(..., min_length=1, max_length=255)
    allow_read: bool = True
    allow_interact: bool = False
    allow_screenshots: bool = True
    enabled: bool = True
    notes: Optional[str] = Field(default=None, max_length=300)


class AIBrowserPermissionSchema(BaseModel):
    id: int
    domain_pattern: str
    allow_read: bool
    allow_interact: bool
    allow_screenshots: bool
    enabled: bool
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class BrowserActionRequest(BaseModel):
    action: Literal["open", "inspect", "click", "fill", "screenshot", "console_errors"]
    url: str = Field(..., min_length=4, max_length=1024)
    selector: Optional[str] = Field(default=None, max_length=300)
    value: Optional[str] = Field(default=None, max_length=4000)
    confirmed: bool = False


class AIIntegrationCreate(BaseModel):
    integration_type: Literal["software", "mcp"]
    connector_kind: str = Field(..., min_length=1, max_length=48)
    name: str = Field(..., min_length=1, max_length=120)
    endpoint_or_command: Optional[str] = Field(default=None, max_length=512)
    enabled: bool = True
    permissions_json: Dict[str, Any] = Field(default_factory=dict)


class AIIntegrationSchema(BaseModel):
    id: int
    integration_type: str
    connector_kind: str
    name: str
    endpoint_or_command: Optional[str] = None
    enabled: bool
    health_status: str
    permissions_json: Dict[str, Any] = Field(default_factory=dict)
    tools_json: List[Dict[str, Any]] = Field(default_factory=list)
    last_checked_at: Optional[datetime] = None
    last_error: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# --- AI Assistant v1.1 Extensions ---

class AIFileSnapshotSchema(BaseModel):
    id: int
    project_id: int
    approval_id: Optional[int] = None
    relative_path: str
    file_existed: bool
    before_content: Optional[str] = None
    after_content: str
    backup_path: Optional[str] = None
    reverted: bool
    reverted_at: Optional[datetime] = None
    created_at: datetime


class ApprovalApproveRequest(BaseModel):
    approved_hunks: Optional[List[int]] = None


class RedactionTestRequest(BaseModel):
    sample_text: str = Field(..., min_length=1, max_length=32000)
    custom_patterns: Optional[List[Dict[str, str]]] = None


class MemorySyncRulesRequest(BaseModel):
    project_id: int
    target_file: Literal[".devstation-rules", "AGENTS.md"] = ".devstation-rules"


class OllamaPullRequest(BaseModel):
    provider_id: int
    model_id: str = Field(..., min_length=1, max_length=200)


class ModelBenchmarkRequest(BaseModel):
    provider_id: int
    model_id: str = Field(..., min_length=1, max_length=200)


class ModelTuneRequest(BaseModel):
    provider_id: int
    model_id: str = Field(..., min_length=1, max_length=200)
    num_ctx: Optional[int] = Field(default=None, ge=512, le=131072)
    num_gpu: Optional[int] = Field(default=None, ge=-1, le=256)
    keep_alive: Optional[str] = Field(default=None, max_length=32)


class UsagePruneRequest(BaseModel):
    wipe_all: bool = False


class RegenerateRequest(BaseModel):
    provider_id: Optional[int] = None
    model_name: Optional[str] = Field(default=None, max_length=160)
    mode: Optional[AssistantMode] = None
