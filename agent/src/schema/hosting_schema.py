"""Pydantic schemas for Phase 8 Hosting & Deployment Management."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ProviderCapabilitiesSchema(BaseModel):
    provider: str
    display_name: str
    token_help: str
    required_scopes: str
    can_trigger_deployment: bool
    can_deploy_branch: bool
    can_cancel_deployment: bool
    can_view_logs: bool
    can_edit_config: bool
    can_manage_env_vars: bool
    editable_config_fields: List[str] = Field(default_factory=list)
    supported_environments: List[str] = Field(default_factory=list)


class HostingConnectionCreateRequest(BaseModel):
    provider: str = Field(..., min_length=1, max_length=48)  # vercel | netlify | github_pages
    name: str = Field(..., min_length=1, max_length=160)
    api_token: str = Field(..., min_length=4, max_length=2048)
    team_id: Optional[str] = Field(default=None, max_length=160)
    verify_on_create: bool = True


class HostingConnectionUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    api_token: Optional[str] = Field(default=None, min_length=4, max_length=2048)
    team_id: Optional[str] = Field(default=None, max_length=160)
    action: Optional[str] = None  # disconnect | reconnect


class HostingConnectionSchema(BaseModel):
    id: int
    provider: str
    name: str
    account_id: Optional[str] = None
    account_name: Optional[str] = None
    account_metadata: Dict[str, Any] = Field(default_factory=dict)
    has_token: bool = False
    connection_status: str
    last_error: Optional[str] = None
    connected_at: Optional[datetime] = None
    last_synced_at: Optional[datetime] = None
    project_count: int = 0
    capabilities: Optional[ProviderCapabilitiesSchema] = None
    created_at: datetime
    updated_at: datetime


class RemoteProjectCandidateSchema(BaseModel):
    provider_project_id: str
    name: str
    repository_url: Optional[str] = None
    production_url: Optional[str] = None
    framework: Optional[str] = None
    production_branch: Optional[str] = None
    configuration_metadata: Dict[str, Any] = Field(default_factory=dict)
    already_imported: bool = False


class HostingSyncResponse(BaseModel):
    connection: HostingConnectionSchema
    remote_projects_found: int
    updated_local_projects: int
    remote_projects: List[RemoteProjectCandidateSchema] = Field(default_factory=list)


class HostedProjectImportRequest(BaseModel):
    hosting_connection_id: int
    provider_project_ids: List[str] = Field(..., min_length=1)
    local_project_id: Optional[int] = None


class HostedProjectUpdateRequest(BaseModel):
    local_project_id: Optional[int] = None
    clear_local_project: bool = False
    repository_url: Optional[str] = Field(default=None, max_length=512)
    config_patch: Optional[Dict[str, Any]] = None
    confirm_provider_update: bool = False


class DeploymentSummarySchema(BaseModel):
    id: int
    hosted_project_id: int
    hosted_project_name: Optional[str] = None
    provider: Optional[str] = None
    provider_deployment_id: str
    branch: Optional[str] = None
    commit_reference: Optional[str] = None
    environment: str
    deployment_status: str
    provider_status: Optional[str] = None
    deployment_url: Optional[str] = None
    trigger_type: str
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    last_synced_at: Optional[datetime] = None
    created_at: datetime


class DeploymentDetailSchema(DeploymentSummarySchema):
    capabilities: Optional[ProviderCapabilitiesSchema] = None
    log_summary: Optional[str] = None
    last_logs_fetched_at: Optional[datetime] = None


class DeploymentLogsResponse(BaseModel):
    deployment_id: int
    provider: str
    lines: List[str] = Field(default_factory=list)
    fetched_at: datetime


class TriggerDeploymentRequest(BaseModel):
    branch: Optional[str] = Field(default=None, max_length=160)
    environment: str = Field(default="production", max_length=48)
    confirm_deploy: bool = False


class CancelDeploymentRequest(BaseModel):
    confirm_cancel: bool = False


class HostedProjectSchema(BaseModel):
    id: int
    hosting_connection_id: int
    connection_name: Optional[str] = None
    provider: Optional[str] = None
    local_project_id: Optional[int] = None
    local_project_name: Optional[str] = None
    provider_project_id: str
    name: str
    repository_url: Optional[str] = None
    production_url: Optional[str] = None
    framework: Optional[str] = None
    production_branch: Optional[str] = None
    configuration_metadata: Dict[str, Any] = Field(default_factory=dict)
    last_synced_at: Optional[datetime] = None
    latest_deployment: Optional[DeploymentSummarySchema] = None
    capabilities: Optional[ProviderCapabilitiesSchema] = None
    created_at: datetime
    updated_at: datetime


class HostedEnvVarSchema(BaseModel):
    id: Optional[int] = None
    hosted_project_id: int
    provider_variable_id: Optional[str] = None
    variable_name: str
    environment: str
    is_secret: bool = True
    masked_value: Optional[str] = None


class HostedEnvVarCreateRequest(BaseModel):
    variable_name: str = Field(..., min_length=1, max_length=160)
    value: str = Field(..., max_length=10000)
    environment: str = Field(default="production", max_length=48)
    is_secret: bool = True


class HostedEnvVarUpdateRequest(BaseModel):
    variable_name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    value: Optional[str] = Field(default=None, max_length=10000)
    environment: Optional[str] = Field(default=None, max_length=48)
    is_secret: Optional[bool] = None
    confirm_replace: bool = False
