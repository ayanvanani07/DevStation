"""Code editor detectors (VS Code, Cursor, Visual Studio)."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import List, Optional

from src.integrations.environment.base_detector import (
    BaseToolDetector,
    InstallationInfo,
    ToolDetection,
    find_executables,
    run_safe_command,
    utc_iso,
)

_VER_RE = re.compile(r"(\d+\.\d+\.\d+)")


def _detect_cli_editor(
    tool_id: str,
    display_name: str,
    commands: List[str],
    fallback_paths: List[str],
    docs_url: str,
) -> ToolDetection:
    primary, found_list, in_path = find_executables(commands, fallback_paths=fallback_paths)
    if not primary:
        return ToolDetection(
            tool_id=tool_id,
            display_name=display_name,
            category="editor",
            installed=False,
            health="missing",
            diagnostic_message=f"{display_name} was not detected on PATH or standard install locations.",
            docs_url=docs_url,
        )

    # Prefer CLI shim if found for --version; never launch GUI executable without version flag.
    res = run_safe_command([primary, "--version"], timeout=4.0)
    if res.timed_out:
        return ToolDetection(
            tool_id=tool_id,
            display_name=display_name,
            category="editor",
            installed=True,
            executable_path=primary,
            installation_source=found_list[0][1],
            in_path=in_path,
            health="error",
            diagnostic_message=res.error or f"{display_name} --version timed out.",
            docs_url=docs_url,
        )

    first_line = res.stdout.splitlines()[0].strip() if res.stdout else ""
    match = _VER_RE.search(first_line or res.combined_output)
    ver = match.group(1) if match else (first_line or None)

    return ToolDetection(
        tool_id=tool_id,
        display_name=display_name,
        category="editor",
        installed=True,
        version=ver,
        executable_path=primary,
        installation_source=found_list[0][1],
        in_path=in_path,
        detected_at=utc_iso(),
        health="available" if res.ok and ver else "warning",
        diagnostic_message=(
            f"{display_name} {ver} detected."
            if res.ok and ver
            else f"{display_name} executable found, but version query did not return a standard version."
        ),
        installations=[
            InstallationInfo(executable_path=p, version=ver, source=s, in_path=ip)
            for p, s, ip in found_list
        ],
        docs_url=docs_url,
    )


class VsCodeDetector(BaseToolDetector):
    tool_id = "vscode"
    display_name = "VS Code"
    category = "editor"
    docs_url = "https://code.visualstudio.com/docs"

    def detect(self) -> ToolDetection:
        return _detect_cli_editor(
            tool_id=self.tool_id,
            display_name=self.display_name,
            commands=["code"],
            fallback_paths=[
                r"%LOCALAPPDATA%\Programs\Microsoft VS Code\bin\code.cmd",
                r"%ProgramFiles%\Microsoft VS Code\bin\code.cmd",
            ],
            docs_url=self.docs_url,
        )


class CursorDetector(BaseToolDetector):
    tool_id = "cursor"
    display_name = "Cursor"
    category = "editor"
    docs_url = "https://docs.cursor.com/"

    def detect(self) -> ToolDetection:
        return _detect_cli_editor(
            tool_id=self.tool_id,
            display_name=self.display_name,
            commands=["cursor"],
            fallback_paths=[
                r"%LOCALAPPDATA%\Programs\cursor\resources\app\bin\cursor.cmd",
                r"%ProgramFiles%\Cursor\resources\app\bin\cursor.cmd",
            ],
            docs_url=self.docs_url,
        )


class VisualStudioDetector(BaseToolDetector):
    """Detects Visual Studio IDE safely using Microsoft's vswhere.exe utility."""

    tool_id = "visual_studio"
    display_name = "Visual Studio"
    category = "editor"
    docs_url = "https://learn.microsoft.com/en-us/visualstudio/"

    def detect(self) -> ToolDetection:
        vswhere_candidates = [
            os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"),
            os.path.expandvars(r"%ProgramFiles%\Microsoft Visual Studio\Installer\vswhere.exe"),
        ]
        vswhere_path: Optional[str] = next(
            (p for p in vswhere_candidates if Path(p).is_file()),
            None,
        )
        if not vswhere_path:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=False,
                health="missing",
                diagnostic_message="Visual Studio Installer (vswhere.exe) was not found.",
                docs_url=self.docs_url,
            )

        res = run_safe_command(
            [vswhere_path, "-latest", "-products", "*", "-format", "json"],
            timeout=4.0,
        )
        if not res.ok:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=False,
                health="error",
                diagnostic_message=res.error or "Failed to query Visual Studio installations via vswhere.",
                docs_url=self.docs_url,
            )

        try:
            instances = json.loads(res.stdout or "[]")
        except json.JSONDecodeError:
            instances = []

        if not instances:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=False,
                health="missing",
                diagnostic_message="No Visual Studio IDE installation was reported by vswhere.",
                docs_url=self.docs_url,
            )

        first = instances[0]
        install_path = first.get("productPath") or first.get("installationPath")
        ver = first.get("installationVersion") or first.get("catalog", {}).get("productDisplayVersion")
        display = first.get("displayName") or "Visual Studio"

        return ToolDetection(
            tool_id=self.tool_id,
            display_name=self.display_name,
            category=self.category,
            installed=True,
            version=ver,
            executable_path=install_path,
            installation_source="vswhere",
            in_path=False,
            detected_at=utc_iso(),
            health="available",
            diagnostic_message=f"{display} ({ver or 'installed'}) detected via vswhere.",
            installations=[
                InstallationInfo(
                    executable_path=str(inst.get("productPath") or inst.get("installationPath") or ""),
                    version=inst.get("installationVersion"),
                    source="vswhere",
                    in_path=False,
                    label=inst.get("displayName"),
                )
                for inst in instances
            ],
            docs_url=self.docs_url,
        )
