"""Pydantic schemas for Phase 13 Monitoring & Activity."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class CpuMetricsSchema(BaseModel):
    utilization_percent: float = 0.0
    logical_cores: int = 0
    physical_cores: Optional[int] = None
    frequency_mhz: Optional[float] = None
    frequency_max_mhz: Optional[float] = None
    per_core_percent: List[float] = Field(default_factory=list)


class MemoryMetricsSchema(BaseModel):
    total_mb: float = 0.0
    used_mb: float = 0.0
    available_mb: float = 0.0
    utilization_percent: float = 0.0
    swap_total_mb: float = 0.0
    swap_used_mb: float = 0.0
    swap_percent: float = 0.0


class DiskDriveSchema(BaseModel):
    device: str
    mountpoint: str
    fstype: Optional[str] = None
    total_gb: float = 0.0
    used_gb: float = 0.0
    free_gb: float = 0.0
    utilization_percent: float = 0.0


class DiskIoSchema(BaseModel):
    read_bytes: int = 0
    write_bytes: int = 0
    read_count: int = 0
    write_count: int = 0


class NetworkInterfaceSchema(BaseModel):
    name: str
    is_up: bool = False
    speed_mbps: Optional[int] = None
    addresses: List[str] = Field(default_factory=list)


class NetworkMetricsSchema(BaseModel):
    upload_bps: float = 0.0
    download_bps: float = 0.0
    bytes_sent: int = 0
    bytes_recv: int = 0
    interfaces: List[NetworkInterfaceSchema] = Field(default_factory=list)


class SystemHostInfoSchema(BaseModel):
    os_name: str
    os_version: str
    platform: str
    architecture: str
    hostname: str
    boot_time: Optional[datetime] = None
    uptime_seconds: float = 0.0


class SystemMetricsSnapshotSchema(BaseModel):
    captured_at: datetime
    cpu: CpuMetricsSchema
    memory: MemoryMetricsSchema
    drives: List[DiskDriveSchema] = Field(default_factory=list)
    primary_disk_percent: float = 0.0
    disk_io: Optional[DiskIoSchema] = None
    network: NetworkMetricsSchema
    host: SystemHostInfoSchema
    warnings: List[str] = Field(default_factory=list)


class SystemMetricsHistoryPointSchema(BaseModel):
    id: int
    cpu_percent: float
    memory_percent: float
    memory_used_mb: float
    memory_total_mb: float
    disk_percent: float
    network_upload_bps: float
    network_download_bps: float
    active_processes: int
    devstation_processes: int
    captured_at: datetime


class ProcessInfoSchema(BaseModel):
    pid: int
    ppid: Optional[int] = None
    name: str
    category: str
    status: str
    cpu_percent: float = 0.0
    memory_mb: float = 0.0
    memory_percent: float = 0.0
    exe_path: Optional[str] = None
    command_summary: Optional[str] = None
    started_at: Optional[datetime] = None
    owned_by_devstation: bool = False
    ownership_reason: Optional[str] = None
    project_id: Optional[int] = None
    project_name: Optional[str] = None
    is_protected: bool = False
    can_stop: bool = False


class ProcessListResponse(BaseModel):
    total: int
    devstation_owned_count: int
    development_count: int
    captured_at: datetime
    items: List[ProcessInfoSchema] = Field(default_factory=list)


class ProcessStopRequest(BaseModel):
    confirm: bool = False
    reason: Optional[str] = Field(default=None, max_length=250)


class ProcessStopResponse(BaseModel):
    pid: int
    name: str
    stopped: bool
    message: str


class ManagedServerSchema(BaseModel):
    id: str
    name: str
    project_id: Optional[int] = None
    project_name: Optional[str] = None
    host: str = "127.0.0.1"
    port: Optional[int] = None
    pid: Optional[int] = None
    status: str = "unknown"
    started_at: Optional[datetime] = None
    last_health_check_at: Optional[datetime] = None
    health_check_status: str = "unknown"
    url: Optional[str] = None
    can_control: bool = False


class ServerListResponse(BaseModel):
    phase4_implemented: bool = False
    status: str = "not_implemented"
    message: str
    total: int = 0
    running_count: int = 0
    servers: List[ManagedServerSchema] = Field(default_factory=list)


class DockerMonitorContainerSchema(BaseModel):
    id: str
    short_id: str
    name: str
    image: str
    state: str
    status: str
    created_at: Optional[str] = None
    cpu_percent: Optional[float] = None
    memory_percent: Optional[float] = None
    memory_usage_text: Optional[str] = None


class DockerMonitorSummarySchema(BaseModel):
    available: bool
    daemon_running: bool
    health_status: str
    cli_version: Optional[str] = None
    engine_version: Optional[str] = None
    compose_version: Optional[str] = None
    active_context: Optional[str] = None
    diagnostic_message: str
    running_count: int = 0
    stopped_count: int = 0
    total_count: int = 0
    compose_project_count: int = 0
    containers: List[DockerMonitorContainerSchema] = Field(default_factory=list)


class ComponentHealthSchema(BaseModel):
    component_id: str
    name: str
    status: str  # healthy | warning | error | unavailable | unknown
    summary: str
    checked_at: datetime
    details: Dict[str, Any] = Field(default_factory=dict)


class SystemHealthReportSchema(BaseModel):
    overall_status: str
    checked_at: datetime
    agent_pid: int
    agent_uptime_seconds: float
    components: List[ComponentHealthSchema] = Field(default_factory=list)


class ActivityItemSchema(BaseModel):
    uid: str
    source_module: str
    event_type: str
    severity: str
    title: str
    message: str
    status: str
    project_id: Optional[int] = None
    project_name: Optional[str] = None
    entity_type: Optional[str] = None
    entity_id: Optional[str] = None
    created_at: datetime
    details: Dict[str, Any] = Field(default_factory=dict)


class ActivityFeedResponse(BaseModel):
    total: int
    page: int
    page_size: int
    has_more: bool
    items: List[ActivityItemSchema] = Field(default_factory=list)


class ActivityCreateRequest(BaseModel):
    source_module: str = Field(..., min_length=1, max_length=64)
    event_type: str = Field(..., min_length=1, max_length=96)
    severity: str = Field(default="info", pattern="^(info|warning|error|critical)$")
    title: str = Field(..., min_length=1, max_length=200)
    message: str = Field(..., min_length=1, max_length=2000)
    project_id: Optional[int] = None
    workspace_id: Optional[int] = None
    entity_type: Optional[str] = Field(default=None, max_length=64)
    entity_id: Optional[str] = Field(default=None, max_length=128)
    status: str = Field(default="recorded", max_length=48)
    details: Dict[str, Any] = Field(default_factory=dict)


class MonitoringAlertSchema(BaseModel):
    id: int
    dedupe_key: str
    source_module: str
    category: str
    severity: str
    title: str
    message: str
    project_id: Optional[int] = None
    entity_type: Optional[str] = None
    entity_id: Optional[str] = None
    is_read: bool
    is_dismissed: bool
    is_resolved: bool
    occurrence_count: int
    first_seen_at: datetime
    last_seen_at: datetime
    resolved_at: Optional[datetime] = None
    details: Dict[str, Any] = Field(default_factory=dict)


class AlertListResponse(BaseModel):
    total: int
    unread_count: int
    active_count: int
    items: List[MonitoringAlertSchema] = Field(default_factory=list)


class AlertActionResponse(BaseModel):
    alert: MonitoringAlertSchema
    message: str


class MonitoringPreferenceSchema(BaseModel):
    metrics_poll_interval_seconds: int
    process_poll_interval_seconds: int
    retention_days: int
    max_snapshot_rows: int
    max_activity_rows: int
    cpu_warning_threshold: float
    cpu_critical_threshold: float
    memory_warning_threshold: float
    memory_critical_threshold: float
    disk_warning_threshold: float
    disk_critical_threshold: float
    enable_resource_alerts: bool
    enable_docker_alerts: bool
    enable_desktop_notifications: bool
    updated_at: datetime


class MonitoringPreferenceUpdate(BaseModel):
    metrics_poll_interval_seconds: Optional[int] = Field(default=None, ge=2, le=60)
    process_poll_interval_seconds: Optional[int] = Field(default=None, ge=2, le=60)
    retention_days: Optional[int] = Field(default=None, ge=1, le=90)
    max_snapshot_rows: Optional[int] = Field(default=None, ge=60, le=5000)
    max_activity_rows: Optional[int] = Field(default=None, ge=100, le=20000)
    cpu_warning_threshold: Optional[float] = Field(default=None, ge=20.0, le=98.0)
    cpu_critical_threshold: Optional[float] = Field(default=None, ge=30.0, le=100.0)
    memory_warning_threshold: Optional[float] = Field(default=None, ge=20.0, le=98.0)
    memory_critical_threshold: Optional[float] = Field(default=None, ge=30.0, le=100.0)
    disk_warning_threshold: Optional[float] = Field(default=None, ge=20.0, le=98.0)
    disk_critical_threshold: Optional[float] = Field(default=None, ge=30.0, le=100.0)
    enable_resource_alerts: Optional[bool] = None
    enable_docker_alerts: Optional[bool] = None
    enable_desktop_notifications: Optional[bool] = None


class RetentionRunResponse(BaseModel):
    deleted_snapshots: int
    deleted_events: int
    deleted_resolved_alerts: int
    ran_at: datetime


class OperationalSummarySchema(BaseModel):
    projects_total: int = 0
    recent_projects: List[Dict[str, Any]] = Field(default_factory=list)
    database_connections_total: int = 0
    api_requests_24h: int = 0
    api_failures_24h: int = 0
    test_runs_recent: int = 0
    test_failures_recent: int = 0
    deployments_recent: int = 0
    active_workflows: int = 0
    pending_approvals: int = 0
    unread_alerts: int = 0
    active_alerts: int = 0


class MonitoringDashboardResponse(BaseModel):
    system: SystemMetricsSnapshotSchema
    health: SystemHealthReportSchema
    docker: DockerMonitorSummarySchema
    servers: ServerListResponse
    processes: ProcessListResponse
    operational: OperationalSummarySchema
    recent_activity: List[ActivityItemSchema] = Field(default_factory=list)
    active_alerts: List[MonitoringAlertSchema] = Field(default_factory=list)
    history: List[SystemMetricsHistoryPointSchema] = Field(default_factory=list)
