"""macOS platform adapter contract and host-safe capability assessment."""

from __future__ import annotations

import os
import platform
import shutil
import socket
import sys
from typing import List, Optional

import psutil

from src.system.adapters.base import BasePlatformAdapter, check_cli_tool
from src.system.contracts import (
    AdapterMetadata,
    CapabilityAssessment,
    CapabilityDeclaration,
    CapabilityState,
    PlatformFamily,
    PlatformInfo,
    PrivilegeStatus,
    normalize_architecture,
)


class MacOSPlatformAdapter(BasePlatformAdapter):
    """Modular macOS (Apple Silicon & Intel) system adapter."""

    platform_family = PlatformFamily.MACOS
    adapter_id = "macos-native"
    display_name = "macOS Native Adapter"
    adapter_version = "1.0.0"

    def matches_host(self, system_name: Optional[str] = None) -> bool:
        target = (system_name or platform.system()).strip().lower()
        return target == "darwin"

    def metadata(self, active: bool) -> AdapterMetadata:
        on_darwin = sys.platform == "darwin"
        return AdapterMetadata(
            adapter_id=self.adapter_id,
            platform_family=self.platform_family,
            display_name=self.display_name,
            adapter_version=self.adapter_version,
            active_on_host=active,
            runtime_verified_on_host=False,
            verification_status="contract_only" if not (active and on_darwin) else "unverified_host_runtime",
            notes=(
                "macOS adapter contract active on Darwin host; complete TCC/Keychain validation scheduled in Phases 3-7."
                if (active and on_darwin)
                else "macOS adapter contract registered; runtime behavior unverified while running on non-macOS host."
            ),
        )

    def inspect_platform(self) -> PlatformInfo:
        on_darwin = sys.platform == "darwin"
        mac_ver = platform.mac_ver()[0] if on_darwin else ""
        return PlatformInfo(
            platform_family=PlatformFamily.MACOS,
            os_name="macOS",
            os_version=mac_ver or platform.version(),
            os_release=platform.release(),
            os_build=None,
            distro_id="macos",
            distro_name=f"macOS {mac_ver}".strip() if mac_ver else "macOS",
            architecture=normalize_architecture(platform.machine()),
            raw_machine=platform.machine(),
            hostname=socket.gethostname(),
            cpu_logical_cores=os.cpu_count() or 1,
            cpu_physical_cores=psutil.cpu_count(logical=False),
            python_version=platform.python_version(),
            is_wsl=False,
            wsl_available=False,
            display_server="Quartz" if on_darwin else None,
            runtime_verified_host=False,
            details={"tcc_model": "TCC / Keychain / Authorization Services"},
        )

    def inspect_privileges(self) -> PrivilegeStatus:
        if sys.platform != "darwin":
            return PrivilegeStatus(
                is_elevated=False,
                privilege_level="unknown",
                elevation_mechanism="tcc_and_sudo",
                can_request_elevation=False,
                details="macOS privilege inspection requires execution on a macOS host.",
            )
        geteuid = getattr(os, "geteuid", None)
        is_root = bool(geteuid() == 0) if callable(geteuid) else False
        return PrivilegeStatus(
            is_elevated=is_root,
            privilege_level="root" if is_root else "standard_user",
            elevation_mechanism="tcc_and_sudo",
            can_request_elevation=True,
            details=(
                "Running with root UID on macOS."
                if is_root
                else "Running as standard macOS user; Folder/Automation actions rely on macOS TCC authorization."
            ),
            warnings=(["Running as root on macOS is discouraged for desktop development."] if is_root else []),
        )

    def _assess_os_capability(
        self,
        decl: CapabilityDeclaration,
        *,
        is_desktop_client: bool,
    ) -> Optional[CapabilityAssessment]:
        cid = decl.capability_id
        on_darwin = sys.platform == "darwin"

        if cid == "terminal.interactive_pty":
            if not on_darwin:
                return self._make_assessment(
                    decl,
                    state=CapabilityState.UNSUPPORTED_PLATFORM,
                    reason="macOS POSIX pty probe unavailable outside Darwin host.",
                )
            return self._make_assessment(
                decl,
                state=CapabilityState.DEGRADED,
                reason="POSIX pty integration adapter scheduled for Phase 3; piped subprocess fallback active.",
                backend="piped-subprocess",
                remediation="Phase 3 adds native POSIX termios/pty streaming.",
            )

        if cid == "terminal.shell_discovery":
            shell = check_cli_tool(["zsh", "bash", "sh"])
            if on_darwin and shell:
                return self._make_assessment(
                    decl,
                    state=CapabilityState.SUPPORTED,
                    reason=f"POSIX shell detected at {shell}.",
                    backend=shell,
                )
            return self._make_assessment(
                decl,
                state=CapabilityState.DEGRADED,
                reason="Full macOS shell adapter (`zsh`/`bash`/`fish`) scheduled in Phase 3.",
            )

        if cid == "secrets.os_vault":
            return self._make_assessment(
                decl,
                state=CapabilityState.DEGRADED if on_darwin else CapabilityState.UNSUPPORTED_PLATFORM,
                reason="Native macOS Keychain adapter (`SecKeychain`) scheduled in Phase 7.",
                backend="phase7-keychain-planned",
                remediation="Do not store high-risk secrets until Phase 7 native Keychain integration is enabled.",
            )

        if cid == "ai.local_gpu":
            arch = normalize_architecture(platform.machine())
            if on_darwin and arch.value == "arm64":
                return self._make_assessment(
                    decl,
                    state=CapabilityState.DEGRADED,
                    reason="Apple Silicon architecture detected; Metal unified memory profiler scheduled in Phase 4.",
                    backend="apple-metal-planned",
                )
            return self._make_assessment(
                decl,
                state=CapabilityState.DEGRADED,
                reason="Local AI runs in CPU mode unless Metal/Apple Silicon profiling is configured.",
                backend="cpu-inference",
            )

        if cid == "ai.browser_automation":
            found = check_cli_tool(["google-chrome", "chromium"])
            if found or (on_darwin and os.path.exists("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")):
                return self._make_assessment(
                    decl,
                    state=CapabilityState.SUPPORTED,
                    reason="Chromium/Chrome detected for macOS CDP automation.",
                    backend=found or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                )
            return self._make_assessment(
                decl,
                state=CapabilityState.REQUIRES_DEPENDENCY,
                reason="Chrome/Chromium executable not found in standard macOS path.",
            )

        if cid == "desktop.folder_open":
            if not on_darwin:
                return self._make_assessment(
                    decl,
                    state=CapabilityState.UNSUPPORTED_PLATFORM,
                    reason="macOS `open` launcher requires Darwin host.",
                )
            return self._make_assessment(
                decl,
                state=CapabilityState.DEGRADED,
                reason="macOS Finder (`open`) integration adapter scheduled in Phase 3.",
                backend="open-planned",
            )

        if cid == "updates.installer":
            return self._make_assessment(
                decl,
                state=CapabilityState.DEGRADED,
                reason="macOS DMG/notarized update package pipeline scheduled in Phase 10; manifest verification active.",
                backend="macos-dmg-planned",
            )

        return None

    def list_upgrade_steps(self, target_version: str) -> List[str]:
        ver_label = target_version or "<version>"
        return [
            "1. Create a verified SQLite backup under Settings -> Backups before upgrading.",
            "2. Quit DevStation cleanly.",
            f"3. Install the signed & notarized DevStation-{ver_label}.dmg macOS package when released for Apple Silicon / Intel.",
            "4. Existing user data in ~/.devstation is preserved and migrated automatically via Alembic.",
        ]
