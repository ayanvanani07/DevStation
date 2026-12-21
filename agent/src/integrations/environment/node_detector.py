"""Node.js runtime and package/version manager detection."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Dict, List, Optional

from src.integrations.environment.base_detector import (
    BaseToolDetector,
    InstallationInfo,
    ToolDetection,
    find_executables,
    run_safe_command,
    utc_iso,
)

_VERSION_RE = re.compile(r"v?(\d+\.\d+\.\d+)")


def _extract_version(text: str) -> Optional[str]:
    match = _VERSION_RE.search(text or "")
    return match.group(1) if match else None


def detect_node_version_managers() -> List[Dict[str, object]]:
    """Detect nvm-windows, fnm, and Volta without altering PATH or active versions."""
    managers: List[Dict[str, object]] = []

    nvm_exe, _, _ = find_executables(["nvm"])
    nvm_home = os.environ.get("NVM_HOME")
    if nvm_exe or (nvm_home and Path(nvm_home).is_dir()):
        ver = None
        installed_versions: List[str] = []
        if nvm_exe:
            v_res = run_safe_command([nvm_exe, "version"], timeout=3.0)
            if v_res.ok:
                ver = _extract_version(v_res.combined_output) or v_res.stdout.strip()
            list_res = run_safe_command([nvm_exe, "list"], timeout=3.0)
            if list_res.ok:
                installed_versions = [
                    line.strip() for line in list_res.stdout.splitlines() if line.strip()
                ]
        managers.append(
            {
                "name": "nvm-windows",
                "executable": nvm_exe or nvm_home,
                "version": ver,
                "managed_versions": installed_versions,
            }
        )

    fnm_exe, _, _ = find_executables(["fnm"])
    if fnm_exe:
        v_res = run_safe_command([fnm_exe, "--version"], timeout=3.0)
        list_res = run_safe_command([fnm_exe, "list"], timeout=3.0)
        managers.append(
            {
                "name": "fnm",
                "executable": fnm_exe,
                "version": _extract_version(v_res.combined_output) if v_res.ok else None,
                "managed_versions": [
                    line.strip() for line in list_res.stdout.splitlines() if line.strip()
                ]
                if list_res.ok
                else [],
            }
        )

    volta_exe, _, _ = find_executables(
        ["volta"],
        fallback_paths=[r"%LOCALAPPDATA%\Volta\volta.exe"],
    )
    if volta_exe:
        v_res = run_safe_command([volta_exe, "--version"], timeout=3.0)
        managers.append(
            {
                "name": "Volta",
                "executable": volta_exe,
                "version": _extract_version(v_res.combined_output) if v_res.ok else None,
                "managed_versions": [],
            }
        )

    return managers


class NodeDetector(BaseToolDetector):
    """Detects Node.js runtime installations and associated version managers."""

    tool_id = "node"
    display_name = "Node.js"
    category = "language"
    docs_url = "https://nodejs.org/docs/"

    def detect(self) -> ToolDetection:
        primary, found_list, in_path = find_executables(
            ["node"],
            fallback_paths=[
                r"%ProgramFiles%\nodejs\node.exe",
                r"%LOCALAPPDATA%\Programs\nodejs\node.exe",
            ],
        )
        managers = detect_node_version_managers()

        if not primary:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=False,
                health="missing",
                diagnostic_message="Node.js executable was not found on PATH or standard install folders.",
                details={"version_managers": managers},
                docs_url=self.docs_url,
            )

        res = run_safe_command([primary, "--version"], timeout=3.5)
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
                diagnostic_message=res.error or "Node.js version check timed out.",
                details={"version_managers": managers},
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
                diagnostic_message=res.error or res.combined_output or "Node.js version probe failed.",
                details={"version_managers": managers},
                docs_url=self.docs_url,
            )

        ver = _extract_version(res.combined_output)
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
            diagnostic_message=(
                f"Node.js {ver} is available."
                if ver and in_path
                else "Node.js found outside PATH or version output was unrecognized."
            ),
            installations=[
                InstallationInfo(executable_path=p, version=ver, source=s, in_path=ip)
                for p, s, ip in found_list
            ],
            details={"version_managers": managers},
            docs_url=self.docs_url,
        )
