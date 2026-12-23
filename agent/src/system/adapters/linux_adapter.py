"""Linux platform adapter contract and host-safe distro/capability inspection."""

from __future__ import annotations

import os
import platform
import shutil
import socket
import sys
from pathlib import Path
from typing import Dict, List, Optional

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


def parse_os_release(content: str) -> Dict[str, str]:
    """Parse /etc/os-release key=value pairs safely without shell evaluation."""
    parsed: Dict[str, str] = {}
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, raw_val = line.split("=", 1)
        parsed[key.strip()] = raw_val.strip().strip('"').strip("'")
    return parsed


class LinuxPlatformAdapter(BasePlatformAdapter):
    """Modular Linux system adapter (Ubuntu, Fedora, Arch, WSL, Wayland/X11)."""

    platform_family = PlatformFamily.LINUX
    adapter_id = "linux-native"
    display_name = "Linux Native Adapter"
    adapter_version = "1.0.0"

    def matches_host(self, system_name: Optional[str] = None) -> bool:
        target = (system_name or platform.system()).strip().lower()
        return target == "linux"

    def metadata(self, active: bool) -> AdapterMetadata:
        on_linux = sys.platform.startswith("linux")
        return AdapterMetadata(
            adapter_id=self.adapter_id,
            platform_family=self.platform_family,
            display_name=self.display_name,
            adapter_version=self.adapter_version,
            active_on_host=active,
            runtime_verified_on_host=False,
            verification_status="contract_only" if not (active and on_linux) else "unverified_host_runtime",
            notes=(
                "Linux adapter contract active on Linux kernel; complete Secret Service/PTY validation scheduled in Phases 3-7."
                if (active and on_linux)
                else "Linux adapter contract registered; runtime behavior unverified while running on non-Linux host."
            ),
        )

    def inspect_platform(self) -> PlatformInfo:
        on_linux = sys.platform.startswith("linux")
        os_release_data: Dict[str, str] = {}
        is_wsl = False
        if on_linux:
            etc_rel = Path("/etc/os-release")
            if etc_rel.is_file():
                try:
                    os_release_data = parse_os_release(etc_rel.read_text(encoding="utf-8", errors="replace"))
                except OSError:
                    pass
            proc_ver = Path("/proc/version")
            if proc_ver.is_file():
                try:
                    is_wsl = "microsoft" in proc_ver.read_text(encoding="utf-8", errors="replace").lower()
                except OSError:
                    pass

        session_type = os.environ.get("XDG_SESSION_TYPE")
        if not session_type and on_linux:
            if os.environ.get("WAYLAND_DISPLAY"):
                session_type = "wayland"
            elif os.environ.get("DISPLAY"):
                session_type = "x11"

        return PlatformInfo(
            platform_family=PlatformFamily.LINUX,
            os_name="Linux",
            os_version=platform.version(),
            os_release=platform.release(),
            os_build=None,
            distro_id=os_release_data.get("ID", "linux"),
            distro_name=os_release_data.get("PRETTY_NAME", "Linux"),
            architecture=normalize_architecture(platform.machine()),
            raw_machine=platform.machine(),
            hostname=socket.gethostname(),
            cpu_logical_cores=os.cpu_count() or 1,
            cpu_physical_cores=psutil.cpu_count(logical=False),
            python_version=platform.python_version(),
            is_wsl=is_wsl,
            wsl_available=False,
            display_server=session_type,
            runtime_verified_host=False,
            details={
                "systemd": bool(shutil.which("systemctl")) if on_linux else False,
                "pkexec": bool(shutil.which("pkexec")) if on_linux else False,
            },
        )

    def inspect_privileges(self) -> PrivilegeStatus:
        if not sys.platform.startswith("linux"):
            return PrivilegeStatus(
                is_elevated=False,
                privilege_level="unknown",
                elevation_mechanism="polkit_or_sudo",
                can_request_elevation=False,
                details="Linux polkit/uid privilege inspection requires execution on a Linux host.",
            )
        geteuid = getattr(os, "geteuid", None)
        is_root = bool(geteuid() == 0) if callable(geteuid) else False
        has_pkexec = bool(shutil.which("pkexec"))
        return PrivilegeStatus(
            is_elevated=is_root,
            privilege_level="root" if is_root else "standard_user",
            elevation_mechanism="polkit" if has_pkexec else "sudo",
            can_request_elevation=has_pkexec or bool(shutil.which("sudo")),
            details=(
                "Running as root user on Linux."
                if is_root
                else "Running as unprivileged Linux user."
            ),
            warnings=(["Running DevStation as root on Linux is discouraged."] if is_root else []),
        )

    def _assess_os_capability(
        self,
        decl: CapabilityDeclaration,
        *,
        is_desktop_client: bool,
    ) -> Optional[CapabilityAssessment]:
        cid = decl.capability_id
        on_linux = sys.platform.startswith("linux")

        if cid == "terminal.interactive_pty":
            if not on_linux:
                return self._make_assessment(
                    decl,
                    state=CapabilityState.UNSUPPORTED_PLATFORM,
                    reason="Linux POSIX pty probe unavailable outside Linux host.",
                )
            return self._make_assessment(
                decl,
                state=CapabilityState.DEGRADED,
                reason="Linux POSIX pty adapter scheduled in Phase 3; piped subprocess fallback active.",
                backend="piped-subprocess",
                remediation="Phase 3 adds native POSIX termios/pty streaming.",
            )

        if cid == "terminal.shell_discovery":
            shell = check_cli_tool(["bash", "zsh", "fish", "sh"])
            if on_linux and shell:
                return self._make_assessment(
                    decl,
                    state=CapabilityState.SUPPORTED,
                    reason=f"Linux POSIX shell detected at {shell}.",
                    backend=shell,
                )
            return self._make_assessment(
                decl,
                state=CapabilityState.DEGRADED,
                reason="Full Linux POSIX shell discovery scheduled in Phase 3.",
            )

        if cid == "secrets.os_vault":
            return self._make_assessment(
                decl,
                state=CapabilityState.DEGRADED if on_linux else CapabilityState.UNSUPPORTED_PLATFORM,
                reason="Native Linux Secret Service / encrypted keyring adapter scheduled in Phase 7.",
                backend="phase7-secret-service-planned",
                remediation="Phase 7 replaces legacy fallback with libsecret/keyring integration.",
            )

        if cid == "ai.local_gpu":
            gpu_tool = check_cli_tool(["nvidia-smi", "rocm-smi"])
            if on_linux and gpu_tool:
                return self._make_assessment(
                    decl,
                    state=CapabilityState.SUPPORTED,
                    reason=f"GPU runtime probe `{os.path.basename(gpu_tool)}` detected.",
                    backend=gpu_tool,
                )
            return self._make_assessment(
                decl,
                state=CapabilityState.DEGRADED,
                reason="No NVIDIA/AMD GPU CLI probe detected; local AI operates in CPU inference mode.",
                backend="cpu-inference",
            )

        if cid == "ai.browser_automation":
            browser = check_cli_tool(["google-chrome", "chromium", "chromium-browser"])
            if on_linux and browser:
                return self._make_assessment(
                    decl,
                    state=CapabilityState.SUPPORTED,
                    reason=f"Chromium/Chrome detected at {browser}.",
                    backend=browser,
                )
            return self._make_assessment(
                decl,
                state=CapabilityState.REQUIRES_DEPENDENCY,
                reason="Chrome/Chromium executable not found on Linux PATH.",
            )

        if cid == "desktop.folder_open":
            if not on_linux:
                return self._make_assessment(
                    decl,
                    state=CapabilityState.UNSUPPORTED_PLATFORM,
                    reason="Linux `xdg-open` launcher requires Linux host.",
                )
            xdg = shutil.which("xdg-open")
            if xdg:
                return self._make_assessment(
                    decl,
                    state=CapabilityState.DEGRADED,
                    reason="xdg-open binary present; full cross-platform action routing scheduled in Phase 3.",
                    backend=xdg,
                )
            return self._make_assessment(
                decl,
                state=CapabilityState.REQUIRES_DEPENDENCY,
                reason="`xdg-open` was not detected on Linux PATH.",
            )

        if cid == "updates.installer":
            return self._make_assessment(
                decl,
                state=CapabilityState.DEGRADED,
                reason="Linux AppImage/DEB upgrade distribution pipeline scheduled in Phase 10; manifest verification active.",
                backend="linux-appimage-deb-planned",
            )

        return None

    def list_upgrade_steps(self, target_version: str) -> List[str]:
        ver_label = target_version or "<version>"
        return [
            "1. Create a verified SQLite backup under Settings -> Backups before upgrading.",
            "2. Quit DevStation cleanly.",
            f"3. Install or replace DevStation with the signed DevStation-{ver_label}.AppImage or .deb package when published.",
            "4. Existing user data in ~/.devstation is preserved and migrated automatically via Alembic.",
        ]
