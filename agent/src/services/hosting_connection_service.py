"""Service layer for hosting provider connections, DPAPI tokens, capabilities, and synchronization."""

from __future__ import annotations

import logging
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
from fastapi import HTTPException
from sqlalchemy import asc, func, select
from sqlalchemy.orm import Session

from src.integrations.hosting.base import (
    SUPPORTED_PROVIDERS,
    HostingProviderError,
    redact_hosting_error,
)
from src.integrations.hosting.registry import (
    get_hosting_adapter,
    get_provider_capabilities,
    list_provider_capabilities,
)
from src.models.activity import Activity
from src.models.hosting import HostedProject, HostingConnection
from src.schema.hosting_schema import (
    HostingConnectionCreateRequest,
    HostingConnectionSchema,
    HostingConnectionUpdateRequest,
    HostingSyncResponse,
    ProviderCapabilitiesSchema,
    RemoteProjectCandidateSchema,
)
from src.utils.secret_vault import delete_secret, resolve_secret, store_secret

logger = logging.getLogger("devstation.hosting")

# Test injection point for deterministic MockTransport runs (no real production API calls in unit tests).
_TRANSPORT_OVERRIDE: Optional[httpx.BaseTransport] = None


def set_hosting_transport_override(transport: Optional[httpx.BaseTransport]) -> None:
    global _TRANSPORT_OVERRIDE
    _TRANSPORT_OVERRIDE = transport


def get_hosting_transport_override() -> Optional[httpx.BaseTransport]:
    return _TRANSPORT_OVERRIDE


def _record_activity(db: Session, action: str, message: str, *, entity_id: Optional[int] = None, project_id: Optional[int] = None) -> None:
    db.add(
        Activity(
            entity_type="hosting",
            entity_id=entity_id,
            project_id=project_id,
            action=action,
            message=message,
        )
    )


def get_connection_or_404(db: Session, connection_id: int) -> HostingConnection:
    row = db.get(HostingConnection, connection_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Hosting connection {connection_id} not found.")
    return row


def resolve_connection_token(db: Session, row: HostingConnection) -> str:
    if not row.credential_reference:
        raise HTTPException(
            status_code=401,
            detail=f"Hosting connection '{row.name}' has no stored API token. Reconnect with a valid token.",
        )
    token = resolve_secret(db, row.credential_reference)
    if not token:
        raise HTTPException(
            status_code=401,
            detail=f"Unable to decrypt stored API token for '{row.name}'.",
        )
    return token


def to_connection_schema(db: Session, row: HostingConnection) -> HostingConnectionSchema:
    proj_count = db.scalar(
        select(func.count(HostedProject.id)).where(HostedProject.hosting_connection_id == row.id)
    ) or 0
    caps = ProviderCapabilitiesSchema(**asdict(get_provider_capabilities(row.provider)))
    return HostingConnectionSchema(
        id=row.id,
        provider=row.provider,
        name=row.name,
        account_id=row.account_id,
        account_name=row.account_name,
        account_metadata=row.account_metadata or {},
        has_token=bool(row.credential_reference),
        connection_status=row.connection_status,
        last_error=row.last_error,
        connected_at=row.connected_at,
        last_synced_at=row.last_synced_at,
        project_count=int(proj_count),
        capabilities=caps,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def get_supported_providers() -> List[ProviderCapabilitiesSchema]:
    return [ProviderCapabilitiesSchema(**item) for item in list_provider_capabilities()]


def list_connections(db: Session) -> List[HostingConnectionSchema]:
    rows = db.scalars(select(HostingConnection).order_by(asc(HostingConnection.name))).all()
    return [to_connection_schema(db, row) for row in rows]


def get_connection(db: Session, connection_id: int) -> HostingConnectionSchema:
    return to_connection_schema(db, get_connection_or_404(db, connection_id))


def create_connection(
    db: Session, payload: HostingConnectionCreateRequest
) -> HostingConnectionSchema:
    provider = payload.provider.strip().lower()
    if provider not in SUPPORTED_PROVIDERS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported hosting provider '{payload.provider}'. Supported: vercel, netlify, github_pages.",
        )

    dup = db.scalar(select(HostingConnection).where(HostingConnection.name == payload.name.strip()))
    if dup is not None:
        raise HTTPException(
            status_code=409,
            detail=f"A hosting connection named '{payload.name.strip()}' already exists.",
        )

    meta: Dict[str, Any] = {}
    if payload.team_id and payload.team_id.strip():
        meta["team_id"] = payload.team_id.strip()

    account_id: Optional[str] = None
    account_name: Optional[str] = None
    conn_status = "disconnected"
    connected_at: Optional[datetime] = None

    if payload.verify_on_create:
        adapter = get_hosting_adapter(provider)
        try:
            acct = adapter.authenticate(
                payload.api_token.strip(),
                account_metadata=meta,
                transport=_TRANSPORT_OVERRIDE,
            )
            account_id = acct.account_id
            account_name = acct.account_name
            meta = acct.account_metadata
            conn_status = "connected"
            connected_at = datetime.now(timezone.utc)
        except HostingProviderError as exc:
            raise HTTPException(
                status_code=exc.status_code,
                detail=redact_hosting_error(exc.message, payload.api_token),
            ) from exc

    cred_ref = store_secret(db, payload.api_token.strip())
    row = HostingConnection(
        provider=provider,
        name=payload.name.strip(),
        account_id=account_id,
        account_name=account_name,
        account_metadata=meta,
        credential_reference=cred_ref,
        connection_status=conn_status,
        connected_at=connected_at,
    )
    db.add(row)
    db.flush()
    _record_activity(
        db,
        "hosting.connection_created",
        f"Added {provider} hosting connection '{row.name}'.",
        entity_id=row.id,
    )
    db.commit()
    db.refresh(row)
    logger.info("Created %s hosting connection id=%s name=%s", provider, row.id, row.name)
    return to_connection_schema(db, row)


def update_connection(
    db: Session, connection_id: int, payload: HostingConnectionUpdateRequest
) -> HostingConnectionSchema:
    row = get_connection_or_404(db, connection_id)

    if payload.name is not None and payload.name.strip() != row.name:
        dup = db.scalar(
            select(HostingConnection).where(
                HostingConnection.name == payload.name.strip(),
                HostingConnection.id != connection_id,
            )
        )
        if dup is not None:
            raise HTTPException(
                status_code=409,
                detail=f"A hosting connection named '{payload.name.strip()}' already exists.",
            )
        row.name = payload.name.strip()

    meta = dict(row.account_metadata or {})
    if payload.team_id is not None:
        if payload.team_id.strip():
            meta["team_id"] = payload.team_id.strip()
        else:
            meta.pop("team_id", None)
    row.account_metadata = meta

    if payload.api_token:
        row.credential_reference = store_secret(
            db, payload.api_token.strip(), existing_ref=row.credential_reference
        )
        row.last_error = None

    if payload.action == "disconnect":
        row.connection_status = "disconnected"
        _record_activity(
            db,
            "hosting.connection_disconnected",
            f"Disconnected hosting connection '{row.name}'.",
            entity_id=row.id,
        )
    elif payload.action == "reconnect" or payload.api_token:
        db.commit()
        return test_connection(db, row.id)

    db.commit()
    db.refresh(row)
    return to_connection_schema(db, row)


def delete_connection(db: Session, connection_id: int) -> dict:
    row = get_connection_or_404(db, connection_id)
    if row.credential_reference:
        delete_secret(db, row.credential_reference)
    name = row.name
    db.delete(row)
    _record_activity(
        db,
        "hosting.connection_deleted",
        f"Removed hosting connection '{name}' from DevStation (remote projects untouched).",
        entity_id=connection_id,
    )
    db.commit()
    return {"deleted": True, "id": connection_id, "name": name}


def test_connection(db: Session, connection_id: int) -> HostingConnectionSchema:
    row = get_connection_or_404(db, connection_id)
    token = resolve_connection_token(db, row)
    adapter = get_hosting_adapter(row.provider)
    try:
        acct = adapter.authenticate(
            token,
            account_metadata=row.account_metadata or {},
            transport=_TRANSPORT_OVERRIDE,
        )
    except HostingProviderError as exc:
        safe_err = redact_hosting_error(exc.message, token)
        row.connection_status = "expired" if exc.auth_expired else "error"
        row.last_error = safe_err
        db.commit()
        db.refresh(row)
        raise HTTPException(status_code=exc.status_code, detail=safe_err) from exc

    row.account_id = acct.account_id
    row.account_name = acct.account_name
    row.account_metadata = acct.account_metadata
    row.connection_status = "connected"
    row.last_error = None
    row.connected_at = row.connected_at or datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)
    return to_connection_schema(db, row)


