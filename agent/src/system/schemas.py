"""Pydantic schemas for Universal System Intelligence, Versioning & Compatibility endpoints."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class PlatformIntelligenceResponse(BaseModel):
    platform: Dict[str, Any]
    privileges: Dict[str, Any]
    active_adapter_id: str
    adapters: List[Dict[str, Any]]
    capabilities: List[Dict[str, Any]]
    summary: Dict[str, Any]
    inspected_at: str


class AdapterListResponse(BaseModel):
    active_adapter_id: str
    adapters: List[Dict[str, Any]]


class CapabilityMatrixResponse(BaseModel):
    active_adapter_id: str
    platform_family: str
    client_context: str
    total: int
    available: int
    degraded: int
    by_state: Dict[str, int]
    capabilities: List[Dict[str, Any]]
    inspected_at: str


class ReleaseChannelPreferenceSchema(BaseModel):
    channel: str
    auto_check_enabled: bool
    allow_prerelease: bool
    require_signature: bool
    last_checked_at: Optional[str] = None
    last_known_version: Optional[str] = None


class ReleaseChannelUpdateRequest(BaseModel):
    channel: Optional[str] = Field(default=None, max_length=32)
    auto_check_enabled: Optional[bool] = None
    allow_prerelease: Optional[bool] = None
    require_signature: Optional[bool] = None


class ReleaseNoteEntrySchema(BaseModel):
    version: str
    channel: str
    title: str
    summary: str
    highlights: List[str] = Field(default_factory=list)
    breaking_changes: List[str] = Field(default_factory=list)
    min_schema_version: str
    released_at: str
    is_current: bool


class SystemVersionOverviewResponse(BaseModel):
    manifest: Dict[str, Any]
    build: Dict[str, Any]
    migration_safety: Dict[str, Any]
    channel_preference: ReleaseChannelPreferenceSchema


class CompatibilityHandshakeResponse(BaseModel):
    compatible: bool
    severity: str
    agent_version: str
    api_version: str
    schema_version: str
    schema_head: str
    schema_in_sync: bool
    min_compatible_desktop_version: str
    min_compatible_agent_version: str
    client_type: str
    client_version: Optional[str] = None
    client_platform: str
    migration_safety: Dict[str, Any]
    build: Dict[str, Any]
    warnings: List[str] = Field(default_factory=list)
    blocking_reasons: List[str] = Field(default_factory=list)
    recommended_action: str
    checked_at: str
