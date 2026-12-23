"""Universal System Intelligence inspection and SQLite snapshot persistence."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.universal_system import (
    CapabilityAssessmentRecord,
    PlatformAdapterStatus,
    SystemProfile,
)
from src.system.contracts import (
    AdapterMetadata,
    CapabilityAssessment,
    CapabilityState,
    PlatformInfo,
    PrivilegeStatus,
)
from src.system.registry import (
    get_capability_registry,
    get_platform_adapter_registry,
)


def _persist_snapshot(
    db: Session,
    *,
    platform_info: PlatformInfo,
    privilege_status: PrivilegeStatus,
    adapters: List[AdapterMetadata],
    capabilities: List[CapabilityAssessment],
) -> None:
    now = datetime.now(timezone.utc)

    profile = db.execute(
        select(SystemProfile).where(SystemProfile.profile_key == "active_host").limit(1)
    ).scalar_one_or_none()
    if profile is None:
        profile = SystemProfile(
            profile_key="active_host",
            platform_family=platform_info.platform_family.value,
            os_name=platform_info.os_name,
            os_version=platform_info.os_version,
            os_release=platform_info.os_release,
            os_build=platform_info.os_build,
            distro_id=platform_info.distro_id,
            distro_name=platform_info.distro_name,
            architecture=platform_info.architecture.value,
            hostname=platform_info.hostname,
            privilege_level=privilege_status.privilege_level,
            is_elevated=privilege_status.is_elevated,
            wsl_available=platform_info.wsl_available,
            display_server=platform_info.display_server,
            runtime_verified_host=platform_info.runtime_verified_host,
            details_json=platform_info.details,
            detected_at=now,
        )
        db.add(profile)
    else:
        profile.platform_family = platform_info.platform_family.value
        profile.os_name = platform_info.os_name
        profile.os_version = platform_info.os_version
        profile.os_release = platform_info.os_release
        profile.os_build = platform_info.os_build
        profile.distro_id = platform_info.distro_id
        profile.distro_name = platform_info.distro_name
        profile.architecture = platform_info.architecture.value
        profile.hostname = platform_info.hostname
        profile.privilege_level = privilege_status.privilege_level
        profile.is_elevated = privilege_status.is_elevated
        profile.wsl_available = platform_info.wsl_available
        profile.display_server = platform_info.display_server
        profile.runtime_verified_host = platform_info.runtime_verified_host
        profile.details_json = platform_info.details
        profile.detected_at = now

    for item in adapters:
        row = db.execute(
            select(PlatformAdapterStatus).where(PlatformAdapterStatus.adapter_id == item.adapter_id).limit(1)
        ).scalar_one_or_none()
        if row is None:
            row = PlatformAdapterStatus(
                adapter_id=item.adapter_id,
                platform_family=item.platform_family.value,
                display_name=item.display_name,
                adapter_version=item.adapter_version,
                active_on_host=item.active_on_host,
                runtime_verified_on_host=item.runtime_verified_on_host,
                verification_status=item.verification_status,
                notes=item.notes,
                checked_at=now,
            )
            db.add(row)
        else:
            row.platform_family = item.platform_family.value
            row.display_name = item.display_name
            row.adapter_version = item.adapter_version
            row.active_on_host = item.active_on_host
            row.runtime_verified_on_host = item.runtime_verified_on_host
            row.verification_status = item.verification_status
            row.notes = item.notes
            row.checked_at = now

    for cap in capabilities:
        cap_row = db.execute(
            select(CapabilityAssessmentRecord)
            .where(CapabilityAssessmentRecord.capability_id == cap.capability_id)
            .limit(1)
        ).scalar_one_or_none()
        if cap_row is None:
            cap_row = CapabilityAssessmentRecord(
                capability_id=cap.capability_id,
                display_name=cap.display_name,
                category=cap.category,
                module_owner=cap.module_owner,
                state=cap.state.value,
                permission_category=cap.permission_category.value,
                available=cap.available,
                degraded=cap.degraded,
                reason=cap.reason,
                implementation_backend=cap.implementation_backend,
                fallback_strategy=cap.fallback_strategy,
                remediation=cap.remediation,
                checked_at=now,
            )
            db.add(cap_row)
        else:
            cap_row.display_name = cap.display_name
            cap_row.category = cap.category
            cap_row.module_owner = cap.module_owner
            cap_row.state = cap.state.value
            cap_row.permission_category = cap.permission_category.value
            cap_row.available = cap.available
            cap_row.degraded = cap.degraded
            cap_row.reason = cap.reason
            cap_row.implementation_backend = cap.implementation_backend
            cap_row.fallback_strategy = cap.fallback_strategy
            cap_row.remediation = cap.remediation
            cap_row.checked_at = now

    db.commit()


def inspect_system_intelligence(
    db: Optional[Session] = None,
    *,
    is_desktop_client: bool = True,
    persist: bool = True,
) -> dict:
    """Collect active platform profile, privilege posture, adapter statuses, and capability matrix."""
    adapter_registry = get_platform_adapter_registry()
    capability_registry = get_capability_registry()

    active_adapter = adapter_registry.resolve_active_adapter()
    platform_info = active_adapter.inspect_platform()
    privileges = active_adapter.inspect_privileges()
    adapters = adapter_registry.list_adapter_metadata()
    capabilities = capability_registry.evaluate_all(
        active_adapter,
        is_desktop_client=is_desktop_client,
    )

    if db is not None and persist:
        _persist_snapshot(
            db,
            platform_info=platform_info,
            privilege_status=privileges,
            adapters=adapters,
            capabilities=capabilities,
        )

    counts = {
        state.value: sum(1 for c in capabilities if c.state == state)
        for state in CapabilityState
    }

    return {
        "platform": platform_info.model_dump(mode="json"),
        "privileges": privileges.model_dump(mode="json"),
        "active_adapter_id": active_adapter.adapter_id,
        "adapters": [a.model_dump(mode="json") for a in adapters],
        "capabilities": [c.model_dump(mode="json") for c in capabilities],
        "summary": {
            "total": len(capabilities),
            "available": sum(1 for c in capabilities if c.available),
            "degraded": sum(1 for c in capabilities if c.degraded),
            "by_state": counts,
        },
        "inspected_at": datetime.now(timezone.utc).isoformat(),
    }
