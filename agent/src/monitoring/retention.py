"""Monitoring preference management and bounded retention cleanup."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import asc, delete, func, select
from sqlalchemy.orm import Session

from src.models.monitoring import (
    ActivityEvent,
    MonitoringAlert,
    MonitoringPreference,
    SystemMetricSnapshot,
)
from src.monitoring.schemas import (
    MonitoringPreferenceSchema,
    MonitoringPreferenceUpdate,
    RetentionRunResponse,
)


def _pref_to_schema(pref: MonitoringPreference) -> MonitoringPreferenceSchema:
    return MonitoringPreferenceSchema(
        metrics_poll_interval_seconds=pref.metrics_poll_interval_seconds,
        process_poll_interval_seconds=pref.process_poll_interval_seconds,
        retention_days=pref.retention_days,
        max_snapshot_rows=pref.max_snapshot_rows,
        max_activity_rows=pref.max_activity_rows,
        cpu_warning_threshold=pref.cpu_warning_threshold,
        cpu_critical_threshold=pref.cpu_critical_threshold,
        memory_warning_threshold=pref.memory_warning_threshold,
        memory_critical_threshold=pref.memory_critical_threshold,
        disk_warning_threshold=pref.disk_warning_threshold,
        disk_critical_threshold=pref.disk_critical_threshold,
        enable_resource_alerts=pref.enable_resource_alerts,
        enable_docker_alerts=pref.enable_docker_alerts,
        enable_desktop_notifications=pref.enable_desktop_notifications,
        updated_at=pref.updated_at,
    )


def get_or_create_preferences_model(db: Session) -> MonitoringPreference:
    pref = db.execute(select(MonitoringPreference).limit(1)).scalar_one_or_none()
    if pref is None:
        pref = MonitoringPreference()
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return pref


def get_preferences(db: Session) -> MonitoringPreferenceSchema:
    return _pref_to_schema(get_or_create_preferences_model(db))


def update_preferences(
    db: Session, payload: MonitoringPreferenceUpdate
) -> MonitoringPreferenceSchema:
    pref = get_or_create_preferences_model(db)
    data = payload.model_dump(exclude_unset=True)

    # Cross-check warning < critical against merged values
    merged_pairs = [
        (
            data.get("cpu_warning_threshold", pref.cpu_warning_threshold),
            data.get("cpu_critical_threshold", pref.cpu_critical_threshold),
            "CPU",
        ),
        (
            data.get("memory_warning_threshold", pref.memory_warning_threshold),
            data.get("memory_critical_threshold", pref.memory_critical_threshold),
            "Memory",
        ),
        (
            data.get("disk_warning_threshold", pref.disk_warning_threshold),
            data.get("disk_critical_threshold", pref.disk_critical_threshold),
            "Disk",
        ),
    ]
    for warn, crit, label in merged_pairs:
        if warn >= crit:
            from fastapi import HTTPException

            raise HTTPException(
                status_code=422,
                detail=f"{label} warning threshold ({warn}) must be strictly lower than critical ({crit}).",
            )

    for key, val in data.items():
        setattr(pref, key, val)
    pref.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(pref)
    return _pref_to_schema(pref)


def run_retention_cleanup(db: Session) -> RetentionRunResponse:
    """Enforce retention age and maximum row limits across snapshots, events, and resolved alerts."""
    pref = get_or_create_preferences_model(db)
    now_dt = datetime.now(timezone.utc)
    cutoff = now_dt - timedelta(days=max(1, pref.retention_days))

    # 1. Age-based pruning
    del_snap_age = db.execute(
        delete(SystemMetricSnapshot).where(SystemMetricSnapshot.captured_at < cutoff)
    ).rowcount or 0

    del_event_age = db.execute(
        delete(ActivityEvent).where(ActivityEvent.created_at < cutoff)
    ).rowcount or 0

    del_alerts = db.execute(
        delete(MonitoringAlert).where(
            MonitoringAlert.is_resolved.is_(True),
            MonitoringAlert.resolved_at.is_not(None),
            MonitoringAlert.resolved_at < cutoff,
        )
    ).rowcount or 0

    # 2. Max row caps
    del_snap_cap = 0
    snap_count = db.execute(select(func.count(SystemMetricSnapshot.id))).scalar_one()
    if snap_count > pref.max_snapshot_rows:
        excess = snap_count - pref.max_snapshot_rows
        old_ids = db.execute(
            select(SystemMetricSnapshot.id)
            .order_by(asc(SystemMetricSnapshot.captured_at), asc(SystemMetricSnapshot.id))
            .limit(excess)
        ).scalars().all()
        if old_ids:
            del_snap_cap = db.execute(
                delete(SystemMetricSnapshot).where(SystemMetricSnapshot.id.in_(old_ids))
            ).rowcount or 0

    del_event_cap = 0
    event_count = db.execute(select(func.count(ActivityEvent.id))).scalar_one()
    if event_count > pref.max_activity_rows:
        excess = event_count - pref.max_activity_rows
        old_ids = db.execute(
            select(ActivityEvent.id)
            .order_by(asc(ActivityEvent.created_at), asc(ActivityEvent.id))
            .limit(excess)
        ).scalars().all()
        if old_ids:
            del_event_cap = db.execute(
                delete(ActivityEvent).where(ActivityEvent.id.in_(old_ids))
            ).rowcount or 0

    db.commit()
    return RetentionRunResponse(
        deleted_snapshots=int(del_snap_age + del_snap_cap),
        deleted_events=int(del_event_age + del_event_cap),
        deleted_resolved_alerts=int(del_alerts),
        ran_at=now_dt,
    )
