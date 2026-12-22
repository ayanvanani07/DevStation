"""Unified chronological Activity Timeline aggregating Phase 13 events & existing module histories."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from src.models.activity import Activity
from src.models.api_workbench import ApiRequestHistory
from src.models.automation import AutomationExecution, AutomationWorkflow
from src.models.database_manager import DatabaseConnection, DatabaseQueryHistory
from src.models.hosting import Deployment, HostedProject, HostingConnection
from src.models.monitoring import ActivityEvent
from src.models.project import Project
from src.models.quality import QualityExecution, TestRun
from src.monitoring.event_registry import redact_text, sanitize_details
from src.monitoring.schemas import ActivityFeedResponse, ActivityItemSchema


def _ensure_utc(dt: Optional[datetime]) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _map_severity_from_status(status: str, default: str = "info") -> str:
    low = (status or "").lower()
    if any(k in low for k in ("fail", "error", "critical", "crash", "rejected")):
        return "error"
    if any(k in low for k in ("warn", "cancel", "waiting", "timeout", "degraded")):
        return "warning"
    return default


def get_unified_activity_feed(
    db: Session,
    *,
    source_module: Optional[str] = None,
    severity: Optional[str] = None,
    project_id: Optional[int] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 30,
) -> ActivityFeedResponse:
    """Aggregate real operational activity across DevStation modules without secret exposure."""
    project_names: Dict[int, str] = {
        int(pid): str(name)
        for pid, name in db.execute(select(Project.id, Project.name)).all()
    }

    items: List[ActivityItemSchema] = []
    fetch_cap = 150

    # 1. Structured Phase 13 ActivityEvents
    ev_rows = db.execute(
        select(ActivityEvent).order_by(desc(ActivityEvent.created_at), desc(ActivityEvent.id)).limit(fetch_cap)
    ).scalars().all()
    for row in ev_rows:
        items.append(
            ActivityItemSchema(
                uid=f"event:{row.id}",
                source_module=row.source_module,
                event_type=row.event_type,
                severity=row.severity,
                title=row.title,
                message=redact_text(row.message),
                status=row.status,
                project_id=row.project_id,
                project_name=project_names.get(row.project_id) if row.project_id else None,
                entity_type=row.entity_type,
                entity_id=row.entity_id,
                created_at=_ensure_utc(row.created_at),
                details=sanitize_details(row.details),
            )
        )

    # 2. Core Activities (Projects, Git, Docker, Documentation, Hosting, Automation lifecycle)
    act_rows = db.execute(
        select(Activity).order_by(desc(Activity.created_at), desc(Activity.id)).limit(fetch_cap)
    ).scalars().all()
    for row in act_rows:
        mod = row.entity_type or "core"
        act_lower = (row.action or "").lower()
        sev = "error" if "fail" in act_lower or "error" in act_lower else ("warning" if "delete" in act_lower or "remove" in act_lower else "info")
        items.append(
            ActivityItemSchema(
                uid=f"activity:{row.id}",
                source_module=mod,
                event_type=f"{mod}.{row.action}",
                severity=sev,
                title=f"{mod.title()}: {row.action.replace('_', ' ')}",
                message=redact_text(row.message),
                status=row.action,
                project_id=row.project_id,
                project_name=project_names.get(row.project_id) if row.project_id else None,
                entity_type=row.entity_type,
                entity_id=str(row.entity_id) if row.entity_id is not None else None,
                created_at=_ensure_utc(row.created_at),
                details={},
            )
        )

    # 3. API Workbench History (Redacted URL & status code only; no headers/tokens)
    api_rows = db.execute(
        select(ApiRequestHistory)
        .order_by(desc(ApiRequestHistory.executed_at), desc(ApiRequestHistory.id))
        .limit(80)
    ).scalars().all()
    for row in api_rows:
        ok = (row.execution_status or "").lower() in {"success", "completed", "ok", "passed"}
        sev = "info" if ok else "error"
        items.append(
            ActivityItemSchema(
                uid=f"api:{row.id}",
                source_module="api_workbench",
                event_type="api.request.executed",
                severity=sev,
                title=f"{row.method} {row.request_name}",
                message=f"{row.method} {redact_text(row.redacted_url)} -> {row.status_code or row.execution_status}",
                status=row.execution_status,
                project_id=None,
                project_name=None,
                entity_type="api_request",
                entity_id=str(row.id),
                created_at=_ensure_utc(row.executed_at),
                details={
                    "method": row.method,
                    "status_code": row.status_code,
                    "duration_ms": row.duration_ms,
                },
            )
        )

    # 4. Database Query History (Query summary redacted; no credentials)
    conn_names: Dict[int, str] = {
        int(cid): str(cname)
        for cid, cname in db.execute(select(DatabaseConnection.id, DatabaseConnection.name)).all()
    }
    db_rows = db.execute(
        select(DatabaseQueryHistory)
        .order_by(desc(DatabaseQueryHistory.executed_at), desc(DatabaseQueryHistory.id))
        .limit(80)
    ).scalars().all()
    for row in db_rows:
        cname = conn_names.get(row.connection_id, f"Connection #{row.connection_id}")
        snippet = redact_text(row.query_text).replace("\n", " ")[:90]
        items.append(
            ActivityItemSchema(
                uid=f"db:{row.id}",
                source_module="database",
                event_type="database.query.executed",
                severity=_map_severity_from_status(row.execution_status),
                title=f"SQL Query on {cname}",
                message=f"[{row.execution_status}] {snippet}",
                status=row.execution_status,
                project_id=None,
                project_name=None,
                entity_type="database_query",
                entity_id=str(row.id),
                created_at=_ensure_utc(row.executed_at),
                details={
                    "connection": cname,
                    "duration_seconds": row.execution_duration,
                    "row_count": row.returned_row_count,
                },
            )
        )

    # 5. Hosting Deployments
    hosted_map: Dict[int, tuple[str, Optional[int], str]] = {}
    hp_rows = db.execute(
        select(
            HostedProject.id,
            HostedProject.name,
            HostedProject.local_project_id,
            HostingConnection.provider,
        ).join(HostingConnection, HostingConnection.id == HostedProject.hosting_connection_id)
    ).all()
    for hp_id, hp_name, local_pid, provider in hp_rows:
        hosted_map[int(hp_id)] = (str(hp_name), local_pid, str(provider))

    dep_rows = db.execute(
        select(Deployment).order_by(desc(Deployment.created_at), desc(Deployment.id)).limit(80)
    ).scalars().all()
    for row in dep_rows:
        hp_name, local_pid, provider = hosted_map.get(
            row.hosted_project_id, (f"Project #{row.hosted_project_id}", None, "hosting")
        )
        items.append(
            ActivityItemSchema(
                uid=f"deploy:{row.id}",
                source_module="hosting",
                event_type="hosting.deployment",
                severity=_map_severity_from_status(row.deployment_status),
                title=f"Deploy {hp_name} ({provider})",
                message=f"Environment: {row.environment} · Branch: {row.branch or 'default'} · Status: {row.deployment_status}",
                status=row.deployment_status,
                project_id=local_pid,
                project_name=project_names.get(local_pid) if local_pid else None,
                entity_type="deployment",
                entity_id=str(row.id),
                created_at=_ensure_utc(row.started_at or row.created_at),
                details={"provider": provider, "environment": row.environment, "url": row.deployment_url},
            )
        )

    # 6. Testing & Quality Runs
    test_rows = db.execute(
        select(TestRun).order_by(desc(TestRun.started_at), desc(TestRun.id)).limit(80)
    ).scalars().all()
    for row in test_rows:
        items.append(
            ActivityItemSchema(
                uid=f"test:{row.id}",
                source_module="quality",
                event_type="quality.test.run",
                severity=_map_severity_from_status(row.status),
                title=f"Test Suite ({row.framework})",
                message=(
                    f"Status: {row.status} · Total: {row.total_tests if row.total_tests is not None else 'n/a'} · "
                    f"Passed: {row.passed_tests if row.passed_tests is not None else 'n/a'} · "
                    f"Failed: {row.failed_tests if row.failed_tests is not None else 'n/a'}"
                ),
                status=row.status,
                project_id=row.project_id,
                project_name=project_names.get(row.project_id),
                entity_type="test_run",
                entity_id=str(row.id),
                created_at=_ensure_utc(row.started_at),
                details={"framework": row.framework, "exit_code": row.exit_code, "duration": row.duration},
            )
        )

    qual_rows = db.execute(
        select(QualityExecution).order_by(desc(QualityExecution.started_at), desc(QualityExecution.id)).limit(60)
    ).scalars().all()
    for row in qual_rows:
        tool_label = row.tool_name or row.check_kind
        findings_total = int(row.error_count or 0) + int(row.warning_count or 0)
        items.append(
            ActivityItemSchema(
                uid=f"quality_exec:{row.id}",
                source_module="quality",
                event_type=f"quality.{row.check_kind}",
                severity=_map_severity_from_status(row.status),
                title=f"{row.check_kind.title()}: {tool_label}",
                message=f"Errors: {row.error_count} · Warnings: {row.warning_count} · Status: {row.status}",
                status=row.status,
                project_id=row.project_id,
                project_name=project_names.get(row.project_id),
                entity_type="quality_execution",
                entity_id=str(row.id),
                created_at=_ensure_utc(row.started_at),
                details={
                    "tool": tool_label,
                    "error_count": row.error_count,
                    "warning_count": row.warning_count,
                    "findings_count": findings_total,
                },
            )
        )

    # 7. Workflow Automation Executions
    wf_names: Dict[int, str] = {
        int(wid): str(wname)
        for wid, wname in db.execute(select(AutomationWorkflow.id, AutomationWorkflow.name)).all()
    }
    exec_rows = db.execute(
        select(AutomationExecution)
        .order_by(desc(AutomationExecution.started_at), desc(AutomationExecution.id))
        .limit(80)
    ).scalars().all()
    for row in exec_rows:
        wname = wf_names.get(row.workflow_id, f"Workflow #{row.workflow_id}")
        items.append(
            ActivityItemSchema(
                uid=f"workflow:{row.id}",
                source_module="automation",
                event_type="automation.workflow.execution",
                severity=_map_severity_from_status(row.status),
                title=f"Workflow: {wname}",
                message=row.error_summary or f"Triggered via {row.trigger_source} · Status: {row.status}",
                status=row.status,
                project_id=row.project_id,
                project_name=project_names.get(row.project_id) if row.project_id else None,
                entity_type="automation_execution",
                entity_id=str(row.id),
                created_at=_ensure_utc(row.started_at),
                details={"trigger_source": row.trigger_source, "duration": row.duration},
            )
        )

    # Filters
    if source_module and source_module != "all":
        mod_low = source_module.strip().lower()
        items = [it for it in items if it.source_module.lower() == mod_low]

    if severity and severity != "all":
        sev_low = severity.strip().lower()
        items = [it for it in items if it.severity.lower() == sev_low]

    if project_id is not None:
        items = [it for it in items if it.project_id == project_id]

    if status and status.strip():
        st_low = status.strip().lower()
        items = [it for it in items if st_low in it.status.lower()]

    if search and search.strip():
        q = search.strip().lower()
        items = [
            it
            for it in items
            if q in it.title.lower()
            or q in it.message.lower()
            or q in it.source_module.lower()
            or (it.project_name and q in it.project_name.lower())
        ]

    # Sort descending chronologically
    items.sort(key=lambda it: it.created_at, reverse=True)

    safe_page = max(1, page)
    safe_size = max(1, min(page_size, 100))
    total = len(items)
    start = (safe_page - 1) * safe_size
    page_items = items[start : start + safe_size]

    return ActivityFeedResponse(
        total=total,
        page=safe_page,
        page_size=safe_size,
        has_more=(start + safe_size) < total,
        items=page_items,
    )
