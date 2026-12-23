"""FastAPI routes for Phase 14 capability scopes, paired devices, and network security posture."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from config import settings
from database.connection import get_db
from src.security import pairing_service
from src.security.auth_service import save_persisted_network_settings
from src.security.schemas import (
    DeviceScopesUpdateRequest,
    NetworkSettingsResponse,
    NetworkSettingsUpdateRequest,
    PairedDeviceSchema,
    ScopeDefinitionSchema,
)
from src.security.scopes import IMPLEMENTED_SCOPES

router = APIRouter(prefix="/security", tags=["security"])


@router.get("/scopes", response_model=List[ScopeDefinitionSchema])
def list_implemented_scopes() -> List[ScopeDefinitionSchema]:
    return [
        ScopeDefinitionSchema(
            scope=s.scope,
            label=s.label,
            description=s.description,
            risk_level=s.risk_level,
        )
        for s in IMPLEMENTED_SCOPES.values()
    ]


@router.get("/devices", response_model=List[PairedDeviceSchema])
def list_paired_devices(db: Session = Depends(get_db)) -> List[PairedDeviceSchema]:
    return pairing_service.list_paired_devices(db)


@router.put("/devices/{device_id}/scopes", response_model=PairedDeviceSchema)
def update_device_scopes(
    device_id: str,
    payload: DeviceScopesUpdateRequest,
    db: Session = Depends(get_db),
) -> PairedDeviceSchema:
    return pairing_service.update_paired_device_scopes(db, device_id, payload)


@router.post("/devices/{device_id}/revoke", response_model=PairedDeviceSchema)
def revoke_device(
    device_id: str,
    db: Session = Depends(get_db),
) -> PairedDeviceSchema:
    return pairing_service.revoke_paired_device(db, device_id)


@router.get("/network", response_model=NetworkSettingsResponse)
def get_network_settings() -> NetworkSettingsResponse:
    return NetworkSettingsResponse(
        bind_host=settings.host,
        port=settings.port,
        lan_enabled=settings.lan_enabled,
        require_auth=settings.require_auth,
        allowed_web_origins=settings.effective_cors_origins,
        agent_version=settings.app_version,
        tls_note=(
            "Loopback-only by default. LAN access requires explicit confirmation, strict origin allowlisting, "
            "and an external HTTPS reverse proxy for non-loopback browsers."
        ),
    )


@router.put("/network", response_model=NetworkSettingsResponse)
def update_network_settings(
    payload: NetworkSettingsUpdateRequest,
    db: Session = Depends(get_db),
) -> NetworkSettingsResponse:
    save_persisted_network_settings(
        db,
        lan_enabled=payload.lan_enabled,
        require_auth=payload.require_auth,
        allowed_web_origins=payload.allowed_web_origins,
    )
    return get_network_settings()
