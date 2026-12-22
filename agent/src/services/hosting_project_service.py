"""Service layer for importing, configuring, syncing, and unregistering hosted projects."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy import asc, desc, select
from sqlalchemy.orm import Session

from src.integrations.hosting.base import (
    HostingProviderError,
    RemoteDeploymentInfo,
    redact_hosting_error,
)
from src.integrations.hosting.registry import get_hosting_adapter, get_provider_capabilities
from src.models.activity import Activity
from src.models.hosting import Deployment, HostedProject
from src.models.project import Project
from src.schema.hosting_schema import (
    DeploymentSummarySchema,
    HostedProjectImportRequest,
    HostedProjectSchema,
    HostedProjectUpdateRequest,
    ProviderCapabilitiesSchema,
)
from src.services.hosting_connection_service import (
    get_connection_or_404,
    get_hosting_transport_override,
    resolve_connection_token,
)


def get_hosted_project_or_404(db: Session, project_id: int) -> HostedProject:
    row = db.get(HostedProject, project_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Hosted project {project_id} not found.")
    return row


def upsert_deployments(
    db: Session,
    hosted_project: HostedProject,
    remote_items: List[RemoteDeploymentInfo],
) -> List[Deployment]:
    """Insert or update deployment rows without creating duplicates on repeated sync."""
    existing_by_provider_id = {
        d.provider_deployment_id: d
        for d in db.scalars(
            select(Deployment).where(Deployment.hosted_project_id == hosted_project.id)
        ).all()
    }
    now = datetime.now(timezone.utc)
    touched: List[Deployment] = []
    for item in remote_items:
        row = existing_by_provider_id.get(item.provider_deployment_id)
        if row is None:
            row = Deployment(
                hosted_project_id=hosted_project.id,
                provider_deployment_id=item.provider_deployment_id,
                branch=item.branch,
                commit_reference=item.commit_reference,
                environment=item.environment,
                deployment_status=item.deployment_status,
                provider_status=item.provider_status,
                deployment_url=item.deployment_url,
                trigger_type=item.trigger_type,
                started_at=item.started_at,
                completed_at=item.completed_at,
                last_synced_at=now,
            )
            db.add(row)
            existing_by_provider_id[item.provider_deployment_id] = row
        else:
            row.branch = item.branch or row.branch
            row.commit_reference = item.commit_reference or row.commit_reference
            row.environment = item.environment
            row.deployment_status = item.deployment_status
            row.provider_status = item.provider_status
            row.deployment_url = item.deployment_url or row.deployment_url
            row.started_at = item.started_at or row.started_at
            row.completed_at = item.completed_at or row.completed_at
            row.last_synced_at = now
        touched.append(row)
    db.flush()
    return touched


def to_project_schema(db: Session, row: HostedProject) -> HostedProjectSchema:
    conn = row.hosting_connection
    provider = conn.provider if conn else None
    local_proj = db.get(Project, row.local_project_id) if row.local_project_id else None
    latest = db.scalar(
        select(Deployment)
        .where(Deployment.hosted_project_id == row.id)
        .order_by(desc(Deployment.started_at), desc(Deployment.created_at), desc(Deployment.id))
        .limit(1)
    )
    latest_schema = (
        DeploymentSummarySchema(
            id=latest.id,
            hosted_project_id=latest.hosted_project_id,
            hosted_project_name=row.name,
            provider=provider,
            provider_deployment_id=latest.provider_deployment_id,
            branch=latest.branch,
            commit_reference=latest.commit_reference,
            environment=latest.environment,
            deployment_status=latest.deployment_status,
            provider_status=latest.provider_status,
            deployment_url=latest.deployment_url,
            trigger_type=latest.trigger_type,
            started_at=latest.started_at,
            completed_at=latest.completed_at,
            last_synced_at=latest.last_synced_at,
            created_at=latest.created_at,
        )
        if latest
        else None
    )
    caps = (
        ProviderCapabilitiesSchema(**asdict(get_provider_capabilities(provider)))
        if provider
        else None
    )
    return HostedProjectSchema(
        id=row.id,
        hosting_connection_id=row.hosting_connection_id,
        connection_name=conn.name if conn else None,
        provider=provider,
        local_project_id=row.local_project_id,
        local_project_name=local_proj.name if local_proj else None,
        provider_project_id=row.provider_project_id,
        name=row.name,
        repository_url=row.repository_url,
        production_url=row.production_url,
        framework=row.framework,
        production_branch=row.production_branch,
        configuration_metadata=row.configuration_metadata or {},
        last_synced_at=row.last_synced_at,
        latest_deployment=latest_schema,
        capabilities=caps,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def list_hosted_projects(
    db: Session, *, provider: Optional[str] = None, search: Optional[str] = None
) -> List[HostedProjectSchema]:
    rows = db.scalars(select(HostedProject).order_by(asc(HostedProject.name))).all()
    q = (search or "").strip().lower()
    prov_filter = (provider or "").strip().lower()
    out: List[HostedProjectSchema] = []
    for row in rows:
        row_prov = (row.hosting_connection.provider if row.hosting_connection else "").lower()
        if prov_filter and row_prov != prov_filter:
            continue
        if q and q not in (row.name or "").lower() and q not in (row.production_url or "").lower() and q not in (row.repository_url or "").lower():
            continue
        out.append(to_project_schema(db, row))
    return out


def import_hosted_projects(
    db: Session, payload: HostedProjectImportRequest
) -> List[HostedProjectSchema]:
    conn = get_connection_or_404(db, payload.hosting_connection_id)
    if payload.local_project_id is not None and db.get(Project, payload.local_project_id) is None:
        raise HTTPException(
            status_code=404, detail=f"Local project {payload.local_project_id} not found."
        )

    token = resolve_connection_token(db, conn)
    adapter = get_hosting_adapter(conn.provider)
    transport = get_hosting_transport_override()

    imported: List[HostedProject] = []
    now = datetime.now(timezone.utc)

    for raw_pid in payload.provider_project_ids:
        try:
            remote_proj = adapter.get_project(
                token,
                raw_pid,
                account_metadata=conn.account_metadata or {},
                transport=transport,
            )
        except HostingProviderError as exc:
            raise HTTPException(
                status_code=exc.status_code,
                detail=redact_hosting_error(exc.message, token),
            ) from exc

        existing = db.scalar(
            select(HostedProject).where(
                HostedProject.hosting_connection_id == conn.id,
                HostedProject.provider_project_id == remote_proj.provider_project_id,
            )
        )
        if existing is None:
            existing = HostedProject(
                hosting_connection_id=conn.id,
                local_project_id=payload.local_project_id if len(payload.provider_project_ids) == 1 else None,
                provider_project_id=remote_proj.provider_project_id,
                name=remote_proj.name,
                repository_url=remote_proj.repository_url,
                production_url=remote_proj.production_url,
                framework=remote_proj.framework,
                production_branch=remote_proj.production_branch,
                configuration_metadata=remote_proj.configuration_metadata,
                last_synced_at=now,
            )
            db.add(existing)
            db.flush()
        else:
            existing.name = remote_proj.name
            existing.repository_url = remote_proj.repository_url
            existing.production_url = remote_proj.production_url
            existing.framework = remote_proj.framework
            existing.production_branch = remote_proj.production_branch
            existing.configuration_metadata = remote_proj.configuration_metadata
            existing.last_synced_at = now
            if payload.local_project_id is not None and len(payload.provider_project_ids) == 1:
                existing.local_project_id = payload.local_project_id

        # Initial deployment history sync (never triggers deployments automatically!)
        try:
            deploys = adapter.list_deployments(
                token,
                remote_proj.provider_project_id,
                account_metadata=conn.account_metadata or {},
                transport=transport,
            )
            upsert_deployments(db, existing, deploys)
        except HostingProviderError:
            pass

        db.add(
            Activity(
                entity_type="hosting_project",
                entity_id=existing.id,
                project_id=existing.local_project_id,
                action="hosting.project_imported",
                message=f"Imported hosted project '{existing.name}' ({conn.provider}).",
            )
        )
        imported.append(existing)

    conn.last_synced_at = now
    db.commit()
    for hp in imported:
        db.refresh(hp)
    return [to_project_schema(db, hp) for hp in imported]


def get_hosted_project(db: Session, project_id: int) -> HostedProjectSchema:
    return to_project_schema(db, get_hosted_project_or_404(db, project_id))


def update_hosted_project(
    db: Session, project_id: int, payload: HostedProjectUpdateRequest
) -> HostedProjectSchema:
    row = get_hosted_project_or_404(db, project_id)

    if payload.clear_local_project:
        row.local_project_id = None
    elif payload.local_project_id is not None:
        if db.get(Project, payload.local_project_id) is None:
            raise HTTPException(
                status_code=404, detail=f"Local project {payload.local_project_id} not found."
            )
        row.local_project_id = payload.local_project_id

    if payload.repository_url is not None:
        row.repository_url = payload.repository_url.strip() or None

    if payload.config_patch:
        if not payload.confirm_provider_update:
            raise HTTPException(
                status_code=409,
                detail="Updating remote hosting provider settings requires explicit confirmation (confirm_provider_update=true).",
            )
        conn = row.hosting_connection
        token = resolve_connection_token(db, conn)
        adapter = get_hosting_adapter(conn.provider)
        try:
            updated_remote = adapter.update_project_config(
                token,
                row.provider_project_id,
                payload.config_patch,
                account_metadata=conn.account_metadata or {},
                transport=get_hosting_transport_override(),
            )
            row.framework = updated_remote.framework
            row.production_branch = updated_remote.production_branch
            row.configuration_metadata = updated_remote.configuration_metadata
            row.last_synced_at = datetime.now(timezone.utc)
        except HostingProviderError as exc:
            raise HTTPException(
                status_code=exc.status_code,
                detail=redact_hosting_error(exc.message, token),
            ) from exc

    db.commit()
    db.refresh(row)
    return to_project_schema(db, row)


def sync_hosted_project(db: Session, project_id: int) -> HostedProjectSchema:
    row = get_hosted_project_or_404(db, project_id)
    conn = row.hosting_connection
    token = resolve_connection_token(db, conn)
    adapter = get_hosting_adapter(conn.provider)
    transport = get_hosting_transport_override()

    try:
        remote_proj = adapter.get_project(
            token,
            row.provider_project_id,
            account_metadata=conn.account_metadata or {},
            transport=transport,
        )
        remote_deploys = adapter.list_deployments(
            token,
            row.provider_project_id,
            account_metadata=conn.account_metadata or {},
            transport=transport,
        )
    except HostingProviderError as exc:
        safe_err = redact_hosting_error(exc.message, token)
        conn.connection_status = "expired" if exc.auth_expired else "error"
        conn.last_error = safe_err
        db.commit()
        raise HTTPException(status_code=exc.status_code, detail=safe_err) from exc

    now = datetime.now(timezone.utc)
    row.name = remote_proj.name
    row.repository_url = remote_proj.repository_url or row.repository_url
    row.production_url = remote_proj.production_url
    row.framework = remote_proj.framework
    row.production_branch = remote_proj.production_branch
    row.configuration_metadata = remote_proj.configuration_metadata
    row.last_synced_at = now
    conn.connection_status = "connected"
    conn.last_error = None
    conn.last_synced_at = now

    upsert_deployments(db, row, remote_deploys)
    db.commit()
    db.refresh(row)
    return to_project_schema(db, row)


def delete_hosted_project(db: Session, project_id: int) -> dict:
    row = get_hosted_project_or_404(db, project_id)
    name = row.name
    db.delete(row)
    db.add(
        Activity(
            entity_type="hosting_project",
            entity_id=project_id,
            action="hosting.project_unlinked",
            message=f"Removed hosted project association '{name}' (remote provider site untouched).",
        )
    )
    db.commit()
    return {"deleted": True, "id": project_id, "name": name}
