"""Honest release version detection & optional HTTPS manifest update checking."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from src.security.schemas import UpdateStatusResponse
from src.versioning.service import UpdateManager, parse_semver_key

MANUAL_UPGRADE_STEPS = [
    "1. Create a verified SQLite backup under Settings -> Backups before upgrading.",
    "2. Close the running DevStation desktop application cleanly.",
    "3. Run the newer signed/verified DevStation-Setup-<version>.exe Windows installer.",
    "4. Existing user data and paired devices under %USERPROFILE%\\.devstation are preserved and migrated automatically via Alembic.",
]


def _parse_semver(ver: str):
    return parse_semver_key(ver)


def check_for_updates(db: Optional[Session] = None) -> UpdateStatusResponse:
    """Delegate release check cleanly to centralized UpdateManager."""
    return UpdateManager.check_for_updates(db)
