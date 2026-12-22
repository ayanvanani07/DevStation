"""Deduplicated alert rule evaluation, lifecycle management, and verified resolution."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from src.core.ws_events import ws_event_hub
from src.models.monitoring import MonitoringAlert
from src.monitoring.docker_monitor import collect_docker_summary
from src.monitoring.event_registry import record_activity_event, sanitize_details
from src.monitoring.retention import get_or_create_preferences_model
from src.monitoring.schemas import (
    AlertActionResponse,
    AlertListResponse,
    MonitoringAlertSchema,
    SystemMetricsSnapshotSchema,
)
from src.monitoring.system_metrics import collect_system_metrics


def _alert_to_schema(row: MonitoringAlert) -> MonitoringAlertSchema:
    return MonitoringAlertSchema(
        id=row.id,
        dedupe_key=row.dedupe_key,
        source_module=row.source_module,
        category=row.category,
        severity=row.severity,
        title=row.title,
        message=row.message,
        project_id=row.project_id,
        entity_type=row.entity_type,
        entity_id=row.entity_id,
        is_read=row.is_read,
        is_dismissed=row.is_dismissed,
        is_resolved=row.is_resolved,
        occurrence_count=row.occurrence_count,
        first_seen_at=row.first_seen_at,
        last_seen_at=row.last_seen_at,
        resolved_at=row.resolved_at,
        details=row.details or {},
    )


def upsert_alert(
    db: Session,
    *,
    dedupe_key: str,
    source_module: str,
    category: str,
    severity: str,
    title: str,
    message: str,
    project_id: Optional[int] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
) -> MonitoringAlert:
    """Create or increment an active unresolved alert without flooding duplicate rows."""
    now_dt = datetime.now(timezone.utc)
    existing = db.execute(
        select(MonitoringAlert)
        .where(
            MonitoringAlert.dedupe_key == dedupe_key,
            MonitoringAlert.is_resolved.is_(False),
        )
        .limit(1)
    ).scalar_one_or_none()

    clean_details = sanitize_details(details)
    if existing is not None:
        existing.severity = severity
        existing.title = title[:200]
        existing.message = message[:2000]
        existing.occurrence_count += 1
        existing.last_seen_at = now_dt
        existing.details = clean_details
        db.commit()
        db.refresh(existing)
        return existing

    created = MonitoringAlert(
        dedupe_key=dedupe_key[:160],
        source_module=source_module[:64],
        category=category[:64],
        severity=severity,
        title=title[:200],
        message=message[:2000],
        project_id=project_id,
        entity_type=entity_type[:64] if entity_type else None,
        entity_id=entity_id[:128] if entity_id else None,
        first_seen_at=now_dt,
        last_seen_at=now_dt,
        details=clean_details,
    )
    db.add(created)
    db.commit()
    db.refresh(created)

    record_activity_event(
        db,
        source_module=source_module,
        event_type="monitoring.alert.triggered",
        severity=severity,
        title=title,
        message=message,
        project_id=project_id,
        entity_type="alert",
        entity_id=str(created.id),
        status="active",
        details=clean_details,
        publish_ws=False,
    )
    ws_event_hub.publish(
        "monitoring.alert",
        {
            "action": "created",
            "alert": _alert_to_schema(created).model_dump(mode="json"),
        },
    )
    return created


def auto_resolve_by_dedupe_key(db: Session, dedupe_key: str) -> int:
    """Resolve active alert(s) for a dedupe_key when live metrics confirm condition cleared."""
    now_dt = datetime.now(timezone.utc)
    rows = db.execute(
        select(MonitoringAlert).where(
            MonitoringAlert.dedupe_key == dedupe_key,
            MonitoringAlert.is_resolved.is_(False),
        )
    ).scalars().all()
    if not rows:
        return 0
    for row in rows:
        row.is_resolved = True
        row.resolved_at = now_dt
    db.commit()
    for row in rows:
        ws_event_hub.publish(
            "monitoring.alert",
            {
                "action": "resolved",
                "alert": _alert_to_schema(row).model_dump(mode="json"),
            },
        )
    return len(rows)


def evaluate_alert_conditions(
    db: Session, metrics: Optional[SystemMetricsSnapshotSchema] = None
) -> List[MonitoringAlertSchema]:
    """Evaluate real resource & Docker conditions against MonitoringPreference thresholds."""
    pref = get_or_create_preferences_model(db)
    snap = metrics or collect_system_metrics(include_per_core=False)
    active_alerts: List[MonitoringAlert] = []

    if pref.enable_resource_alerts:
        # CPU
        cpu_pct = snap.cpu.utilization_percent
        if cpu_pct >= pref.cpu_critical_threshold:
            active_alerts.append(
                upsert_alert(
                    db,
                    dedupe_key="system:cpu_high",
                    source_module="system",
                    category="resource",
                    severity="critical",
                    title=f"Critical CPU Usage ({cpu_pct:.1f}%)",
                    message=f"CPU utilization reached {cpu_pct:.1f}% (critical threshold {pref.cpu_critical_threshold:.1f}%).",
                    entity_type="resource",
                    entity_id="cpu",
                    details={"utilization_percent": cpu_pct, "threshold": pref.cpu_critical_threshold},
                )
            )
        elif cpu_pct >= pref.cpu_warning_threshold:
            active_alerts.append(
                upsert_alert(
                    db,
                    dedupe_key="system:cpu_high",
                    source_module="system",
                    category="resource",
                    severity="warning",
                    title=f"High CPU Usage ({cpu_pct:.1f}%)",
                    message=f"CPU utilization reached {cpu_pct:.1f}% (warning threshold {pref.cpu_warning_threshold:.1f}%).",
                    entity_type="resource",
                    entity_id="cpu",
                    details={"utilization_percent": cpu_pct, "threshold": pref.cpu_warning_threshold},
                )
            )
        else:
            auto_resolve_by_dedupe_key(db, "system:cpu_high")

        # Memory
        mem_pct = snap.memory.utilization_percent
        if mem_pct >= pref.memory_critical_threshold:
            active_alerts.append(
                upsert_alert(
                    db,
                    dedupe_key="system:memory_high",
                    source_module="system",
                    category="resource",
                    severity="critical",
                    title=f"Critical Memory Usage ({mem_pct:.1f}%)",
                    message=f"RAM utilization reached {mem_pct:.1f}% ({snap.memory.used_mb:.0f} / {snap.memory.total_mb:.0f} MB).",
                    entity_type="resource",
                    entity_id="memory",
                    details={"utilization_percent": mem_pct, "threshold": pref.memory_critical_threshold},
                )
            )
        elif mem_pct >= pref.memory_warning_threshold:
            active_alerts.append(
                upsert_alert(
                    db,
                    dedupe_key="system:memory_high",
                    source_module="system",
                    category="resource",
                    severity="warning",
                    title=f"High Memory Usage ({mem_pct:.1f}%)",
                    message=f"RAM utilization reached {mem_pct:.1f}% (warning threshold {pref.memory_warning_threshold:.1f}%).",
                    entity_type="resource",
                    entity_id="memory",
                    details={"utilization_percent": mem_pct, "threshold": pref.memory_warning_threshold},
                )
            )
        else:
            auto_resolve_by_dedupe_key(db, "system:memory_high")

        # Disk (check highest utilization drive)
        max_drive = max(snap.drives, key=lambda d: d.utilization_percent, default=None)
        if max_drive is not None:
            if max_drive.utilization_percent >= pref.disk_critical_threshold:
                active_alerts.append(
                    upsert_alert(
                        db,
                        dedupe_key="system:disk_high",
                        source_module="system",
                        category="storage",
                        severity="critical",
                        title=f"Critical Disk Usage on {max_drive.mountpoint} ({max_drive.utilization_percent:.1f}%)",
                        message=f"Drive {max_drive.mountpoint} has only {max_drive.free_gb:.1f} GB free.",
                        entity_type="resource",
                        entity_id=max_drive.mountpoint,
                        details={"mountpoint": max_drive.mountpoint, "utilization_percent": max_drive.utilization_percent},
                    )
                )
            elif max_drive.utilization_percent >= pref.disk_warning_threshold:
                active_alerts.append(
                    upsert_alert(
                        db,
                        dedupe_key="system:disk_high",
                        source_module="system",
                        category="storage",
                        severity="warning",
                        title=f"High Disk Usage on {max_drive.mountpoint} ({max_drive.utilization_percent:.1f}%)",
                        message=f"Drive {max_drive.mountpoint} usage reached {max_drive.utilization_percent:.1f}%.",
                        entity_type="resource",
                        entity_id=max_drive.mountpoint,
                        details={"mountpoint": max_drive.mountpoint, "utilization_percent": max_drive.utilization_percent},
                    )
                )
            else:
                auto_resolve_by_dedupe_key(db, "system:disk_high")

    if pref.enable_docker_alerts:
        docker_info = collect_docker_summary(db, include_stats=False)
        if docker_info.available and not docker_info.daemon_running:
            active_alerts.append(
                upsert_alert(
                    db,
                    dedupe_key="docker:daemon_stopped",
                    source_module="docker",
                    category="infrastructure",
                    severity="warning",
                    title="Docker Daemon Unavailable",
                    message=docker_info.diagnostic_message,
                    entity_type="docker",
                    entity_id="engine",
                    details={"active_context": docker_info.active_context},
                )
            )
        elif docker_info.daemon_running:
            auto_resolve_by_dedupe_key(db, "docker:daemon_stopped")

    return [_alert_to_schema(a) for a in active_alerts]


def list_alerts(
    db: Session,
    *,
    include_resolved: bool = False,
    include_dismissed: bool = False,
    severity: Optional[str] = None,
    source_module: Optional[str] = None,
    limit: int = 100,
) -> AlertListResponse:
    stmt = select(MonitoringAlert)
    if not include_resolved:
        stmt = stmt.where(MonitoringAlert.is_resolved.is_(False))
    if not include_dismissed:
        stmt = stmt.where(MonitoringAlert.is_dismissed.is_(False))
    if severity and severity != "all":
        stmt = stmt.where(MonitoringAlert.severity == severity.lower())
    if source_module and source_module != "all":
        stmt = stmt.where(MonitoringAlert.source_module == source_module.lower())

    rows = db.execute(
        stmt.order_by(desc(MonitoringAlert.last_seen_at), desc(MonitoringAlert.id)).limit(max(1, min(limit, 300)))
    ).scalars().all()

    all_active = db.execute(
        select(MonitoringAlert).where(
            MonitoringAlert.is_resolved.is_(False),
            MonitoringAlert.is_dismissed.is_(False),
        )
    ).scalars().all()
    unread = sum(1 for r in all_active if not r.is_read)

    return AlertListResponse(
        total=len(rows),
        unread_count=unread,
        active_count=len(all_active),
        items=[_alert_to_schema(r) for r in rows],
    )


def _get_alert_or_404(db: Session, alert_id: int) -> MonitoringAlert:
    row = db.get(MonitoringAlert, alert_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Monitoring alert {alert_id} not found.")
    return row


def mark_alert_read(db: Session, alert_id: int, is_read: bool = True) -> AlertActionResponse:
    row = _get_alert_or_404(db, alert_id)
    row.is_read = bool(is_read)
    db.commit()
    db.refresh(row)
    return AlertActionResponse(
        alert=_alert_to_schema(row),
        message="Alert marked as read." if is_read else "Alert marked as unread.",
    )


def dismiss_alert(db: Session, alert_id: int) -> AlertActionResponse:
    row = _get_alert_or_404(db, alert_id)
    row.is_dismissed = True
    row.is_read = True
    db.commit()
    db.refresh(row)
    return AlertActionResponse(alert=_alert_to_schema(row), message="Alert dismissed from active tray.")


def verify_and_resolve_alert(db: Session, alert_id: int) -> AlertActionResponse:
    """Re-verify the live underlying condition before marking an alert resolved (never fake resolution)."""
    row = _get_alert_or_404(db, alert_id)
    if row.is_resolved:
        return AlertActionResponse(alert=_alert_to_schema(row), message="Alert is already resolved.")

    pref = get_or_create_preferences_model(db)
    if row.dedupe_key == "system:cpu_high":
        snap = collect_system_metrics(include_per_core=False)
        if snap.cpu.utilization_percent >= pref.cpu_warning_threshold:
            raise HTTPException(
                status_code=409,
                detail=f"Cannot resolve alert: CPU utilization is still {snap.cpu.utilization_percent:.1f}% (threshold {pref.cpu_warning_threshold:.1f}%).",
            )
    elif row.dedupe_key == "system:memory_high":
        snap = collect_system_metrics(include_per_core=False)
        if snap.memory.utilization_percent >= pref.memory_warning_threshold:
            raise HTTPException(
                status_code=409,
                detail=f"Cannot resolve alert: Memory utilization is still {snap.memory.utilization_percent:.1f}% (threshold {pref.memory_warning_threshold:.1f}%).",
            )
    elif row.dedupe_key == "system:disk_high":
        snap = collect_system_metrics(include_per_core=False)
        max_drive = max(snap.drives, key=lambda d: d.utilization_percent, default=None)
        if max_drive and max_drive.utilization_percent >= pref.disk_warning_threshold:
            raise HTTPException(
                status_code=409,
                detail=f"Cannot resolve alert: Drive {max_drive.mountpoint} is still at {max_drive.utilization_percent:.1f}%.",
            )
    elif row.dedupe_key == "docker:daemon_stopped":
        docker = collect_docker_summary(db, include_stats=False)
        if docker.available and not docker.daemon_running:
            raise HTTPException(
                status_code=409,
                detail="Cannot resolve alert: Docker Engine daemon is still stopped.",
            )

    row.is_resolved = True
    row.is_read = True
    row.resolved_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)
    ws_event_hub.publish(
        "monitoring.alert",
        {"action": "resolved", "alert": _alert_to_schema(row).model_dump(mode="json")},
    )
    return AlertActionResponse(alert=_alert_to_schema(row), message="Condition verified and alert resolved.")
