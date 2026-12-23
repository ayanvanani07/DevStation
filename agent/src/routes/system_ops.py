"""System maintenance routes: backups, integrity, diagnostics, platform intelligence, compatibility & updates."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from database.connection import get_db
from src.security.schemas import (
    BackupCreateRequest,
    BackupRestoreRequest,
    BackupRestoreResponse,
    BackupVerifyResponse,
    DatabaseIntegrityResponse,
    DiagnosticsResponse,
    SystemBackupSchema,
    UpdateStatusResponse,
)
from src.services import backup_service, diagnostics_service, update_service
from src.system.schemas import (
    AdapterListResponse,
    CapabilityMatrixResponse,
    CompatibilityHandshakeResponse,
    PlatformIntelligenceResponse,
    ReleaseChannelPreferenceSchema,
    ReleaseChannelUpdateRequest,
    ReleaseNoteEntrySchema,
    SystemVersionOverviewResponse,
)
from src.system.service import inspect_system_intelligence
from src.versioning.service import (
    AgentCompatibilityService,
    BuildMetadataService,
    DatabaseMigrationSafetyService,
    ReleaseChannelService,
    ReleaseNotesService,
    VersionService,
)

router = APIRouter(prefix="/system", tags=["system-ops"])


def _caller_is_desktop(request: Request) -> bool:
    principal = getattr(getattr(request, "state", None), "principal", None)
    if principal is None:
        return True
    return bool(getattr(principal, "is_desktop", True))


@router.get("/backups", response_model=List[SystemBackupSchema])
def list_backups(db: Session = Depends(get_db)) -> List[SystemBackupSchema]:
    return backup_service.list_backups(db)


@router.post("/backups", response_model=SystemBackupSchema, status_code=201)
def create_backup(
    payload: BackupCreateRequest,
    db: Session = Depends(get_db),
) -> SystemBackupSchema:
    return backup_service.create_backup(db, payload)


@router.get("/backups/{backup_id}/verify", response_model=BackupVerifyResponse)
def verify_backup(
    backup_id: int,
    db: Session = Depends(get_db),
) -> BackupVerifyResponse:
    return backup_service.verify_backup(db, backup_id)


@router.post("/backups/{backup_id}/restore", response_model=BackupRestoreResponse)
def restore_backup(
    backup_id: int,
    payload: BackupRestoreRequest,
    db: Session = Depends(get_db),
) -> BackupRestoreResponse:
    return backup_service.restore_backup(db, backup_id, payload)


@router.get("/integrity", response_model=DatabaseIntegrityResponse)
def get_database_integrity(db: Session = Depends(get_db)) -> DatabaseIntegrityResponse:
    return backup_service.get_database_integrity(db)


@router.get("/diagnostics", response_model=DiagnosticsResponse)
def get_diagnostics(db: Session = Depends(get_db)) -> DiagnosticsResponse:
    return diagnostics_service.collect_diagnostics(db)


@router.get("/platform", response_model=PlatformIntelligenceResponse)
def get_system_platform(
    request: Request,
    db: Session = Depends(get_db),
) -> PlatformIntelligenceResponse:
    snap = inspect_system_intelligence(db, is_desktop_client=_caller_is_desktop(request), persist=True)
    return PlatformIntelligenceResponse(**snap)


@router.get("/adapters", response_model=AdapterListResponse)
def get_system_adapters(
    request: Request,
    db: Session = Depends(get_db),
) -> AdapterListResponse:
    snap = inspect_system_intelligence(db, is_desktop_client=_caller_is_desktop(request), persist=False)
    return AdapterListResponse(active_adapter_id=snap["active_adapter_id"], adapters=snap["adapters"])


@router.get("/capabilities", response_model=CapabilityMatrixResponse)
def get_system_capabilities(
    request: Request,
    state: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> CapabilityMatrixResponse:
    is_desktop = _caller_is_desktop(request)
    snap = inspect_system_intelligence(db, is_desktop_client=is_desktop, persist=True)
    items = snap["capabilities"]
    if state:
        items = [c for c in items if c["state"] == state.strip().lower()]
    if category:
        items = [c for c in items if c["category"] == category.strip().lower()]
    return CapabilityMatrixResponse(
        active_adapter_id=snap["active_adapter_id"],
        platform_family=snap["platform"]["platform_family"],
        client_context="desktop" if is_desktop else "paired_web",
        total=len(items),
        available=sum(1 for c in items if c["available"]),
        degraded=sum(1 for c in items if c["degraded"]),
        by_state=snap["summary"]["by_state"],
        capabilities=items,
        inspected_at=snap["inspected_at"],
    )


@router.get("/version", response_model=SystemVersionOverviewResponse)
def get_system_version_overview(db: Session = Depends(get_db)) -> SystemVersionOverviewResponse:
    pref = ReleaseChannelService.get_or_create_preference(db)
    return SystemVersionOverviewResponse(
        manifest=VersionService.get_manifest(),
        build=BuildMetadataService.get_build_metadata(),
        migration_safety=DatabaseMigrationSafetyService.evaluate(db),
        channel_preference=ReleaseChannelPreferenceSchema(
            channel=pref.channel,
            auto_check_enabled=pref.auto_check_enabled,
            allow_prerelease=pref.allow_prerelease,
            require_signature=pref.require_signature,
            last_checked_at=pref.last_checked_at.isoformat() if pref.last_checked_at else None,
            last_known_version=pref.last_known_version,
        ),
    )


@router.get("/compatibility", response_model=CompatibilityHandshakeResponse)
def check_system_compatibility(
    client_version: Optional[str] = Query(default=None),
    client_type: str = Query(default="desktop"),
    client_platform: Optional[str] = Query(default=None),
    expected_api_version: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> CompatibilityHandshakeResponse:
    payload = AgentCompatibilityService.evaluate_handshake(
        db,
        client_version=client_version,
        client_type=client_type,
        client_platform=client_platform,
        expected_api_version=expected_api_version,
    )
    return CompatibilityHandshakeResponse(**payload)


@router.get("/updates", response_model=UpdateStatusResponse)
def check_updates(db: Session = Depends(get_db)) -> UpdateStatusResponse:
    return update_service.check_for_updates(db)


@router.get("/updates/preferences", response_model=ReleaseChannelPreferenceSchema)
def get_update_preferences(db: Session = Depends(get_db)) -> ReleaseChannelPreferenceSchema:
    pref = ReleaseChannelService.get_or_create_preference(db)
    return ReleaseChannelPreferenceSchema(
        channel=pref.channel,
        auto_check_enabled=pref.auto_check_enabled,
        allow_prerelease=pref.allow_prerelease,
        require_signature=pref.require_signature,
        last_checked_at=pref.last_checked_at.isoformat() if pref.last_checked_at else None,
        last_known_version=pref.last_known_version,
    )


@router.put("/updates/channel", response_model=ReleaseChannelPreferenceSchema)
def update_release_channel(
    payload: ReleaseChannelUpdateRequest,
    db: Session = Depends(get_db),
) -> ReleaseChannelPreferenceSchema:
    pref = ReleaseChannelService.update_preference(
        db,
        channel=payload.channel,
        auto_check_enabled=payload.auto_check_enabled,
        allow_prerelease=payload.allow_prerelease,
        require_signature=payload.require_signature,
    )
    return ReleaseChannelPreferenceSchema(
        channel=pref.channel,
        auto_check_enabled=pref.auto_check_enabled,
        allow_prerelease=pref.allow_prerelease,
        require_signature=pref.require_signature,
        last_checked_at=pref.last_checked_at.isoformat() if pref.last_checked_at else None,
        last_known_version=pref.last_known_version,
    )


@router.get("/release-notes", response_model=List[ReleaseNoteEntrySchema])
def list_release_notes(db: Session = Depends(get_db)) -> List[ReleaseNoteEntrySchema]:
    return [ReleaseNoteEntrySchema(**row) for row in ReleaseNotesService.list_entries(db)]
