"""Pydantic schemas for Phase 14 Pairing, Auth, Scopes, Backups, Diagnostics, and Updates."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ScopeDefinitionSchema(BaseModel):
    scope: str
    label: str
    description: str
    risk_level: str


class PairingInitiateRequest(BaseModel):
    expires_in_seconds: Optional[int] = Field(default=None, ge=30, le=600)


class PairingInitiateResponse(BaseModel):
    challenge_id: str
    pairing_code: str
    expires_at: datetime
    expires_in_seconds: int


class PairingRequestPayload(BaseModel):
    pairing_code: str = Field(..., min_length=6, max_length=32)
    device_name: str = Field(..., min_length=1, max_length=120)
    device_id: str = Field(..., min_length=6, max_length=120)
    requested_scopes: List[str] = Field(default_factory=list)


class PairingRequestResponse(BaseModel):
    challenge_id: str
    claim_secret: str
    status: str
    expires_at: datetime
    requested_scopes: List[str]


class PairingChallengeSummarySchema(BaseModel):
    challenge_id: str
    status: str
    device_name: Optional[str] = None
    device_id: Optional[str] = None
    client_origin: Optional[str] = None
    user_agent: Optional[str] = None
    requested_scopes: List[str] = Field(default_factory=list)
    approved_scopes: Optional[List[str]] = None
    expires_at: datetime
    created_at: datetime


class PairingApproveRequest(BaseModel):
    approved_scopes: Optional[List[str]] = None


class PairingExchangeRequest(BaseModel):
    challenge_id: str = Field(..., min_length=4, max_length=80)
    claim_secret: str = Field(..., min_length=8, max_length=256)


class PairedDeviceSchema(BaseModel):
    id: int
    device_id: str
    device_name: str
    client_origin: Optional[str] = None
    user_agent: Optional[str] = None
    allowed_scopes: List[str]
    status: str
    paired_at: datetime
    last_active_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None


class TokenSessionResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    expires_at: str
    csrf_token: str
    device: PairedDeviceSchema


class AuthSessionInfoResponse(BaseModel):
    authenticated: bool
    kind: str
    device_id: str
    device_name: str
    is_desktop: bool
    client_context: str
    scopes: List[str]


class DeviceScopesUpdateRequest(BaseModel):
    allowed_scopes: List[str]


class NetworkSettingsResponse(BaseModel):
    bind_host: str
    port: int
    lan_enabled: bool
    require_auth: bool
    allowed_web_origins: List[str]
    agent_version: str
    tls_note: str


class NetworkSettingsUpdateRequest(BaseModel):
    lan_enabled: Optional[bool] = None
    require_auth: Optional[bool] = None
    allowed_web_origins: Optional[List[str]] = None


class SystemBackupSchema(BaseModel):
    id: int
    filename: str
    file_path: str
    sha256: str
    size_bytes: int
    schema_version: str
    app_version: str
    integrity_status: str
    notes: Optional[str] = None
    created_at: datetime


class BackupCreateRequest(BaseModel):
    notes: Optional[str] = Field(default=None, max_length=300)


class BackupVerifyResponse(BaseModel):
    filename: str
    valid: bool
    sha256_match: bool
    integrity_check: str
    message: str


class BackupRestoreRequest(BaseModel):
    confirm_restore: bool = False


class BackupRestoreResponse(BaseModel):
    restored_from: str
    recovery_backup_filename: str
    schema_version: str
    message: str


class DatabaseIntegrityResponse(BaseModel):
    ok: bool
    integrity_check: str
    database_path: str
    schema_version: str
    size_bytes: int


class DiagnosticsResponse(BaseModel):
    app_version: str
    agent_version: str
    api_version: str
    schema_version: str
    environment: str
    host_binding: str
    port: int
    lan_enabled: bool
    auth_enforced: bool
    os_platform: str
    python_version: str
    database: Dict[str, Any]
    websocket_clients: int
    paired_devices_active: int
    recent_log_lines: List[str] = Field(default_factory=list)


class UpdateStatusResponse(BaseModel):
    current_version: str
    api_version: str
    schema_version: str
    update_channel: str
    update_server_configured: bool
    update_available: bool
    latest_version: Optional[str] = None
    release_notes: Optional[str] = None
    message: str
    manual_upgrade_steps: List[str] = Field(default_factory=list)
    preferred_channel: str = "manual"
    platform_family: str = "windows"
    architecture: str = "x64"
    signature_status: str = "unconfigured"
    asset_name: Optional[str] = None
    download_url: Optional[str] = None
    sha256: Optional[str] = None
    migration_safe: bool = True
    checked_at: Optional[str] = None
