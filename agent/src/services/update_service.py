"""Honest release version detection & optional HTTPS manifest update checking."""

from __future__ import annotations

from typing import Tuple

import httpx
from fastapi import HTTPException

from config import settings
from src.security.schemas import UpdateStatusResponse

MANUAL_UPGRADE_STEPS = [
    "1. Create a verified SQLite backup under Settings -> Backups before upgrading.",
    "2. Close the running DevStation desktop application cleanly.",
    "3. Run the newer signed/verified DevStation-Setup-<version>.exe Windows installer.",
    "4. Existing user data and paired devices under %USERPROFILE%\\.devstation are preserved and migrated automatically via Alembic.",
]


def _parse_semver(ver: str) -> Tuple[int, int, int]:
    parts = [int(p) if p.isdigit() else 0 for p in (ver or "0.0.0").lstrip("v").split(".")[:3]]
    while len(parts) < 3:
        parts.append(0)
    return (parts[0], parts[1], parts[2])


def check_for_updates() -> UpdateStatusResponse:
    """Return local version state or query configured trusted HTTPS update manifest."""
    manifest_url = (settings.update_manifest_url or "").strip()
    if not manifest_url:
        return UpdateStatusResponse(
            current_version=settings.app_version,
            api_version=settings.api_version,
            schema_version=settings.schema_version,
            update_channel="manual",
            update_server_configured=False,
            update_available=False,
            latest_version=settings.app_version,
            release_notes="No external auto-update server is configured in this local-first build. Use the verified Windows installer upgrade procedure below.",
            message=f"Running DevStation v{settings.app_version} (manual release verification mode).",
            manual_upgrade_steps=MANUAL_UPGRADE_STEPS,
        )

    if not manifest_url.startswith("https://"):
        raise HTTPException(
            status_code=400,
            detail="Configured update manifest URL must use HTTPS to protect update integrity.",
        )

    try:
        resp = httpx.get(manifest_url, timeout=8.0, follow_redirects=False)
        resp.raise_for_status()
        data = resp.json()
        latest = str(data.get("version") or "").strip()
        notes = str(data.get("release_notes") or "").strip() or None
        is_newer = bool(latest and _parse_semver(latest) > _parse_semver(settings.app_version))
        return UpdateStatusResponse(
            current_version=settings.app_version,
            api_version=settings.api_version,
            schema_version=settings.schema_version,
            update_channel="manifest",
            update_server_configured=True,
            update_available=is_newer,
            latest_version=latest or settings.app_version,
            release_notes=notes,
            message=(
                f"Version {latest} is available. Follow verified upgrade steps to install."
                if is_newer
                else f"You are up to date (v{settings.app_version})."
            ),
            manual_upgrade_steps=MANUAL_UPGRADE_STEPS,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to query configured update manifest: {exc}") from exc
