"""Centralized version management, compatibility handshake, migration safety, and update integrity."""

from __future__ import annotations

import os
import platform
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi import HTTPException
from sqlalchemy import desc, select, text
from sqlalchemy.orm import Session

from config import load_version_manifest, resolve_agent_root, settings
from src.models.security import SystemBackupRecord
from src.models.universal_system import ReleaseChannelPreference, ReleaseNoteEntry
from src.security.schemas import UpdateStatusResponse
from src.system.contracts import normalize_architecture
from src.system.registry import get_platform_adapter_registry

ALLOWED_CHANNELS = {"manual", "stable", "rc", "beta", "nightly"}
_SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
_PRERELEASE_WEIGHT = {
    "dev": 0,
    "nightly": 1,
    "alpha": 2,
    "a": 2,
    "beta": 3,
    "b": 3,
    "rc": 4,
}


def parse_semver_key(version_str: str) -> Tuple[int, int, int, int, int, int, str]:
    """
    Parse SemVer strings (e.g. '1.0.0-rc.1', '1.1.0') into a strictly sortable key.
    Stable releases rank strictly higher than prereleases with the same major.minor.patch.
    """
    raw = (version_str or "0.0.0").strip().lstrip("vV")
    core_part, _, build_meta = raw.partition("+")
    _ = build_meta
    base_part, _, pre_part = core_part.partition("-")

    nums: List[int] = []
    for piece in base_part.split(".")[:3]:
        digits = "".join(ch for ch in piece if ch.isdigit())
        nums.append(int(digits) if digits else 0)
    while len(nums) < 3:
        nums.append(0)

    if not pre_part:
        return (nums[0], nums[1], nums[2], 1, 99, 0, "")

    tokens = [tok.strip().lower() for tok in pre_part.split(".") if tok.strip()]
    label = tokens[0] if tokens else ""
    weight = _PRERELEASE_WEIGHT.get(label, 5)
    pre_num = 0
    for tok in tokens[1:]:
        if tok.isdigit():
            pre_num = int(tok)
            break
    if pre_num == 0 and label:
        tail_digits = re.search(r"(\d+)$", label)
        if tail_digits:
            pre_num = int(tail_digits.group(1))
    return (nums[0], nums[1], nums[2], 0, weight, pre_num, pre_part)


def compare_semver(left: str, right: str) -> int:
    """Return -1 if left < right, 0 if equal semver precedence, 1 if left > right."""
    lk = parse_semver_key(left)
    rk = parse_semver_key(right)
    if lk < rk:
        return -1
    if lk > rk:
        return 1
    return 0


class VersionService:
    """Single authoritative runtime view of DevStation semantic and contract versions."""

    @staticmethod
    def get_manifest() -> Dict[str, Any]:
        manifest = load_version_manifest()
        return {
            "name": manifest.get("name", "DevStation"),
            "version": settings.app_version,
            "api_version": settings.api_version,
            "schema_version": settings.schema_version,
            "min_compatible_desktop_version": manifest.get("minCompatibleDesktopVersion", settings.app_version),
            "min_compatible_agent_version": manifest.get("minCompatibleAgentVersion", settings.app_version),
            "default_channel": manifest.get("releaseChannel", "rc"),
            "release_date": manifest.get("releaseDate"),
            "supported_platforms": manifest.get("supportedPlatforms", ["windows", "macos", "linux"]),
            "supported_architectures": manifest.get("supportedArchitectures", ["x64", "arm64"]),
            "update_policy": manifest.get("updatePolicy", {
                "httpsOnly": True,
                "requireChecksum": True,
                "allowUnsignedAutoInstall": False,
                "requireBackupBeforeUpgrade": True,
            }),
        }


class BuildMetadataService:
    """Collect target runtime, packaging mode, and host architecture metadata cleanly."""

    @staticmethod
    def get_build_metadata() -> Dict[str, Any]:
        adapter = get_platform_adapter_registry().resolve_active_adapter()
        is_packaged = bool(getattr(sys, "frozen", False))
        return {
            "packaging_mode": "packaged_binary" if is_packaged else "source_venv",
            "environment": settings.env,
            "platform_family": adapter.platform_family.value,
            "architecture": normalize_architecture(platform.machine()).value,
            "os_platform": platform.platform(),
            "python_version": platform.python_version(),
            "adapter_id": adapter.adapter_id,
            "git_commit": os.environ.get("DEVSTATION_GIT_COMMIT") or None,
            "build_timestamp": os.environ.get("DEVSTATION_BUILD_TIMESTAMP") or None,
        }


