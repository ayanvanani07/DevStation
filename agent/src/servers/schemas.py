"""Pydantic schemas for Local Servers, Server Groups, Discovery, Logs, Health Checks & Ports."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


ServerStatus = Literal["stopped", "starting", "running", "stopping", "failed", "unknown"]
HealthStatus = Literal["healthy", "degraded", "unhealthy", "unknown"]
HealthCheckType = Literal["http", "https", "tcp", "none"]
StopSignalType = Literal["terminate", "interrupt", "kill"]


class LocalServerCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    project_id: Optional[int] = None
    workspace_id: Optional[int] = None
    server_type: str = Field(default="custom", min_length=1, max_length=64)
    working_directory: str = Field(..., min_length=1, max_length=1024)
    startup_command: str = Field(..., min_length=1, max_length=1000)
    stop_signal: StopSignalType = "terminate"
    env_vars: Dict[str, str] = Field(default_factory=dict)
    expected_port: Optional[int] = Field(default=None, ge=1, le=65535)
    host: str = Field(default="127.0.0.1", min_length=1, max_length=64)
    health_check_url: Optional[str] = Field(default=None, max_length=512)
    health_check_type: HealthCheckType = "http"
    expected_status_code: int = Field(default=200, ge=100, le=599)
    health_interval_seconds: int = Field(default=15, ge=5, le=300)
    health_timeout_seconds: float = Field(default=3.0, ge=0.5, le=30.0)
    failure_threshold: int = Field(default=3, ge=1, le=20)

    @field_validator("startup_command")
    @classmethod
    def _validate_cmd(cls, val: str) -> str:
        if not val.strip():
            raise ValueError("Startup command cannot be empty.")
        return val.strip()


class LocalServerUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    project_id: Optional[int] = None
    workspace_id: Optional[int] = None
    server_type: Optional[str] = Field(default=None, min_length=1, max_length=64)
    working_directory: Optional[str] = Field(default=None, min_length=1, max_length=1024)
    startup_command: Optional[str] = Field(default=None, min_length=1, max_length=1000)
    stop_signal: Optional[StopSignalType] = None
    env_vars: Optional[Dict[str, str]] = None
    expected_port: Optional[int] = Field(default=None, ge=1, le=65535)
    host: Optional[str] = Field(default=None, min_length=1, max_length=64)
    health_check_url: Optional[str] = Field(default=None, max_length=512)
    health_check_type: Optional[HealthCheckType] = None
    expected_status_code: Optional[int] = Field(default=None, ge=100, le=599)
    health_interval_seconds: Optional[int] = Field(default=None, ge=5, le=300)
    health_timeout_seconds: Optional[float] = Field(default=None, ge=0.5, le=30.0)
    failure_threshold: Optional[int] = Field(default=None, ge=1, le=20)


class LocalServerSchema(BaseModel):
    id: int
    name: str
    project_id: Optional[int] = None
    project_name: Optional[str] = None
    workspace_id: Optional[int] = None
    server_type: str
    working_directory: str
    startup_command: str
    stop_signal: str
    env_vars: Dict[str, str] = Field(default_factory=dict)
    expected_port: Optional[int] = None
    host: str
    health_check_url: Optional[str] = None
    health_check_type: str
    expected_status_code: int
    health_interval_seconds: int
    health_timeout_seconds: float
    failure_threshold: int
    status: str
    pid: Optional[int] = None
    exit_code: Optional[int] = None
    last_error: Optional[str] = None
    health_status: str
    consecutive_failures: int
    last_health_check_at: Optional[datetime] = None
    last_healthy_at: Optional[datetime] = None
    last_response_time_ms: Optional[float] = None
    started_at: Optional[datetime] = None
    stopped_at: Optional[datetime] = None
    uptime_seconds: Optional[float] = None
    port_in_use: bool = False
    port_conflict_pid: Optional[int] = None
    port_conflict_process: Optional[str] = None
    log_file_path: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class DiscoveredServerCandidate(BaseModel):
    suggested_name: str
    project_id: int
    project_name: str
    server_type: str
    framework: str
    working_directory: str
    startup_command: str
    expected_port: Optional[int] = None
    health_check_url: Optional[str] = None
    detection_source: str
    confidence: str
    already_registered: bool = False


class ServerStartRequest(BaseModel):
    override_port: Optional[int] = Field(default=None, ge=1, le=65535)


class ServerStopRequest(BaseModel):
    force: bool = False


class ServerLogResponse(BaseModel):
    server_id: int
    server_name: str
    log_file_path: Optional[str] = None
    total_lines: int
    returned_lines: int
    lines: List[str] = Field(default_factory=list)


class ServerHealthCheckResult(BaseModel):
    server_id: int
    server_name: str
    health_status: str
    checked_at: datetime
    response_time_ms: Optional[float] = None
    status_code: Optional[int] = None
    message: str


class ServerGroupMemberInput(BaseModel):
    server_id: int
    startup_order: int = Field(default=1, ge=1, le=100)
    depends_on_server_id: Optional[int] = None
    wait_for_ready: bool = True


class ServerGroupCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    description: Optional[str] = Field(default=None, max_length=500)
    project_id: Optional[int] = None
    workspace_id: Optional[int] = None
    members: List[ServerGroupMemberInput] = Field(default_factory=list)


class ServerGroupUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    description: Optional[str] = Field(default=None, max_length=500)
    project_id: Optional[int] = None
    workspace_id: Optional[int] = None
    members: Optional[List[ServerGroupMemberInput]] = None


class ServerGroupMemberSchema(BaseModel):
    id: int
    server_id: int
    server_name: str
    server_status: str
    expected_port: Optional[int] = None
    startup_order: int
    depends_on_server_id: Optional[int] = None
    depends_on_server_name: Optional[str] = None
    wait_for_ready: bool


class ServerGroupSchema(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    project_id: Optional[int] = None
    workspace_id: Optional[int] = None
    members: List[ServerGroupMemberSchema] = Field(default_factory=list)
    running_count: int = 0
    total_count: int = 0
    created_at: datetime
    updated_at: datetime


class ServerGroupExecutionResult(BaseModel):
    group_id: int
    group_name: str
    action: str
    started_servers: List[str] = Field(default_factory=list)
    stopped_servers: List[str] = Field(default_factory=list)
    skipped_servers: List[str] = Field(default_factory=list)
    failed_server: Optional[str] = None
    error: Optional[str] = None
    success: bool


class ListeningPortSchema(BaseModel):
    port: int
    protocol: str
    local_address: str
    pid: Optional[int] = None
    process_name: Optional[str] = None
    executable_path: Optional[str] = None
    owned_by_devstation: bool = False
    associated_server_id: Optional[int] = None
    associated_server_name: Optional[str] = None
    associated_project_id: Optional[int] = None
    associated_project_name: Optional[str] = None
    is_system_process: bool = False


class PortConflictDiagnostic(BaseModel):
    port: int
    in_use: bool
    available: bool
    occupying_pid: Optional[int] = None
    occupying_process: Optional[str] = None
    owned_by_devstation: bool = False
    associated_server_id: Optional[int] = None
    associated_server_name: Optional[str] = None
    alternative_port: int
    message: str
    meta: Dict[str, Any] = Field(default_factory=dict)
