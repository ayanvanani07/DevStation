"""Pydantic schemas for agent health, version, and runtime diagnostics."""

from typing import Optional

from pydantic import BaseModel


class DatabaseHealthSchema(BaseModel):
    """Database connectivity status returned by health probes."""

    connected: bool
    dialect: str
    path: str
    error: Optional[str] = None


class SystemSummarySchema(BaseModel):
    """Basic real-time host resource metrics for the Overview Dashboard."""

    platform: str
    python_version: str
    cpu_percent: float
    memory_percent: float
    memory_used_mb: float
    memory_total_mb: float
    disk_percent: float


class HealthResponse(BaseModel):
    """Response model for /api/v1/health."""

    status: str
    service: str
    version: str
    environment: str
    pid: int
    uptime_seconds: float
    timestamp: str
    data_dir: str
    database: DatabaseHealthSchema
    system: SystemSummarySchema


class VersionResponse(BaseModel):
    """Response model for /api/v1/version."""

    name: str
    version: str
    api_version: str = "1.0.0"
    schema_version: str = "0016"
    api_prefix: str
    ws_prefix: str
    python_version: str
    platform: str
    platform_family: str = "windows"
    architecture: str = "x64"