class ReleaseChannelService:
    """Manages persisted release channel preference (`manual`, `stable`, `rc`, `beta`, `nightly`)."""

    @staticmethod
    def get_or_create_preference(db: Session) -> ReleaseChannelPreference:
        pref = db.execute(
            select(ReleaseChannelPreference).where(ReleaseChannelPreference.preference_key == "default").limit(1)
        ).scalar_one_or_none()
        if pref is None:
            pref = ReleaseChannelPreference(
                preference_key="default",
                channel="manual",
                auto_check_enabled=False,
                allow_prerelease=True,
                require_signature=True,
            )
            db.add(pref)
            db.commit()
            db.refresh(pref)
        return pref

    @staticmethod
    def update_preference(
        db: Session,
        *,
        channel: Optional[str] = None,
        auto_check_enabled: Optional[bool] = None,
        allow_prerelease: Optional[bool] = None,
        require_signature: Optional[bool] = None,
    ) -> ReleaseChannelPreference:
        pref = ReleaseChannelService.get_or_create_preference(db)
        if channel is not None:
            normalized = channel.strip().lower()
            if normalized not in ALLOWED_CHANNELS:
                raise HTTPException(
                    status_code=400,
                    detail=f"Unsupported release channel '{channel}'. Allowed: {sorted(ALLOWED_CHANNELS)}",
                )
            pref.channel = normalized
            if normalized in {"rc", "beta", "nightly"}:
                pref.allow_prerelease = True
        if auto_check_enabled is not None:
            pref.auto_check_enabled = bool(auto_check_enabled)
        if allow_prerelease is not None:
            pref.allow_prerelease = bool(allow_prerelease)
        if require_signature is not None:
            pref.require_signature = bool(require_signature)
        db.commit()
        db.refresh(pref)
        return pref


class DatabaseMigrationSafetyService:
    """Evaluates SQLite integrity, Alembic head sync status, and pre-upgrade backup readiness."""

    @staticmethod
    def evaluate(db: Optional[Session] = None) -> Dict[str, Any]:
        agent_root = resolve_agent_root()
        head_rev = settings.schema_version
        try:
            cfg = Config(str(agent_root / "alembic.ini"))
            cfg.set_main_option("script_location", str(agent_root / "alembic"))
            script = ScriptDirectory.from_config(cfg)
            head_rev = script.get_current_head() or settings.schema_version
        except Exception:
            pass

        current_rev = settings.schema_version
        integrity_status = "unknown"
        latest_backup_filename: Optional[str] = None
        latest_backup_at: Optional[str] = None

        if db is not None:
            try:
                row = db.execute(text("SELECT version_num FROM alembic_version LIMIT 1")).fetchone()
                if row and row[0]:
                    current_rev = str(row[0])
            except Exception:
                pass

            try:
                latest_bk = db.execute(
                    select(SystemBackupRecord).order_by(desc(SystemBackupRecord.created_at)).limit(1)
                ).scalar_one_or_none()
                if latest_bk is not None:
                    latest_backup_filename = latest_bk.filename
                    latest_backup_at = latest_bk.created_at.isoformat() if latest_bk.created_at else None
            except Exception:
                pass

        db_path = settings.resolved_db_path
        if db_path.exists():
            try:
                conn = sqlite3.connect(str(db_path))
                try:
                    rows = conn.execute("PRAGMA integrity_check;").fetchall()
                    integrity_status = "; ".join(str(r[0]) for r in rows) if rows else "unknown"
                finally:
                    conn.close()
            except Exception:
                integrity_status = "error"

        schema_in_sync = (current_rev == head_rev)
        integrity_ok = integrity_status.lower() == "ok" or not db_path.exists()
        warnings: List[str] = []
        if not schema_in_sync:
            warnings.append(f"SQLite revision '{current_rev}' differs from codebase head '{head_rev}'.")
        if not integrity_ok:
            warnings.append(f"SQLite integrity check reported '{integrity_status}'.")
        if not latest_backup_filename:
            warnings.append("Create a verified backup under Settings -> Backups before installing an update.")

        return {
            "safe_to_upgrade": bool(schema_in_sync and integrity_ok),
            "schema_in_sync": schema_in_sync,
            "current_revision": current_rev,
            "head_revision": head_rev,
            "integrity_status": integrity_status,
            "recent_backup_exists": bool(latest_backup_filename),
            "latest_backup_filename": latest_backup_filename,
            "latest_backup_at": latest_backup_at,
            "warnings": warnings,
        }


