"""Service layer for deployment triggering, history, status refresh, cancellation, logs, and env vars."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy import asc, desc, select
from sqlalchemy.orm import Session

from src.integrations.hosting.base import HostingProviderError, redact_hosting_error
from src.integrations.hosting.registry import get_hosting_adapter, get_provider_capabilities
from src.models.activity import Activity
from src.models.hosting import (
    Deployment,
    DeploymentLogReference,
    EnvironmentVariableReference,
    HostedProject,
)
from src.schema.hosting_schema import (
    CancelDeploymentRequest,
    DeploymentDetailSchema,
    DeploymentLogsResponse,
    DeploymentSummarySchema,
    HostedEnvVarCreateRequest,
    HostedEnvVarSchema,
    HostedEnvVarUpdateRequest,
    ProviderCapabilitiesSchema,
    TriggerDeploymentRequest,
)
from src.services.hosting_connection_service import (
    get_hosting_transport_override,
    resolve_connection_token,
)
from src.services.hosting_project_service import get_hosted_project_or_404, upsert_deployments


def _get_deployment_or_404(db: Session, deployment_id: int) -> Deployment:
    row = db.get(Deployment, deployment_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Deployment {deployment_id} not found.")
    return row


def _to_deployment_summary(d: Deployment) -> DeploymentSummarySchema:
    hp = d.hosted_project
    provider = hp.hosting_connection.provider if hp and hp.hosting_connection else None
    return DeploymentSummarySchema(
        id=d.id,
        hosted_project_id=d.hosted_project_id,
        hosted_project_name=hp.name if hp else None,
        provider=provider,
        provider_deployment_id=d.provider_deployment_id,
        branch=d.branch,
        commit_reference=d.commit_reference,
        environment=d.environment,
        deployment_status=d.deployment_status,
        provider_status=d.provider_status,
        deployment_url=d.deployment_url,
        trigger_type=d.trigger_type,
        started_at=d.started_at,
        completed_at=d.completed_at,
        last_synced_at=d.last_synced_at,
        created_at=d.created_at,
    )


def list_deployments(
    db: Session,
    *,
    provider: Optional[str] = None,
    project_id: Optional[int] = None,
    environment: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 100,
) -> List[DeploymentSummarySchema]:
    stmt = select(Deployment).order_by(
        desc(Deployment.started_at), desc(Deployment.created_at), desc(Deployment.id)
    )
    if project_id is not None:
        stmt = stmt.where(Deployment.hosted_project_id == project_id)
    if environment and environment.strip():
        stmt = stmt.where(Deployment.environment == environment.strip().lower())
    if status and status.strip():
        stmt = stmt.where(Deployment.deployment_status == status.strip())

    rows = db.scalars(stmt.limit(max(1, min(300, limit)))).all()
    q = (search or "").strip().lower()
    prov_filter = (provider or "").strip().lower()

    out: List[DeploymentSummarySchema] = []
    for d in rows:
        summary = _to_deployment_summary(d)
        if prov_filter and (summary.provider or "").lower() != prov_filter:
            continue
        if q and q not in (
            f"{summary.hosted_project_name or ''} {summary.provider_deployment_id} "
            f"{summary.branch or ''} {summary.commit_reference or ''} {summary.deployment_url or ''}"
        ).lower():
            continue
        out.append(summary)
    return out


def get_deployment_detail(db: Session, deployment_id: int) -> DeploymentDetailSchema:
    d = _get_deployment_or_404(db, deployment_id)
    summary = _to_deployment_summary(d)
    caps = (
        ProviderCapabilitiesSchema(**asdict(get_provider_capabilities(summary.provider)))
        if summary.provider
        else None
    )
    log_ref = db.scalar(
        select(DeploymentLogReference)
        .where(DeploymentLogReference.deployment_id == d.id)
        .order_by(desc(DeploymentLogReference.id))
        .limit(1)
    )
    return DeploymentDetailSchema(
        **summary.model_dump(),
        capabilities=caps,
        log_summary=log_ref.log_summary if log_ref else None,
        last_logs_fetched_at=log_ref.last_fetched_at if log_ref else None,
    )


def trigger_deployment(
    db: Session, project_id: int, payload: TriggerDeploymentRequest
) -> DeploymentDetailSchema:
    if not payload.confirm_deploy:
        raise HTTPException(
            status_code=409,
            detail="Triggering a hosting deployment requires explicit confirmation (confirm_deploy=true).",
        )

    hp = get_hosted_project_or_404(db, project_id)
    conn = hp.hosting_connection
    adapter = get_hosting_adapter(conn.provider)
    if not adapter.capabilities.can_trigger_deployment:
        raise HTTPException(
            status_code=501,
            detail=f"{adapter.capabilities.display_name} does not support API-triggered deployments.",
        )

    token = resolve_connection_token(db, conn)
    try:
        remote_deploy = adapter.trigger_deployment(
            token,
            hp.provider_project_id,
            project_name=hp.name,
            branch=payload.branch or hp.production_branch,
            environment=payload.environment,
            project_metadata=hp.configuration_metadata or {},
            account_metadata=conn.account_metadata or {},
            transport=get_hosting_transport_override(),
        )
    except HostingProviderError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=redact_hosting_error(exc.message, token),
        ) from exc

    rows = upsert_deployments(db, hp, [remote_deploy])
    created = rows[0]
    if remote_deploy.log_endpoint:
        db.add(
            DeploymentLogReference(
                deployment_id=created.id,
                provider_log_endpoint=remote_deploy.log_endpoint,
            )
        )
    db.add(
        Activity(
            entity_type="deployment",
            entity_id=created.id,
            project_id=hp.local_project_id,
            action="hosting.deployment_triggered",
            message=(
                f"Triggered {payload.environment} deployment on {conn.provider} "
                f"for '{hp.name}' (branch={created.branch or 'default'})."
            ),
        )
    )
    db.commit()
    db.refresh(created)
    return get_deployment_detail(db, created.id)


def refresh_deployment(db: Session, deployment_id: int) -> DeploymentDetailSchema:
    d = _get_deployment_or_404(db, deployment_id)
    hp = d.hosted_project
    conn = hp.hosting_connection
    token = resolve_connection_token(db, conn)
    adapter = get_hosting_adapter(conn.provider)

    try:
        remote_deploy = adapter.get_deployment(
            token,
            hp.provider_project_id,
            d.provider_deployment_id,
            account_metadata=conn.account_metadata or {},
            transport=get_hosting_transport_override(),
        )
    except HostingProviderError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=redact_hosting_error(exc.message, token),
        ) from exc

    upsert_deployments(db, hp, [remote_deploy])
    db.commit()
    db.refresh(d)
    return get_deployment_detail(db, d.id)


def cancel_deployment(
    db: Session, deployment_id: int, payload: CancelDeploymentRequest
) -> DeploymentDetailSchema:
    if not payload.confirm_cancel:
        raise HTTPException(
            status_code=409,
            detail="Cancelling a deployment requires explicit confirmation (confirm_cancel=true).",
        )

    d = _get_deployment_or_404(db, deployment_id)
    hp = d.hosted_project
    conn = hp.hosting_connection
    adapter = get_hosting_adapter(conn.provider)
    if not adapter.capabilities.can_cancel_deployment:
        raise HTTPException(
            status_code=501,
            detail=f"{adapter.capabilities.display_name} does not support cancelling deployments via API.",
        )

    token = resolve_connection_token(db, conn)
    try:
        remote_deploy = adapter.cancel_deployment(
            token,
            hp.provider_project_id,
            d.provider_deployment_id,
            account_metadata=conn.account_metadata or {},
            transport=get_hosting_transport_override(),
        )
    except HostingProviderError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=redact_hosting_error(exc.message, token),
        ) from exc

    upsert_deployments(db, hp, [remote_deploy])
    db.add(
        Activity(
            entity_type="deployment",
            entity_id=d.id,
            project_id=hp.local_project_id,
            action="hosting.deployment_canceled",
            message=f"Canceled deployment {d.provider_deployment_id} on {conn.provider}.",
        )
    )
    db.commit()
    db.refresh(d)
    return get_deployment_detail(db, d.id)


def get_deployment_logs(db: Session, deployment_id: int) -> DeploymentLogsResponse:
    d = _get_deployment_or_404(db, deployment_id)
    hp = d.hosted_project
    conn = hp.hosting_connection
    adapter = get_hosting_adapter(conn.provider)
    if not adapter.capabilities.can_view_logs:
        raise HTTPException(
            status_code=501,
            detail=f"{adapter.capabilities.display_name} does not expose build log streams through this REST API.",
        )

    token = resolve_connection_token(db, conn)
    try:
        lines = adapter.get_deployment_logs(
            token,
            hp.provider_project_id,
            d.provider_deployment_id,
            account_metadata=conn.account_metadata or {},
            transport=get_hosting_transport_override(),
        )
    except HostingProviderError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=redact_hosting_error(exc.message, token),
        ) from exc

    now = datetime.now(timezone.utc)
    joined_summary = "\n".join(lines)[:8000]
    ref = db.scalar(
        select(DeploymentLogReference).where(DeploymentLogReference.deployment_id == d.id)
    )
    if ref is None:
        ref = DeploymentLogReference(
            deployment_id=d.id,
            log_summary=joined_summary,
            last_fetched_at=now,
        )
        db.add(ref)
    else:
        ref.log_summary = joined_summary
        ref.last_fetched_at = now
    db.commit()

    return DeploymentLogsResponse(
        deployment_id=d.id,
        provider=conn.provider,
        lines=lines,
        fetched_at=now,
    )


# ---------------------------------------------------------------------------
# Provider Environment Variables (references only — never persist secret values)
# ---------------------------------------------------------------------------


def list_env_vars(db: Session, project_id: int) -> List[HostedEnvVarSchema]:
    hp = get_hosted_project_or_404(db, project_id)
    conn = hp.hosting_connection
    adapter = get_hosting_adapter(conn.provider)
    if not adapter.capabilities.can_manage_env_vars:
        raise HTTPException(
            status_code=501,
            detail=f"{adapter.capabilities.display_name} does not support hosting environment variables.",
        )

    token = resolve_connection_token(db, conn)
    try:
        remote_vars = adapter.list_env_vars(
            token,
            hp.provider_project_id,
            account_metadata=conn.account_metadata or {},
            transport=get_hosting_transport_override(),
        )
    except HostingProviderError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=redact_hosting_error(exc.message, token),
        ) from exc

    existing = {
        (ev.variable_name, ev.environment): ev
        for ev in db.scalars(
            select(EnvironmentVariableReference).where(
                EnvironmentVariableReference.hosted_project_id == hp.id
            )
        ).all()
    }
    remote_keys = set()
    out: List[HostedEnvVarSchema] = []
    for rv in remote_vars:
        key_tuple = (rv.variable_name, rv.environment)
        remote_keys.add(key_tuple)
        ref = existing.get(key_tuple)
        if ref is None:
            ref = EnvironmentVariableReference(
                hosted_project_id=hp.id,
                provider_variable_id=rv.provider_variable_id,
                variable_name=rv.variable_name,
                environment=rv.environment,
                is_secret=rv.is_secret,
            )
            db.add(ref)
            db.flush()
        else:
            ref.provider_variable_id = rv.provider_variable_id or ref.provider_variable_id
            ref.is_secret = rv.is_secret

        out.append(
            HostedEnvVarSchema(
                id=ref.id,
                hosted_project_id=hp.id,
                provider_variable_id=ref.provider_variable_id,
                variable_name=ref.variable_name,
                environment=ref.environment,
                is_secret=ref.is_secret,
                masked_value="••••••••" if rv.is_secret else rv.masked_value,
            )
        )

    for key_tuple, old_ref in existing.items():
        if key_tuple not in remote_keys:
            db.delete(old_ref)

    db.commit()
    return sorted(out, key=lambda x: (x.environment, x.variable_name))


def create_env_var(
    db: Session, project_id: int, payload: HostedEnvVarCreateRequest
) -> HostedEnvVarSchema:
    hp = get_hosted_project_or_404(db, project_id)
    conn = hp.hosting_connection
    adapter = get_hosting_adapter(conn.provider)
    if not adapter.capabilities.can_manage_env_vars:
        raise HTTPException(
            status_code=501,
            detail=f"{adapter.capabilities.display_name} does not support hosting environment variables.",
        )

    token = resolve_connection_token(db, conn)
    try:
        rv = adapter.create_env_var(
            token,
            hp.provider_project_id,
            key=payload.variable_name.strip(),
            value=payload.value,
            environment=payload.environment,
            is_secret=payload.is_secret,
            account_metadata=conn.account_metadata or {},
            transport=get_hosting_transport_override(),
        )
    except HostingProviderError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=redact_hosting_error(exc.message, token),
        ) from exc

    ref = EnvironmentVariableReference(
        hosted_project_id=hp.id,
        provider_variable_id=rv.provider_variable_id,
        variable_name=rv.variable_name,
        environment=rv.environment,
        is_secret=payload.is_secret,
    )
    db.add(ref)
    db.commit()
    db.refresh(ref)
    return HostedEnvVarSchema(
        id=ref.id,
        hosted_project_id=hp.id,
        provider_variable_id=ref.provider_variable_id,
        variable_name=ref.variable_name,
        environment=ref.environment,
        is_secret=ref.is_secret,
        masked_value="••••••••" if ref.is_secret else rv.masked_value,
    )


def update_env_var(
    db: Session, variable_id: int, payload: HostedEnvVarUpdateRequest
) -> HostedEnvVarSchema:
    if payload.value is not None and not payload.confirm_replace:
        raise HTTPException(
            status_code=409,
            detail="Replacing an existing environment variable value requires explicit confirmation (confirm_replace=true).",
        )

    ref = db.get(EnvironmentVariableReference, variable_id)
    if ref is None:
        raise HTTPException(status_code=404, detail=f"Environment variable {variable_id} not found.")

    hp = get_hosted_project_or_404(db, ref.hosted_project_id)
    conn = hp.hosting_connection
    adapter = get_hosting_adapter(conn.provider)
    token = resolve_connection_token(db, conn)

    target_name = payload.variable_name.strip() if payload.variable_name else ref.variable_name
    target_env = payload.environment or ref.environment
    remote_id = ref.provider_variable_id or ref.variable_name

    try:
        rv = adapter.update_env_var(
            token,
            hp.provider_project_id,
            remote_id,
            key=target_name,
            value=payload.value,
            environment=target_env,
            is_secret=payload.is_secret,
            account_metadata=conn.account_metadata or {},
            transport=get_hosting_transport_override(),
        )
    except HostingProviderError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=redact_hosting_error(exc.message, token),
        ) from exc

    ref.variable_name = target_name
    ref.environment = target_env
    if payload.is_secret is not None:
        ref.is_secret = payload.is_secret
    db.commit()
    db.refresh(ref)
    return HostedEnvVarSchema(
        id=ref.id,
        hosted_project_id=hp.id,
        provider_variable_id=ref.provider_variable_id,
        variable_name=ref.variable_name,
        environment=ref.environment,
        is_secret=ref.is_secret,
        masked_value="••••••••" if ref.is_secret else rv.masked_value,
    )


def delete_env_var(db: Session, variable_id: int) -> dict:
    ref = db.get(EnvironmentVariableReference, variable_id)
    if ref is None:
        raise HTTPException(status_code=404, detail=f"Environment variable {variable_id} not found.")

    hp = get_hosted_project_or_404(db, ref.hosted_project_id)
    conn = hp.hosting_connection
    adapter = get_hosting_adapter(conn.provider)
    token = resolve_connection_token(db, conn)
    remote_id = ref.provider_variable_id or ref.variable_name

    try:
        adapter.delete_env_var(
            token,
            hp.provider_project_id,
            remote_id,
            account_metadata=conn.account_metadata or {},
            transport=get_hosting_transport_override(),
        )
    except HostingProviderError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=redact_hosting_error(exc.message, token),
        ) from exc

    name = ref.variable_name
    db.delete(ref)
    db.commit()
    return {"deleted": True, "id": variable_id, "variable_name": name}
