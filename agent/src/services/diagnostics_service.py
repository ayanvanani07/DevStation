"""Production diagnostics inspection with strict credential/token redaction."""

from __future__ import annotations

import platform
from pathlib import Path
from typing import List

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from config import settings
from database.connection import check_database_health
from src.core.logging import _SENSITIVE_PATTERN
from src.core.ws_events import ws_event_hub
from src.models.security import PairedDevice
from src.monitoring.event_registry import redact_text
from src.security.schemas import DiagnosticsResponse
from src.services.backup_service import get_database_integrity


def _read_redacted_log_tail(max_lines: int = 40) -> List[str]:
    log_file: Path = settings.resolved_log_dir / "agent.log"
    if not log_file.exists():
        return []
    try:
        raw_lines = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    tail = raw_lines[-max_lines:]
    cleaned: List[str] = []
    for line in tail:
        redacted = _SENSITIVE_PATTERN.sub(r"\1=[REDACTED]", line)
        redacted = redact_text(redacted)
        cleaned.append(redacted[:400])
    return cleaned


def collect_diagnostics(db: Session) -> DiagnosticsResponse:
    db_health = check_database_health()
    try:
        integrity = get_database_integrity(db)
        db_health["integrity"] = integrity.integrity_check
        db_health["schema_version"] = integrity.schema_version
        db_health["size_bytes"] = integrity.size_bytes
    except Exception:
        db_health["integrity"] = "unavailable"
        db_health["schema_version"] = settings.schema_version

    active_devices = db.execute(
        select(func.count(PairedDevice.id)).where(PairedDevice.status == "active")
    ).scalar_one()

    return DiagnosticsResponse(
        app_version=settings.app_version,
        agent_version=settings.app_version,
        api_version=settings.api_version,
        schema_version=str(db_health.get("schema_version") or settings.schema_version),
        environment=settings.env,
        host_binding=settings.host,
        port=settings.port,
        lan_enabled=settings.lan_enabled,
        auth_enforced=settings.require_auth,
        os_platform=platform.platform(),
        python_version=platform.python_version(),
        database=db_health,
        websocket_clients=ws_event_hub.active_count(),
        paired_devices_active=int(active_devices),
        recent_log_lines=_read_redacted_log_tail(40),
    )
