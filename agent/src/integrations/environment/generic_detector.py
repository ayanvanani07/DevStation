"""Configurable generic tool detectors and Windows runtime utilities."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Optional, Sequence

from src.integrations.environment.base_detector import (
    BaseToolDetector,
    InstallationInfo,
    ToolDetection,
    find_executables,
    run_safe_command,
    utc_iso,
)


class GenericToolDetector(BaseToolDetector):
    """Reusable detector driven by command names, version flags, and regex parsing."""

    def __init__(
        self,
        tool_id: str,
        display_name: str,
        category: str,
        commands: Sequence[str],
        version_args: Sequence[str] = ("--version",),
        version_regex: str = r"v?(\d+\.\d+(?:\.\d+)?)",
        fallback_paths: Sequence[str] = (),
        docs_url: Optional[str] = None,
    ) -> None:
        self.tool_id = tool_id
        self.display_name = display_name
        self.category = category
        self.commands = list(commands)
        self.version_args = list(version_args)
        self.version_pattern = re.compile(version_regex)
        self.fallback_paths = list(fallback_paths)
        self.docs_url = docs_url

    def detect(self) -> ToolDetection:
        primary, found_list, in_path = find_executables(
            self.commands,
            fallback_paths=self.fallback_paths,
        )
        if not primary:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=False,
                health="missing",
                diagnostic_message=f"{self.display_name} was not found on PATH.",
                docs_url=self.docs_url,
            )

        res = run_safe_command([primary, *self.version_args], timeout=4.0)
        if res.timed_out:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=True,
                executable_path=primary,
                installation_source=found_list[0][1],
                in_path=in_path,
                health="error",
                diagnostic_message=res.error or f"{self.display_name} version check timed out.",
                docs_url=self.docs_url,
            )

        if res.permission_denied or not res.ok:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=True,
                executable_path=primary,
                installation_source=found_list[0][1],
                in_path=in_path,
                health="error",
                diagnostic_message=res.error or res.combined_output or f"{self.display_name} command failed.",
                docs_url=self.docs_url,
            )

        match = self.version_pattern.search(res.combined_output)
        ver = match.group(1) if match else None
        if not ver:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=True,
                version=None,
                executable_path=primary,
                installation_source=found_list[0][1],
                in_path=in_path,
                detected_at=utc_iso(),
                health="warning",
                diagnostic_message=f"{self.display_name} responded, but version format was unrecognized.",
                installations=[
                    InstallationInfo(executable_path=p, source=s, in_path=ip)
                    for p, s, ip in found_list
                ],
                docs_url=self.docs_url,
            )

        return ToolDetection(
            tool_id=self.tool_id,
            display_name=self.display_name,
            category=self.category,
            installed=True,
            version=ver,
            executable_path=primary,
            installation_source=found_list[0][1],
            in_path=in_path,
            detected_at=utc_iso(),
            health="available" if in_path else "warning",
            diagnostic_message=(
                f"{self.display_name} {ver} is available."
                if in_path
                else f"{self.display_name} {ver} found outside PATH."
            ),
            installations=[
                InstallationInfo(executable_path=p, version=ver, source=s, in_path=ip)
                for p, s, ip in found_list
            ],
            docs_url=self.docs_url,
        )


class PowerShellDetector(BaseToolDetector):
    tool_id = "powershell"
    display_name = "PowerShell"
    category = "runtime_tool"
    docs_url = "https://learn.microsoft.com/en-us/powershell/"

    def detect(self) -> ToolDetection:
        primary, found_list, in_path = find_executables(["pwsh", "powershell"])
        if not primary:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=False,
                health="missing",
                diagnostic_message="Neither PowerShell 7 (pwsh) nor Windows PowerShell was found.",
                docs_url=self.docs_url,
            )

        res = run_safe_command(
            [primary, "-NoProfile", "-Command", "$PSVersionTable.PSVersion.ToString()"],
            timeout=4.0,
        )
        ver = res.stdout.strip() if res.ok and res.stdout.strip() else None
        if res.timed_out or not res.ok:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=True,
                executable_path=primary,
                installation_source=found_list[0][1],
                in_path=in_path,
                health="error",
                diagnostic_message=res.error or res.combined_output or "PowerShell probe failed.",
                docs_url=self.docs_url,
            )

        return ToolDetection(
            tool_id=self.tool_id,
            display_name=self.display_name,
            category=self.category,
            installed=True,
            version=ver,
            executable_path=primary,
            installation_source=found_list[0][1],
            in_path=in_path,
            detected_at=utc_iso(),
            health="available" if ver and in_path else "warning",
            diagnostic_message=f"PowerShell {ver or ''} is available.".strip(),
            installations=[
                InstallationInfo(executable_path=p, version=ver, source=s, in_path=ip)
                for p, s, ip in found_list
            ],
            docs_url=self.docs_url,
        )


class WindowsTerminalDetector(BaseToolDetector):
    """Detects Windows Terminal safely via AppExecutionAlias + AppxPackage query."""

    tool_id = "windows_terminal"
    display_name = "Windows Terminal"
    category = "runtime_tool"
    docs_url = "https://learn.microsoft.com/en-us/windows/terminal/"

    def detect(self) -> ToolDetection:
        primary, found_list, in_path = find_executables(
            ["wt"],
            fallback_paths=[r"%LOCALAPPDATA%\Microsoft\WindowsApps\wt.exe"],
        )
        if not primary:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=False,
                health="missing",
                diagnostic_message="Windows Terminal (wt.exe) was not found.",
                docs_url=self.docs_url,
            )

        # Query Appx package metadata via PowerShell instead of launching wt.exe GUI.
        ver = None
        ps_exe, _, _ = find_executables(["powershell", "pwsh"])
        if ps_exe:
            pkg_res = run_safe_command(
                [
                    ps_exe,
                    "-NoProfile",
                    "-Command",
                    "(Get-AppxPackage -Name Microsoft.WindowsTerminal).Version",
                ],
                timeout=4.0,
            )
            if pkg_res.ok and pkg_res.stdout.strip():
                ver = pkg_res.stdout.strip().splitlines()[0]

        # On Windows 11, Microsoft Store AppExecutionAlias wt.exe may exist even if not yet queried via Appx.
        alias_exists = Path(os.path.expandvars(primary)).exists()
        return ToolDetection(
            tool_id=self.tool_id,
            display_name=self.display_name,
            category=self.category,
            installed=alias_exists,
            version=ver,
            executable_path=primary,
            installation_source=found_list[0][1],
            in_path=in_path,
            detected_at=utc_iso(),
            health="available" if ver and in_path else "warning",
            diagnostic_message=(
                f"Windows Terminal {ver} detected."
                if ver
                else "Windows Terminal alias found; package version could not be queried."
            ),
            installations=[
                InstallationInfo(executable_path=p, version=ver, source=s, in_path=ip)
                for p, s, ip in found_list
            ],
            docs_url=self.docs_url,
        )
