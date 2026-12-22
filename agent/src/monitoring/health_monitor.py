"""Component-level DevStation self-health diagnostics."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List

from sqlalchemy.orm import Session

from src.automation.scheduler import workflow_scheduler
from src.core.ws_events import ws_event_hub
from src.monitoring.docker_monitor import collect_docker_summary
from src.monitoring.schemas import (
    ComponentHealthSchema,
    DockerMonitorSummarySchema,
    ServerListResponse,
    SystemHealthReportSchema,
)
from src.monitoring.server_monitor import list_managed_servers
from src.services.health_service import get_health_status


def evaluate_system_health(
    db: Session,
    collector_running: bool = True,
    docker_summary: DockerMonitorSummarySchema | None = None,
    server_summary: ServerListResponse | None = None,
) -> SystemHealthReportSchema:
    """Inspect real health of Agent API, SQLite DB, WebSocket Hub, Scheduler, Collector, Docker, and Phase 4 Servers."""
    now_dt = datetime.now(timezone.utc)
    health = get_health_status()
    components: List[ComponentHealthSchema] = []

    # 1. Agent API
    components.append(
        ComponentHealthSchema(
            component_id="agent_api",
            name="Local Agent API",
            status="healthy",
            summary=f"Running PID {health.pid} (uptime {round(health.uptime_seconds, 1)}s).",
            checked_at=now_dt,
            details={"pid": health.pid, "version": health.version, "environment": health.environment},
        )
    )

    # 2. SQLite Database
    db_ok = bool(health.database.connected)
    components.append(
        ComponentHealthSchema(
            component_id="database",
            name="Local SQLite Database",
            status="healthy" if db_ok else "error",
            summary=(
                f"Connected ({health.database.dialect}) at {health.database.path}."
                if db_ok
                else f"Database connection failed: {health.database.error}"
            ),
            checked_at=now_dt,
            details={"dialect": health.database.dialect, "connected": db_ok},
        )
    )

    # 3. WebSocket Hub
    ws_active = hasattr(ws_event_hub, "_clients")
    ws_clients = len(getattr(ws_event_hub, "_clients", set())) if ws_active else 0
    components.append(
        ComponentHealthSchema(
            component_id="websocket",
            name="WebSocket Event Hub",
            status="healthy" if ws_active else "unavailable",
            summary=f"Hub ready on /ws/v1/events ({ws_clients} connected client(s)).",
            checked_at=now_dt,
            details={"connected_clients": ws_clients},
        )
    )

    # 4. Automation Scheduler
    sched_running = bool(workflow_scheduler.is_running())
    components.append(
        ComponentHealthSchema(
            component_id="workflow_scheduler",
            name="Automation Scheduler",
            status="healthy" if sched_running else "warning",
            summary=(
                "Background workflow scheduler active."
                if sched_running
                else "Background workflow scheduler is stopped."
            ),
            checked_at=now_dt,
            details={"running": sched_running},
        )
    )

    # 5. Monitoring Collector
    components.append(
        ComponentHealthSchema(
            component_id="monitoring_collector",
            name="Metrics & Alert Collector",
            status="healthy" if collector_running else "warning",
            summary=(
                "Background system metrics & alert sampler active."
                if collector_running
                else "Background collector is paused (on-demand collection still available)."
            ),
            checked_at=now_dt,
            details={"running": collector_running},
        )
    )

    # 6. Docker Engine (optional infra)
    docker = docker_summary if docker_summary is not None else collect_docker_summary(db, include_stats=False)
    docker_status = "healthy" if docker.daemon_running else ("warning" if docker.available else "unavailable")
    components.append(
        ComponentHealthSchema(
            component_id="docker_engine",
            name="Docker Engine",
            status=docker_status,
            summary=docker.diagnostic_message,
            checked_at=now_dt,
            details={
                "cli_installed": docker.available,
                "daemon_running": docker.daemon_running,
                "active_context": docker.active_context,
                "running_containers": docker.running_count,
            },
        )
    )

    # 7. Phase 4 Managed Servers (honest empty status until Phase 4 lands)
    servers = server_summary if server_summary is not None else list_managed_servers()
    components.append(
        ComponentHealthSchema(
            component_id="local_servers",
            name="Local Server Manager (Phase 4)",
            status="healthy" if servers.phase4_implemented else "unavailable",
            summary=servers.message,
            checked_at=now_dt,
            details={"phase4_implemented": servers.phase4_implemented, "running_count": servers.running_count},
        )
    )

    if any(c.status == "error" for c in components):
        overall = "error"
    elif any(c.status == "warning" for c in components if c.component_id != "docker_engine"):
        overall = "warning"
    else:
        overall = "healthy"

    return SystemHealthReportSchema(
        overall_status=overall,
        checked_at=now_dt,
        agent_pid=health.pid,
        agent_uptime_seconds=health.uptime_seconds,
        components=components,
    )
