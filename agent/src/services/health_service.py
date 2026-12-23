"""Service layer for agent health, version, and host diagnostics."""

import os
import platform
import time
from datetime import datetime, timezone

import psutil

from config import settings
from database.connection import check_database_health
from src.schema.system import (
    DatabaseHealthSchema,
    HealthResponse,
    SystemSummarySchema,
    VersionResponse,
)

_PROCESS_START_TIME = time.monotonic()


def get_system_summary() -> SystemSummarySchema:
    """Collect real local system metrics via psutil without blocking."""
    mem = psutil.virtual_memory()
    disk_root = str(settings.resolved_data_dir.anchor or "/")
    disk = psutil.disk_usage(disk_root)
    return SystemSummarySchema(
        platform=platform.platform(),
        python_version=platform.python_version(),
        cpu_percent=round(psutil.cpu_percent(interval=None), 1),
        memory_percent=round(mem.percent, 1),
        memory_used_mb=round(mem.used / (1024 * 1024), 1),
        memory_total_mb=round(mem.total / (1024 * 1024), 1),
        disk_percent=round(disk.percent, 1),
    )


def get_health_status() -> HealthResponse:
    """Build the agent health payload including database connectivity and uptime."""
    db_state = check_database_health()
    db_schema = DatabaseHealthSchema(**db_state)
    overall_status = "healthy" if db_schema.connected else "degraded"

    return HealthResponse(
        status=overall_status,
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.env,
        pid=os.getpid(),
        uptime_seconds=round(time.monotonic() - _PROCESS_START_TIME, 2),
        timestamp=datetime.now(timezone.utc).isoformat(),
        data_dir=str(settings.resolved_data_dir),
        database=db_schema,
        system=get_system_summary(),
    )


def get_version_info() -> VersionResponse:
    """Return service version and API contract metadata."""
    from src.system.contracts import normalize_architecture
    from src.system.registry import get_platform_adapter_registry

    adapter = get_platform_adapter_registry().resolve_active_adapter()
    return VersionResponse(
        name=settings.app_name,
        version=settings.app_version,
        api_version=settings.api_version,
        schema_version=settings.schema_version,
        api_prefix=settings.api_prefix,
        ws_prefix=settings.ws_prefix,
        python_version=platform.python_version(),
        platform=platform.platform(),
        platform_family=adapter.platform_family.value,
        architecture=normalize_architecture(platform.machine()).value,
    )
