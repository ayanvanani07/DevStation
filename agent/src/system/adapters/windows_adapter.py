"""Windows platform adapter implementing real host inspection and capability evaluation."""

from __future__ import annotations

import ctypes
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


def _is_windows_admin() -> Optional[bool]:
    """Safely check Windows token elevation in read-only mode."""
    if sys.platform != "win32":
        return None
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return None


class WindowsPlatformAdapter(BasePlatformAdapter):
    """Real Windows 10/11 system adapter backed by native Win32/ConPTY/DPAPI probes."""

    platform_family = PlatformFamily.WINDOWS
    adapter_id = "windows-native"
    display_name = "Windows Native Adapter"
    adapter_version = "1.0.0"

    def matches_host(self, system_name: Optional[str] = None) -> bool:
        target = (system_name or platform.system()).strip().lower()
        return target == "windows"

    def metadata(self, active: bool) -> AdapterMetadata:
        return AdapterMetadata(
            adapter_id=self.adapter_id,
            platform_family=self.platform_family,
            display_name=self.display_name,
            adapter_version=self.adapter_version,
            active_on_host=active,
            runtime_verified_on_host=active and sys.platform == "win32",
            verification_status="verified_host" if (active and sys.platform == "win32") else "inactive",
            notes="Primary production adapter using Windows ConPTY, DPAPI vault, UAC read-only check, and NSIS packaging.",
        )

    def inspect_platform(self) -> PlatformInfo:
        win_build: Optional[str] = None
        if sys.platform == "win32" and hasattr(sys, "getwindowsversion"):
            try:
                win_build = str(sys.getwindowsversion().build)
            except Exception:
                win_build = None

        wsl_exe = shutil.which("wsl.exe")
        return PlatformInfo(
            platform_family=PlatformFamily.WINDOWS,
            os_name=platform.system() or "Windows",
            os_version=platform.version(),
            os_release=platform.release(),
            os_build=win_build,
            distro_id="windows",
            distro_name=f"Windows {platform.release()}" if platform.release() else "Windows",
            architecture=normalize_architecture(platform.machine()),
            raw_machine=platform.machine(),
            hostname=socket.gethostname(),
            cpu_logical_cores=os.cpu_count() or 1,
            cpu_physical_cores=psutil.cpu_count(logical=False),
            python_version=platform.python_version(),
            is_wsl=False,
            wsl_available=bool(wsl_exe),
            display_server="DWM (Windows Desktop)",
            runtime_verified_host=(sys.platform == "win32"),
            details={
                "comspec": os.environ.get("COMSPEC"),
                "wsl_executable": wsl_exe,
            },
        )

    def inspect_privileges(self) -> PrivilegeStatus:
        if sys.platform != "win32":
            return PrivilegeStatus(
                is_elevated=False,
                privilege_level="unknown",
                elevation_mechanism="uac",
                can_request_elevation=False,
                details="Windows UAC privilege introspection is unavailable on a non-Windows host.",
            )

        elevated = _is_windows_admin()
        if elevated is None:
            return PrivilegeStatus(
                is_elevated=False,
                privilege_level="unknown",
                elevation_mechanism="uac",
                can_request_elevation=True,
                details="Unable to query Windows UAC token status.",
            )

        warnings: List[str] = []
        if elevated:
            warnings.append("Agent is running with Administrator privileges; standard user mode is recommended.")

        return PrivilegeStatus(
            is_elevated=elevated,
            privilege_level="elevated_admin" if elevated else "standard_user",
            elevation_mechanism="uac",
            can_request_elevation=True,
            details=(
                "Running as Windows Administrator."
                if elevated
                else "Running as standard Windows user under UAC protection."
            ),
            warnings=warnings,
        )

    def _assess_os_capability(
        self,
        decl: CapabilityDeclaration,
        *,
        is_desktop_client: bool,
    ) -> Optional[CapabilityAssessment]:
        cid = decl.capability_id

        if cid == "terminal.interactive_pty":
            if sys.platform != "win32":
                return self._make_assessment(
                    decl,
                    state=CapabilityState.UNSUPPORTED_PLATFORM,
                    reason="Windows ConPTY adapter requires a Windows host.",
                )
            try:
                from src.terminal.pty_session import HAS_WINPTY
            except Exception:
                HAS_WINPTY = False
            if HAS_WINPTY:
                return self._make_assessment(
                    decl,
                    state=CapabilityState.SUPPORTED,
                    reason="ConPTY (pywinpty) interactive terminal session backend is available.",
                    backend="conpty-winpty",
                )
            return self._make_assessment(
                decl,
                state=CapabilityState.DEGRADED,
                reason="pywinpty unavailable; using piped subprocess fallback.",
                backend="piped-subprocess",
                remediation="Install pywinpty on Windows for full interactive ConPTY support.",
            )

        if cid == "terminal.shell_discovery":
            shell_exe = check_cli_tool(["pwsh.exe", "powershell.exe", "cmd.exe"])
            if shell_exe:
                return self._make_assessment(
                    decl,
                    state=CapabilityState.SUPPORTED,
                    reason=f"Windows shells available (detected {os.path.basename(shell_exe)}).",
                    backend="windows-shell-detector",
                )
            return self._make_assessment(
                decl,
                state=CapabilityState.REQUIRES_DEPENDENCY,
                reason="No supported Windows shell executable found on PATH.",
            )

        if cid == "secrets.os_vault":
            if sys.platform == "win32":
                return self._make_assessment(
                    decl,
                    state=CapabilityState.SUPPORTED,
                    reason="Protected locally via Windows DPAPI (CryptProtectData).",
                    backend="windows-dpapi",
                )
            return self._make_assessment(
                decl,
                state=CapabilityState.UNSUPPORTED_PLATFORM,
                reason="Windows DPAPI requires Windows host runtime.",
            )

        if cid == "ai.local_gpu":
            nvidia_smi = shutil.which("nvidia-smi")
            if nvidia_smi:
                return self._make_assessment(
                    decl,
                    state=CapabilityState.SUPPORTED,
                    reason="NVIDIA GPU probe tool (nvidia-smi) detected for CUDA acceleration telemetry.",
                    backend="nvidia-smi",
                )
            return self._make_assessment(
                decl,
                state=CapabilityState.DEGRADED,
                reason="No NVIDIA CUDA driver utility (`nvidia-smi`) detected; local AI operates in CPU inference mode.",
                backend="cpu-inference",
                remediation="Install NVIDIA drivers (`nvidia-smi`) or run CPU/quantized local models.",
            )

        if cid == "ai.browser_automation":
            try:
                from src.ai.browser_service import detect_browser_executable

                browser_exe = detect_browser_executable()
            except Exception:
                browser_exe = None
            if browser_exe:
                return self._make_assessment(
                    decl,
                    state=CapabilityState.SUPPORTED,
                    reason=f"Chromium/Edge CDP browser detected at {browser_exe}.",
                    backend=browser_exe,
                )
            return self._make_assessment(
                decl,
                state=CapabilityState.REQUIRES_DEPENDENCY,
                reason="Chrome or Edge executable was not detected in standard Windows locations.",
                remediation="Install Google Chrome or Microsoft Edge for CDP browser actions.",
            )

        if cid == "desktop.folder_open":
            return self._make_assessment(
                decl,
                state=CapabilityState.SUPPORTED,
                reason="Windows Explorer integration (`explorer.exe`) enabled for Desktop client.",
                backend="explorer.exe",
            )

        if cid == "updates.installer":
            return self._make_assessment(
                decl,
                state=CapabilityState.SUPPORTED,
                reason="Verified Windows NSIS installer upgrade workflow and HTTPS manifest checking enabled.",
                backend="windows-nsis-installer",
            )

        return None

    def list_upgrade_steps(self, target_version: str) -> List[str]:
        ver_label = target_version or "<version>"
        return [
            "1. Create a verified SQLite backup under Settings -> Backups before upgrading.",
            "2. Close the running DevStation desktop application cleanly.",
            f"3. Run the verified DevStation-Setup-{ver_label}.exe Windows installer.",
            "4. Existing user data and paired devices under %USERPROFILE%\\.devstation are preserved and migrated automatically via Alembic.",
        ]
