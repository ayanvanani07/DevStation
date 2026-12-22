"""Service facade unifying Phase 13 Monitoring Dashboard, Operational Summary, and Controls."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import List, Optional

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from src.models.api_workbench import ApiRequestHistory
from src.models.automation import AutomationApproval, AutomationWorkflow
from src.models.database_manager import DatabaseConnection
from src.models.hosting import Deployment
from src.models.monitoring import MonitoringAlert, SystemMetricSnapshot
from src.models.project import Project
from src.models.quality import TestRun
from src.monitoring.activity_service import get_unified_activity_feed
from src.monitoring.alert_service import (
    dismiss_alert,
    evaluate_alert_conditions,
    list_alerts,
    mark_alert_read,
    verify_and_resolve_alert,
)
from src.monitoring.collector import monitoring_collector
from src.monitoring.docker_monitor import collect_docker_summary
from src.monitoring.event_registry import record_activity_event
from src.monitoring.health_monitor import evaluate_system_health
from src.monitoring.process_monitor import list_processes, stop_managed_process
from src.monitoring.retention import (
    get_preferences,
    run_retention_cleanup,
    update_preferences,
)
from src.monitoring.schemas import (
    ActivityCreateRequest,
    ActivityFeedResponse,
    ActivityItemSchema,
    AlertActionResponse,
    AlertListResponse,
    DockerMonitorSummarySchema,
    MonitoringDashboardResponse,
    MonitoringPreferenceSchema,
    MonitoringPreferenceUpdate,
    OperationalSummarySchema,
    ProcessListResponse,
    ProcessStopRequest,
    ProcessStopResponse,
    RetentionRunResponse,
    ServerListResponse,
    SystemHealthReportSchema,
    SystemMetricsHistoryPointSchema,
    SystemMetricsSnapshotSchema,
)
from src.monitoring.server_monitor import list_managed_servers
from src.monitoring.system_metrics import collect_system_metrics


def get_system_history(db: Session, limit: int = 60) -> List[SystemMetricsHistoryPointSchema]:
    rows = db.execute(
        select(SystemMetricSnapshot)
        .order_by(desc(SystemMetricSnapshot.captured_at), desc(SystemMetricSnapshot.id))
        .limit(max(1, min(limit, 360)))
    ).scalars().all()
    rows.reverse()
    return [
        SystemMetricsHistoryPointSchema(
            id=r.id,
            cpu_percent=r.cpu_percent,
            memory_percent=r.memory_percent,
            memory_used_mb=r.memory_used_mb,
            memory_total_mb=r.memory_total_mb,
            disk_percent=r.disk_percent,
            network_upload_bps=r.network_upload_bps,
            network_download_bps=r.network_download_bps,
            active_processes=r.active_processes,
            devstation_processes=r.devstation_processes,
            captured_at=r.captured_at,
        )
        for r in rows
    ]


def get_operational_summary(db: Session) -> OperationalSummarySchema:
    now_dt = datetime.now(timezone.utc)
    cutoff_24h = now_dt - timedelta(hours=24)

    projects_total = db.execute(select(func.count(Project.id))).scalar_one()
    recent_proj_rows = db.execute(
        select(Project)
        .order_by(desc(Project.last_opened_at), desc(Project.updated_at))
        .limit(5)
    ).scalars().all()
    recent_projects = [
        {
            "id": p.id,
            "name": p.name,
            "primary_technology": p.primary_technology,
            "last_opened_at": p.last_opened_at.isoformat() if p.last_opened_at else None,
        }
        for p in recent_proj_rows
    ]

    db_conn_total = db.execute(select(func.count(DatabaseConnection.id))).scalar_one()
    api_recent = db.execute(
        select(ApiRequestHistory).where(ApiRequestHistory.executed_at >= cutoff_24h)
    ).scalars().all()
    api_fail = sum(
        1
        for r in api_recent
        if (r.execution_status or "").lower() not in {"success", "completed", "ok", "passed"}
    )

    tests_recent = db.execute(select(TestRun).limit(50)).scalars().all()
    test_fail = sum(1 for r in tests_recent if (r.status or "").lower() in {"failed", "error"})

    deployments_count = db.execute(select(func.count(Deployment.id))).scalar_one()
    active_workflows = db.execute(
        select(func.count(AutomationWorkflow.id)).where(AutomationWorkflow.enabled.is_(True))
    ).scalar_one()
    pending_approvals = db.execute(
        select(func.count(AutomationApproval.id)).where(AutomationApproval.status == "pending")
    ).scalar_one()

    active_alerts = db.execute(
        select(MonitoringAlert).where(
            MonitoringAlert.is_resolved.is_(False),
            MonitoringAlert.is_dismissed.is_(False),
        )
    ).scalars().all()
    unread_alerts = sum(1 for a in active_alerts if not a.is_read)

    return OperationalSummarySchema(
        projects_total=int(projects_total),
        recent_projects=recent_projects,
        database_connections_total=int(db_conn_total),
        api_requests_24h=len(api_recent),
        api_failures_24h=api_fail,
        test_runs_recent=len(tests_recent),
        test_failures_recent=test_fail,
        deployments_recent=int(deployments_count),
        active_workflows=int(active_workflows),
        pending_approvals=int(pending_approvals),
        unread_alerts=unread_alerts,
        active_alerts=len(active_alerts),
    )


def get_monitoring_dashboard(db: Session) -> MonitoringDashboardResponse:
    system = collect_system_metrics(include_per_core=True)
    docker = collect_docker_summary(db, include_stats=False)
    servers = list_managed_servers()
    health = evaluate_system_health(
        db,
        collector_running=monitoring_collector.is_running(),
        docker_summary=docker,
        server_summary=servers,
    )
    processes = list_processes(db, category="development", sort_by="cpu", limit=20)
    operational = get_operational_summary(db)
    activity_feed = get_unified_activity_feed(db, page=1, page_size=12)
    alerts = list_alerts(db, include_resolved=False, include_dismissed=False, limit=15)
    history = get_system_history(db, limit=60)

    return MonitoringDashboardResponse(
        system=system,
        health=health,
        docker=docker,
        servers=servers,
        processes=processes,
        operational=operational,
        recent_activity=activity_feed.items,
        active_alerts=alerts.items,
        history=history,
    )


def create_manual_activity_event(db: Session, payload: ActivityCreateRequest) -> ActivityItemSchema:
    row = record_activity_event(
        db,
        source_module=payload.source_module,
        event_type=payload.event_type,
        severity=payload.severity,
        title=payload.title,
        message=payload.message,
        project_id=payload.project_id,
        workspace_id=payload.workspace_id,
        entity_type=payload.entity_type,
        entity_id=payload.entity_id,
        status=payload.status,
        details=payload.details,
    )
    return ActivityItemSchema(
        uid=f"event:{row.id}",
        source_module=row.source_module,
        event_type=row.event_type,
        severity=row.severity,
        title=row.title,
        message=row.message,
        status=row.status,
        project_id=row.project_id,
        project_name=None,
        entity_type=row.entity_type,
        entity_id=row.entity_id,
        created_at=row.created_at,
        details=row.details or {},
    )


__all__ = [
    "collect_docker_summary",
    "collect_system_metrics",
    "create_manual_activity_event",
    "dismiss_alert",
    "evaluate_alert_conditions",
    "evaluate_system_health",
    "get_monitoring_dashboard",
    "get_operational_summary",
    "get_preferences",
    "get_system_history",
    "get_unified_activity_feed",
    "list_alerts",
    "list_managed_servers",
    "list_processes",
    "mark_alert_read",
    "run_retention_cleanup",
    "stop_managed_process",
    "update_preferences",
    "verify_and_resolve_alert",
]
