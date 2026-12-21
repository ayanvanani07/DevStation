"""Python, pip, uv, Poetry, and virtual environment detection."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from src.integrations.environment.base_detector import (
    BaseToolDetector,
    InstallationInfo,
    ToolDetection,
    find_executables,
    run_safe_command,
    utc_iso,
)

_VERSION_RE = re.compile(r"(\d+\.\d+(?:\.\d+)?)")


def _parse_version(text: str) -> Optional[str]:
    match = _VERSION_RE.search(text or "")
    return match.group(1) if match else None


def _probe_python_executable(exe_path: str, source: str, in_path: bool, label: Optional[str] = None) -> Optional[InstallationInfo]:
    if not Path(exe_path).is_file():
        return None
    res = run_safe_command(
        [exe_path, "-c", "import sys; print(sys.version.split()[0])"],
        timeout=3.5,
    )
    if not res.ok:
        return None
    ver = _parse_version(res.stdout) or res.stdout.strip() or None
    return InstallationInfo(
        executable_path=exe_path,
        version=ver,
        source=source,
        in_path=in_path,
        label=label,
    )


def discover_python_installations(project_paths: Sequence[str] = ()) -> Dict[str, object]:
    """Discover global Python interpreters, Windows py launcher entries, and project venvs."""
    installations: List[InstallationInfo] = []
    seen_norm = set()

    def _add_candidate(exe_path: str, source: str, in_path: bool, label: Optional[str] = None) -> None:
        try:
            resolved = str(Path(exe_path).resolve())
        except OSError:
            resolved = exe_path
        norm = os.path.normcase(os.path.normpath(resolved))
        if norm in seen_norm:
            return
        info = _probe_python_executable(resolved, source, in_path, label=label)
        if info is not None:
            seen_norm.add(norm)
            installations.append(info)

    # 1. Check python and python3 independently (never assume they are identical).
    for cmd_name in ("python", "python3"):
        _, found_list, _ = find_executables([cmd_name])
        for exe_path, source, in_path in found_list:
            _add_candidate(exe_path, source, in_path, label=f"PATH ({cmd_name})")

    # 2. Check Windows Python Launcher `py -0p` if available.
    py_exe, _, py_in_path = find_executables(["py"])
    if py_exe:
        py_list = run_safe_command([py_exe, "-0p"], timeout=3.5)
        if py_list.ok:
            for line in py_list.stdout.splitlines():
                line = line.strip()
                if not line:
                    continue
                # Format examples: "-V:3.13 *        C:\...\python.exe" or "-3.12-64 C:\...\python.exe"
                parts = line.split(None, 1)
                if len(parts) == 2:
                    candidate_path = parts[1].lstrip("* ").strip()
                    if candidate_path and Path(candidate_path).is_file():
                        _add_candidate(candidate_path, "py_launcher", False, label=parts[0])
        else:
            _add_candidate(py_exe, "PATH", py_in_path, label="py launcher")

    # 3. Check common Windows per-user / system Python directories as fallback.
    local_programs = Path(os.path.expandvars(r"%LOCALAPPDATA%\Programs\Python"))
    if local_programs.is_dir():
        for child in sorted(local_programs.iterdir()):
            exe = child / "python.exe"
            if exe.is_file():
                _add_candidate(str(exe), "known_path", False, label=child.name)

    # 4. Inspect registered project virtual environments (read-only).
    virtual_envs: List[Dict[str, object]] = []
    for proj_dir in project_paths:
        root = Path(proj_dir)
        for venv_name in ("venv", ".venv", "agent/venv"):
            venv_dir = root / venv_name
            win_py = venv_dir / "Scripts" / "python.exe"
            posix_py = venv_dir / "bin" / "python"
            venv_py = win_py if win_py.is_file() else (posix_py if posix_py.is_file() else None)
            if venv_py is not None:
                info = _probe_python_executable(
                    str(venv_py.resolve()),
                    "project_venv",
                    False,
                    label=f"{root.name}/{venv_name}",
                )
                virtual_envs.append(
                    {
                        "project_path": str(root),
                        "venv_path": str(venv_dir.resolve()),
                        "executable_path": str(venv_py.resolve()),
                        "version": info.version if info else None,
                    }
                )

    return {
        "installations": installations,
        "virtual_environments": virtual_envs,
    }


class PythonDetector(BaseToolDetector):
    """Detects Python runtime installations without modifying environments."""

    tool_id = "python"
    display_name = "Python"
    category = "language"
    docs_url = "https://docs.python.org/3/"

    def detect(self) -> ToolDetection:
        discovery = discover_python_installations()
        installations: List[InstallationInfo] = discovery["installations"]  # type: ignore[assignment]
        if not installations:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=False,
                health="missing",
                diagnostic_message="No Python interpreter was found on PATH or standard Windows locations.",
                docs_url=self.docs_url,
            )

        primary = installations[0]
        return ToolDetection(
            tool_id=self.tool_id,
            display_name=self.display_name,
            category=self.category,
            installed=True,
            version=primary.version,
            executable_path=primary.executable_path,
            installation_source=primary.source,
            in_path=primary.in_path,
            detected_at=utc_iso(),
            health="available" if primary.version else "warning",
            diagnostic_message=(
                f"Detected {len(installations)} Python installation(s)."
                if len(installations) > 1
                else f"Python {primary.version or 'unknown'} is available."
            ),
            installations=installations,
            details={"multiple_versions": len(installations) > 1},
            docs_url=self.docs_url,
        )


class PipDetector(BaseToolDetector):
    """Detects pip package installer."""

    tool_id = "pip"
    display_name = "pip"
    category = "package_manager"
    docs_url = "https://pip.pypa.io/"

    def detect(self) -> ToolDetection:
        primary, found_list, in_path = find_executables(["pip", "pip3"])
        if primary:
            res = run_safe_command([primary, "--version"], timeout=4.0)
            if res.timed_out:
                return ToolDetection(
                    tool_id=self.tool_id,
                    display_name=self.display_name,
                    category=self.category,
                    installed=True,
                    executable_path=primary,
                    installation_source="PATH",
                    in_path=in_path,
                    health="error",
                    diagnostic_message=res.error or "pip --version timed out.",
                    docs_url=self.docs_url,
                )
            ver = _parse_version(res.combined_output)
            if res.ok and ver:
                return ToolDetection(
                    tool_id=self.tool_id,
                    display_name=self.display_name,
                    category=self.category,
                    installed=True,
                    version=ver,
                    executable_path=primary,
                    installation_source="PATH",
                    in_path=in_path,
                    health="available",
                    diagnostic_message=f"pip {ver} is available on PATH.",
                    installations=[
                        InstallationInfo(executable_path=p, version=ver, source=s, in_path=ip)
                        for p, s, ip in found_list
                    ],
                    docs_url=self.docs_url,
                )

        # Check python -m pip as fallback when pip.exe is not directly on PATH.
        py_exe, _, py_in_path = find_executables(["python", "py"])
        if py_exe:
            res = run_safe_command([py_exe, "-m", "pip", "--version"], timeout=4.0)
            ver = _parse_version(res.combined_output)
            if res.ok and ver:
                return ToolDetection(
                    tool_id=self.tool_id,
                    display_name=self.display_name,
                    category=self.category,
                    installed=True,
                    version=ver,
                    executable_path=py_exe,
                    installation_source="python_module",
                    in_path=py_in_path,
                    health="warning",
                    diagnostic_message=f"pip {ver} is available via `python -m pip`, but `pip` is not directly on PATH.",
                    docs_url=self.docs_url,
                )

        return ToolDetection(
            tool_id=self.tool_id,
            display_name=self.display_name,
            category=self.category,
            installed=False,
            health="missing",
            diagnostic_message="pip was not found on PATH or via Python.",
            docs_url=self.docs_url,
        )