class AgentCompatibilityService:
    """Evaluates Desktop/Web client vs Local Agent compatibility and migration alignment."""

    @staticmethod
    def evaluate_handshake(
        db: Optional[Session] = None,
        *,
        client_version: Optional[str] = None,
        client_type: str = "desktop",
        client_platform: Optional[str] = None,
        expected_api_version: Optional[str] = None,
    ) -> Dict[str, Any]:
        manifest = VersionService.get_manifest()
        agent_version = manifest["version"]
        api_version = manifest["api_version"]
        min_desktop = manifest["min_compatible_desktop_version"]
        min_agent = manifest["min_compatible_agent_version"]
        migration_safety = DatabaseMigrationSafetyService.evaluate(db)
        build_meta = BuildMetadataService.get_build_metadata()

        warnings: List[str] = list(migration_safety["warnings"])
        blocking_reasons: List[str] = []
        severity = "ok"

        resolved_client_ver = (client_version or "").strip() or None
        if resolved_client_ver:
            if compare_semver(resolved_client_ver, min_desktop) < 0:
                blocking_reasons.append(
                    f"{client_type.title()} client v{resolved_client_ver} is older than minimum supported v{min_desktop}."
                )
                severity = "incompatible"
            elif resolved_client_ver != agent_version:
                warnings.append(
                    f"{client_type.title()} client reports v{resolved_client_ver} while Agent runs v{agent_version}."
                )
                if severity == "ok":
                    severity = "warn"

        if expected_api_version and expected_api_version.strip() != api_version:
            blocking_reasons.append(
                f"API contract mismatch: client expects {expected_api_version}, agent serves {api_version}."
            )
            severity = "incompatible"

        if not migration_safety["integrity_status"].lower() in {"ok", "unknown"}:
            blocking_reasons.append(
                f"Database integrity check is '{migration_safety['integrity_status']}'."
            )
            severity = "incompatible"

        compatible = len(blocking_reasons) == 0
        recommended_action = (
            "All versions and schema contracts align."
            if compatible and not warnings
            else (blocking_reasons[0] if blocking_reasons else warnings[0])
        )

        return {
            "compatible": compatible,
            "severity": severity,
            "agent_version": agent_version,
            "api_version": api_version,
            "schema_version": migration_safety["current_revision"],
            "schema_head": migration_safety["head_revision"],
            "schema_in_sync": migration_safety["schema_in_sync"],
            "min_compatible_desktop_version": min_desktop,
            "min_compatible_agent_version": min_agent,
            "client_type": client_type,
            "client_version": resolved_client_ver,
            "client_platform": client_platform or build_meta["platform_family"],
            "migration_safety": migration_safety,
            "build": build_meta,
            "warnings": warnings,
            "blocking_reasons": blocking_reasons,
            "recommended_action": recommended_action,
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }


