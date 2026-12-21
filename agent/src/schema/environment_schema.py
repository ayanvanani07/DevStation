"""Pydantic schemas for Development Environment Manager endpoints."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ToolInstallationSchema(BaseModel):
    """Single detected executable installation for a tool."""

    executable_path: str
    version: Optional[str] = None
    source: str = "PATH"
    in_path: bool = True
    label: Optional[str] = None


class ToolStatusSchema(BaseModel):
    """Normalized status for a single development tool."""

    tool_id: str
    display_name: str
    category: str
    installed: bool
    version: Optional[str] = None
    executable_path: Optional[str] = None
    installation_source: str = "none"
    in_path: bool = False
    detected_at: str
    health: str  # available | warning | missing | error | unknown
    diagnostic_message: str
    installations: List[ToolInstallationSchema] = Field(default_factory=list)
    details: Dict[str, Any] = Field(default_factory=dict)
    docs_url: Optional[str] = None


class EnvironmentSummarySchema(BaseModel):
    """Aggregated counts and health metrics for an environment scan."""

    total_tools: int
    installed_count: int
    available_count: int
    warning_count: int
    missing_count: int
    error_count: int
    unknown_count: int
    overall_health: str
    last_scan_at: str
    cache_expires_at: Optional[str] = None
    cached: bool = False


class EnvironmentDiagnosticSchema(BaseModel):
    """Actionable diagnostic item for missing, warning, or errored tools."""

    tool_id: str
    display_name: str
    category: str
    health: str
    message: str
    guidance: Optional[str] = None


class EnvironmentSystemSchema(BaseModel):
    """Non-sensitive host runtime environment summary."""

    os: str
    os_release: str
    platform: str
    architecture: str
    hostname: str
    python_version: str
    path_entries_count: int
    cpu_count: int
    memory_total_mb: float
    memory_available_mb: float
    disk_free_gb: float


class PythonVirtualEnvSchema(BaseModel):
    """Detected project virtual environment metadata."""

    project_path: str
    venv_path: str
    executable_path: str
    version: Optional[str] = None


class PythonInterpretersResponse(BaseModel):
    """Response payload for /environment/python/interpreters."""

    current_agent_interpreter: str
    installations: List[ToolInstallationSchema]
    virtual_environments: List[PythonVirtualEnvSchema]


class NodeVersionManagerSchema(BaseModel):
    """Detected Node.js version manager metadata."""

    name: str
    executable: Optional[str] = None
    version: Optional[str] = None
    managed_versions: List[str] = Field(default_factory=list)


class NodeVersionsResponse(BaseModel):
    """Response payload for /environment/node/versions."""

    node_installed: bool
    active_version: Optional[str] = None
    executable_path: Optional[str] = None
    installations: List[ToolInstallationSchema] = Field(default_factory=list)
    version_managers: List[NodeVersionManagerSchema] = Field(default_factory=list)


class EnvironmentOverviewResponse(BaseModel):
    """Full environment overview returned by GET /environment and POST /environment/scan."""

    summary: EnvironmentSummarySchema
    tools: List[ToolStatusSchema]
    diagnostics: List[EnvironmentDiagnosticSchema]
    system: EnvironmentSystemSchema