def sync_connection(db: Session, connection_id: int) -> HostingSyncResponse:
    row = get_connection_or_404(db, connection_id)
    token = resolve_connection_token(db, row)
    adapter = get_hosting_adapter(row.provider)
    try:
        remote_list = adapter.list_projects(
            token,
            account_metadata=row.account_metadata or {},
            transport=_TRANSPORT_OVERRIDE,
        )
    except HostingProviderError as exc:
        safe_err = redact_hosting_error(exc.message, token)
        row.connection_status = "expired" if exc.auth_expired else "error"
        row.last_error = safe_err
        db.commit()
        raise HTTPException(status_code=exc.status_code, detail=safe_err) from exc

    existing_map = {
        hp.provider_project_id: hp
        for hp in db.scalars(
            select(HostedProject).where(HostedProject.hosting_connection_id == row.id)
        ).all()
    }
    now = datetime.now(timezone.utc)
    updated_count = 0
    candidates: List[RemoteProjectCandidateSchema] = []

    for rp in remote_list:
        already = rp.provider_project_id in existing_map
        if already:
            hp = existing_map[rp.provider_project_id]
            hp.name = rp.name
            hp.repository_url = rp.repository_url
            hp.production_url = rp.production_url
            hp.framework = rp.framework
            hp.production_branch = rp.production_branch
            hp.configuration_metadata = rp.configuration_metadata
            hp.last_synced_at = now
            updated_count += 1
        candidates.append(
            RemoteProjectCandidateSchema(
                provider_project_id=rp.provider_project_id,
                name=rp.name,
                repository_url=rp.repository_url,
                production_url=rp.production_url,
                framework=rp.framework,
                production_branch=rp.production_branch,
                configuration_metadata=rp.configuration_metadata,
                already_imported=already,
            )
        )

    row.connection_status = "connected"
    row.last_error = None
    row.last_synced_at = now
    _record_activity(
        db,
        "hosting.connection_synced",
        f"Synchronized {len(remote_list)} remote project(s) from '{row.name}'.",
        entity_id=row.id,
    )
    db.commit()
    db.refresh(row)
    return HostingSyncResponse(
        connection=to_connection_schema(db, row),
        remote_projects_found=len(candidates),
        updated_local_projects=updated_count,
        remote_projects=candidates,
    )