class ArtifactVerificationService:
    """Validates remote release manifest assets by OS/arch, HTTPS scheme, SHA-256 format, and signature state."""

    @staticmethod
    def inspect_asset(
        manifest_data: Dict[str, Any],
        *,
        platform_family: str,
        arch: str,
        require_signature: bool = True,
    ) -> Dict[str, Any]:
        assets = manifest_data.get("assets")
        matched: Optional[Dict[str, Any]] = None
        if isinstance(assets, list):
            for entry in assets:
                if not isinstance(entry, dict):
                    continue
                if str(entry.get("platform", "")).lower() == platform_family and str(
                    entry.get("arch", "")
                ).lower() == arch:
                    matched = entry
                    break
        elif isinstance(assets, dict):
            key = f"{platform_family}-{arch}"
            if isinstance(assets.get(key), dict):
                matched = assets[key]
            elif isinstance(assets.get(platform_family), dict):
                matched = assets[platform_family]

        if not matched:
            return {
                "asset_name": None,
                "download_url": None,
                "sha256": None,
                "signature_status": "no_matching_asset",
            }

        url = str(matched.get("url") or "").strip() or None
        sha256 = str(matched.get("sha256") or "").strip() or None
        signed = bool(matched.get("signed", False))
        signature_url = str(matched.get("signature_url") or "").strip() or None
        name = str(matched.get("name") or (Path(url).name if url else "")).strip() or None

        if url and not url.startswith("https://"):
            return {
                "asset_name": name,
                "download_url": None,
                "sha256": sha256,
                "signature_status": "rejected_insecure_url",
            }

        has_valid_sha = bool(sha256 and _SHA256_RE.match(sha256))
        if signed and signature_url and has_valid_sha:
            sig_status = "verified_signed_metadata"
        elif has_valid_sha:
            sig_status = "checksum_only_untrusted_for_auto_install" if require_signature else "checksum_only"
        else:
            sig_status = "unsigned_unverified"

        return {
            "asset_name": name,
            "download_url": url,
            "sha256": sha256,
            "signature_status": sig_status,
        }


class ReleaseNotesService:
    """Provides structured release history entries backed by SQLite."""

    @staticmethod
    def ensure_seeded(db: Session) -> List[ReleaseNoteEntry]:
        existing = db.execute(select(ReleaseNoteEntry)).scalars().all()
        if existing:
            return list(existing)

        seed_entries = [
            ReleaseNoteEntry(
                version="1.0.0-rc.2",
                channel="rc",
                title="DevStation v1.0.0-rc.2 — Intro & Splash System, Universal System Foundation & AI v1.1",
                summary=(
                    "Release Candidate 2 introducing the branded Desktop Electron splash screen & Web intro system, "
                    "Universal System Intelligence Phase 1 abstraction with centralized version governance, "
                    "and AI Assistant v1.1 workbench overhaul."
                ),
                highlights_json=[
                    "Native sandboxed Electron startup splash window with real agent readiness & retry/offline controls",
                    "Session-scoped Web intro overlay integrated with DevStation motion profiles & Settings replay",
                    "Universal System Abstraction Layer with Windows active adapter and macOS/Linux contracts",
                    "Centralized version.json, Desktop <-> Agent compatibility handshake, and release channel controls",
                    "Alembic 0016 persistence for host profile, adapter statuses, capability assessments, and release notes",
                    "AI Assistant v1.1 unified split workbench, inline diff review, and provider/local runtime telemetry",
                ],
                breaking_changes_json=[],
                min_schema_version="0016",
                released_at="2026-12-24",
                is_current=True,
            ),
            ReleaseNoteEntry(
                version="1.0.0-rc.1",
                channel="rc",
                title="DevStation v1.0.0-rc.1 — V1.0 Release Audit & Stabilization",
                summary="Initial production release candidate uniting Phases 1-15 with paired web access and SQLite WAL safety.",
                highlights_json=[
                    "Desktop Electron + FastAPI agent + Web pairing over least-privilege scopes",
                    "Automatic SQLite WAL pre-migration backup snapshots and diagnostics",
                ],
                breaking_changes_json=[],
                min_schema_version="0015",
                released_at="2026-12-22",
                is_current=False,
            ),
            ReleaseNoteEntry(
                version="0.9.0",
                channel="beta",
                title="DevStation Beta — Core Modules & Security Hardening",
                summary="Integrated Projects, Git, API Workbench, Databases, Hosting, Docker, Quality, Docs, Workflows, and Monitoring.",
                highlights_json=[
                    "Paired Web access with QR/code pairing and least-privilege scopes",
                    "Automatic SQLite WAL pre-migration backup snapshots",
                ],
                breaking_changes_json=[],
                min_schema_version="0014",
                released_at="2026-12-20",
                is_current=False,
            ),
        ]
        for entry in seed_entries:
            db.add(entry)
        db.commit()
        return list(
            db.execute(select(ReleaseNoteEntry).order_by(desc(ReleaseNoteEntry.released_at))).scalars().all()
        )

    @staticmethod
    def list_entries(db: Session) -> List[Dict[str, Any]]:
        ReleaseNotesService.ensure_seeded(db)
        rows = db.execute(select(ReleaseNoteEntry).order_by(desc(ReleaseNoteEntry.id))).scalars().all()
        current_ver = settings.app_version
        return [
            {
                "version": row.version,
                "channel": row.channel,
                "title": row.title,
                "summary": row.summary,
                "highlights": list(row.highlights_json or []),
                "breaking_changes": list(row.breaking_changes_json or []),
                "min_schema_version": row.min_schema_version,
                "released_at": row.released_at,
                "is_current": row.version == current_ver,
            }
            for row in rows
        ]


