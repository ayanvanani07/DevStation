"""Shared filesystem config scanning and bounded version-probe helpers."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

_VERSION_RE = re.compile(r"v?(\d+\.\d+(?:\.\d+)?(?:[-+][A-Za-z0-9.]+)?)")


def existing_config_files(project_root: Path, candidates: List[str]) -> List[str]:
    """Return relative names of candidate config files that exist in project_root."""
    found: List[str] = []
    for name in candidates:
        p = project_root / name
        if p.exists() and p.is_file():
            found.append(name)
    return found


def find_node_bin(project_root: Path, binary_name: str) -> Tuple[Optional[str], str]:
    """Locate a Node CLI tool in project node_modules/.bin first, then global PATH."""
    bin_dir = project_root / "node_modules" / ".bin"
    if bin_dir.is_dir():
        exts = [".cmd", ".exe", ".ps1", ""] if os.name == "nt" else [""]
        for ext in exts:
            candidate = bin_dir / f"{binary_name}{ext}"
            if candidate.is_file():
                return str(candidate.resolve()), "project"

    global_exe = shutil.which(binary_name)
    if global_exe:
        return str(Path(global_exe).resolve()), "global"
    return None, "missing"


def find_python_env_executables(project_root: Path) -> List[Path]:
    """Find project-local Python virtual environment bin/Scripts folders without executing anything."""
    dirs: List[Path] = []
    for env_name in (".venv", "venv", "env"):
        env_dir = project_root / env_name
        if not env_dir.is_dir():
            continue
        scripts = env_dir / ("Scripts" if os.name == "nt" else "bin")
        if scripts.is_dir():
            dirs.append(scripts)
    return dirs


def find_python_tool(project_root: Path, binary_name: str) -> Tuple[Optional[str], str]:
    """Locate a Python tool inside project venv first, then global PATH."""
    exts = [".exe", ".cmd", ""] if os.name == "nt" else [""]
    for scripts_dir in find_python_env_executables(project_root):
        for ext in exts:
            candidate = scripts_dir / f"{binary_name}{ext}"
            if candidate.is_file():
                return str(candidate.resolve()), "project"

    global_exe = shutil.which(binary_name)
    if global_exe:
        return str(Path(global_exe).resolve()), "global"
    return None, "missing"


def probe_tool_version(
    executable: str,
    args: Optional[List[str]] = None,
    cwd: Optional[Path] = None,
    timeout: int = 4,
) -> Tuple[Optional[str], Optional[str]]:
    """Run a safe read-only `--version` style command to confirm availability and extract version."""
    cmd = [executable, *(args or ["--version"])]
    try:
        res = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd and cwd.is_dir() else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            shell=False,
        )
    except subprocess.TimeoutExpired:
        return None, f"Version probe timed out after {timeout}s."
    except OSError as exc:
        return None, f"Executable could not run: {exc}"

    combined = f"{res.stdout}\n{res.stderr}".strip()
    if res.returncode != 0 and not combined:
        return None, f"Exited with code {res.returncode}."
    match = _VERSION_RE.search(combined)
    version = match.group(1) if match else (combined.splitlines()[0][:64] if combined else None)
    return version, None


def extract_relevant_scripts(scripts: Dict[str, str], keywords: List[str]) -> List[str]:
    """Filter package.json/composer scripts mentioning a tool cleanly."""
    matched: List[str] = []
    for name, body in scripts.items():
        if not isinstance(body, str):
            continue
        low = body.lower()
        if any(kw in low for kw in keywords):
            matched.append(name)
    return matched
