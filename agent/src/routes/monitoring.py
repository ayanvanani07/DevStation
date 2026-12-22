"""FastAPI routes for Phase 13 Monitoring & Activity."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from database.connection import get_db
from src.monitoring.collector import monitoring_collector
from src.monitoring.schemas import (
    ActivityCreateRequest,
    ActivityFeedResponse,
    ActivityItemSchema,
    AlertActionResponse,
    AlertListResponse,
    DockerMonitorSummarySchema,
    MonitoringAlertSchema,
    MonitoringDashboardResponse,
    MonitoringPreferenceSchema,
    MonitoringPreferenceUpdate,
    ProcessListResponse,
    ProcessStopRequest,
    ProcessStopResponse,
    RetentionRunResponse,
    ServerListResponse,
    SystemHealthReportSchema,
    SystemMetricsHistoryPointSchema,
    SystemMetricsSnapshotSchema,
)
from src.services import monitoring_service

router = APIRouter(prefix="/monitoring", tags=["monitoring"])


@router.get("/dashboard", response_model=MonitoringDashboardResponse)
def get_dashboard(db: Session = Depends(get_db)) -> MonitoringDashboardResponse:
    return monitoring_service.get_monitoring_dashboard(db)


@router.get("/health", response_model=SystemHealthReportSchema)
def get_health(db: Session = Depends(get_db)) -> SystemHealthReportSchema:
    return monitoring_service.evaluate_system_health(db, collector_running=monitoring_collector.is_running())


@router.get("/system", response_model=SystemMetricsSnapshotSchema)
def get_system_metrics() -> SystemMetricsSnapshotSchema:
    return monitoring_service.collect_system_metrics(include_per_core=True)


@router.get("/system/history", response_model=List[SystemMetricsHistoryPointSchema])
def get_system_metrics_history(
    limit: int = Query(default=60, ge=1, le=360),
    db: Session = Depends(get_db),
) -> List[SystemMetricsHistoryPointSchema]:
    return monitoring_service.get_system_history(db, limit=limit)


@router.post("/system/sample", response_model=SystemMetricsSnapshotSchema)
def trigger_sample_now() -> SystemMetricsSnapshotSchema:
    monitoring_collector.tick_once()
    return monitoring_service.collect_system_metrics(include_per_core=True)


@router.get("/processes", response_model=ProcessListResponse)
def list_processes(
    category: Optional[str] = Query(default="all"),
    search: Optional[str] = Query(default=None),
    sort_by: str = Query(default="cpu", pattern="^(cpu|memory|name)$"),
    limit: int = Query(default=80, ge=1, le=250),
    db: Session = Depends(get_db),
) -> ProcessListResponse:
    return monitoring_service.list_processes(db, category=category, search=search, sort_by=sort_by, limit=limit)


@router.post("/processes/{pid}/stop", response_model=ProcessStopResponse)
def stop_process(
    pid: int,
    payload: ProcessStopRequest,
    db: Session = Depends(get_db),
) -> ProcessStopResponse:
    return monitoring_service.stop_managed_process(db, pid, payload)


@router.get("/servers", response_model=ServerListResponse)
def list_servers() -> ServerListResponse:
    return monitoring_service.list_managed_servers()


@router.get("/docker", response_model=DockerMonitorSummarySchema)
def get_docker_monitoring(
    include_stats: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> DockerMonitorSummarySchema:
    return monitoring_service.collect_docker_summary(db, include_stats=include_stats)


@router.get("/activity", response_model=ActivityFeedResponse)
def list_activity(
    source_module: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    project_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
) -> ActivityFeedResponse:
    return monitoring_service.get_unified_activity_feed(
        db,
        source_module=source_module,
        severity=severity,
        project_id=project_id,
        status=status,
        search=search,
        page=page,
        page_size=page_size,
    )


@router.post("/activity", response_model=ActivityItemSchema, status_code=201)
def record_activity(
    payload: ActivityCreateRequest,
    db: Session = Depends(get_db),
) -> ActivityItemSchema:
    return monitoring_service.create_manual_activity_event(db, payload)


@router.get("/alerts", response_model=AlertListResponse)
def get_alerts(
    include_resolved: bool = Query(default=False),
    include_dismissed: bool = Query(default=False),
    severity: Optional[str] = Query(default=None),
    source_module: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=300),
    db: Session = Depends(get_db),
) -> AlertListResponse:
    return monitoring_service.list_alerts(
        db,
        include_resolved=include_resolved,
        include_dismissed=include_dismissed,
        severity=severity,
        source_module=source_module,
        limit=limit,
    )


@router.post("/alerts/evaluate", response_model=List[MonitoringAlertSchema])
def evaluate_alerts_now(db: Session = Depends(get_db)) -> List[MonitoringAlertSchema]:
    return monitoring_service.evaluate_alert_conditions(db)


@router.post("/alerts/{alert_id}/read", response_model=AlertActionResponse)
def mark_alert_read(
    alert_id: int,
    is_read: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> AlertActionResponse:
    return monitoring_service.mark_alert_read(db, alert_id, is_read=is_read)


@router.post("/alerts/{alert_id}/dismiss", response_model=AlertActionResponse)
def dismiss_alert(alert_id: int, db: Session = Depends(get_db)) -> AlertActionResponse:
    return monitoring_service.dismiss_alert(db, alert_id)


@router.post("/alerts/{alert_id}/resolve", response_model=AlertActionResponse)
def resolve_alert(alert_id: int, db: Session = Depends(get_db)) -> AlertActionResponse:
    return monitoring_service.verify_and_resolve_alert(db, alert_id)


@router.get("/preferences", response_model=MonitoringPreferenceSchema)
def get_monitoring_preferences(db: Session = Depends(get_db)) -> MonitoringPreferenceSchema:
    return monitoring_service.get_preferences(db)


@router.put("/preferences", response_model=MonitoringPreferenceSchema)
def update_monitoring_preferences(
    payload: MonitoringPreferenceUpdate,
    db: Session = Depends(get_db),
) -> MonitoringPreferenceSchema:
    return monitoring_service.update_preferences(db, payload)


@router.post("/retention/run", response_model=RetentionRunResponse)
def run_retention(db: Session = Depends(get_db)) -> RetentionRunResponse:
    return monitoring_service.run_retention_cleanup(db)