class UpdateManager:
    """Orchestrates safe update manifest inspection, compatibility, and OS-aware upgrade instructions."""

    @staticmethod
    def check_for_updates(db: Optional[Session] = None) -> UpdateStatusResponse:
        adapter = get_platform_adapter_registry().resolve_active_adapter()
        platform_family = adapter.platform_family.value
        arch = normalize_architecture(platform.machine()).value
        manual_steps = adapter.list_upgrade_steps(settings.app_version)
        migration_info = DatabaseMigrationSafetyService.evaluate(db)
        checked_at = datetime.now(timezone.utc).isoformat()

        preferred_channel = "manual"
        require_signature = True
        if db is not None:
            pref = ReleaseChannelService.get_or_create_preference(db)
            preferred_channel = pref.channel
            require_signature = pref.require_signature

        manifest_url = (settings.update_manifest_url or "").strip()
        if not manifest_url:
            active_channel = "manual" if preferred_channel == "manual" else preferred_channel
            return UpdateStatusResponse(
                current_version=settings.app_version,
                api_version=settings.api_version,
                schema_version=migration_info["current_revision"],
                update_channel=active_channel,
                preferred_channel=preferred_channel,
                update_server_configured=False,
                update_available=False,
                latest_version=settings.app_version,
                release_notes=(
                    "No external auto-update manifest server is configured in this local-first build. "
                    "DevStation never performs silent unverified downloads."
                ),
                message=f"Running DevStation v{settings.app_version} (manual release verification mode).",
                manual_upgrade_steps=manual_steps,
                platform_family=platform_family,
                architecture=arch,
                signature_status="unconfigured",
                migration_safe=bool(migration_info["safe_to_upgrade"]),
                checked_at=checked_at,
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
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Failed to query configured update manifest: {exc}") from exc

        latest = str(data.get("version") or "").strip() or settings.app_version
        notes = str(data.get("release_notes") or "").strip() or None
        is_newer = compare_semver(latest, settings.app_version) > 0
        asset_info = ArtifactVerificationService.inspect_asset(
            data,
            platform_family=platform_family,
            arch=arch,
            require_signature=require_signature,
        )

        if db is not None:
            pref = ReleaseChannelService.get_or_create_preference(db)
            pref.last_checked_at = datetime.now(timezone.utc)
            pref.last_known_version = latest
            db.commit()

        active_channel = "manifest" if preferred_channel == "manual" else preferred_channel
        return UpdateStatusResponse(
            current_version=settings.app_version,
            api_version=settings.api_version,
            schema_version=migration_info["current_revision"],
            update_channel=active_channel,
            preferred_channel=preferred_channel,
            update_server_configured=True,
            update_available=is_newer,
            latest_version=latest,
            release_notes=notes,
            message=(
                f"Version {latest} is available. Follow verified upgrade steps to install."
                if is_newer
                else f"You are up to date (v{settings.app_version})."
            ),
            manual_upgrade_steps=adapter.list_upgrade_steps(latest if is_newer else settings.app_version),
            platform_family=platform_family,
            architecture=arch,
            signature_status=asset_info["signature_status"],
            asset_name=asset_info["asset_name"],
            download_url=asset_info["download_url"],
            sha256=asset_info["sha256"],
            migration_safe=bool(migration_info["safe_to_upgrade"]),
            checked_at=checked_at,
        )
