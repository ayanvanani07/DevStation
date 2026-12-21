"""Base detector primitives, safe subprocess runner, and normalized result structures."""

from __future__ import annotations

import os
import shutil
import subprocess
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple


def utc_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


@dataclass
class CommandResult:
    """Captured output and status from a controlled subprocess execution."""

    ok: bool
    returncode: Optional[int]
    stdout: str
    stderr: str
    timed_out: bool = False
    permission_denied: bool = False
    not_found: bool = False
    error: Optional[str] = None

    @property
    def combined_output(self) -> str:
        parts = [p.strip() for p in (self.stdout, self.stderr) if p and p.strip()]
        return "\n".join(parts)


@dataclass
class InstallationInfo:
    """Single detected executable installation for a tool."""

    executable_path: str
    version: Optional[str] = None
    source: str = "PATH"
    in_path: bool = True
    label: Optional[str] = None


@dataclass
class ToolDetection:
    """Normalized detection result returned by all environment detectors."""

    tool_id: str
    display_name: str
    category: str
    installed: bool
    version: Optional[str] = None
    executable_path: Optional[str] = None
    installation_source: str = "none"
    in_path: bool = False
    detected_at: str = field(default_factory=utc_iso)
    health: str = "missing"  # available | warning | missing | error | unknown
    diagnostic_message: str = ""
    installations: List[InstallationInfo] = field(default_factory=list)
    details: Dict[str, Any] = field(default_factory=dict)
    docs_url: Optional[str] = None


def run_safe_command(
    args: Sequence[str],
    timeout: float = 4.0,
    max_output_chars: int = 8192,
) -> CommandResult:
    """Execute a command argument list safely without shell interpolation."""
    cmd_list = [str(arg) for arg in args]
    try:
        completed = subprocess.run(
            cmd_list,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
            encoding="utf-8",
            errors="replace",
        )
        stdout = (completed.stdout or "")[:max_output_chars].strip()
        stderr = (completed.stderr or "")[:max_output_chars].strip()
        return CommandResult(
            ok=completed.returncode == 0,
            returncode=completed.returncode,
            stdout=stdout,
            stderr=stderr,
        )
    except subprocess.TimeoutExpired:
        return CommandResult(
            ok=False,
            returncode=None,
            stdout="",
            stderr="",
            timed_out=True,
            error=f"Command timed out after {timeout:.1f}s.",
        )
    except PermissionError as exc:
        return CommandResult(
            ok=False,
            returncode=None,
            stdout="",
            stderr="",
            permission_denied=True,
            error=f"Permission denied executing command: {exc}",
        )
    except FileNotFoundError as exc:
        return CommandResult(
            ok=False,
            returncode=None,
            stdout="",
            stderr="",
            not_found=True,
            error=f"Executable not found: {exc}",
        )
    except OSError as exc:
        return CommandResult(
            ok=False,
            returncode=None,
            stdout="",
            stderr="",
            error=f"OS error running command: {exc}",
        )


def find_executables(
    commands: Sequence[str],
    fallback_paths: Sequence[str] = (),
) -> Tuple[Optional[str], List[Tuple[str, str, bool]], bool]:
    """Locate executables via PATH first, then known installation paths.

    Returns (primary_executable, [(path, source, in_path), ...], primary_in_path).
    """
    discovered: List[Tuple[str, str, bool]] = []
    seen_norm = set()

    for cmd in commands:
        found = shutil.which(cmd)
        if found:
            resolved = str(Path(found).resolve())
            norm = os.path.normcase(os.path.normpath(resolved))
            if norm not in seen_norm and Path(resolved).is_file():
                seen_norm.add(norm)
                discovered.append((resolved, "PATH", True))

    for raw in fallback_paths:
        expanded = os.path.expandvars(raw)
        candidate = Path(expanded)
        if candidate.is_file():
            resolved = str(candidate.resolve())
            norm = os.path.normcase(os.path.normpath(resolved))
            if norm not in seen_norm:
                seen_norm.add(norm)
                discovered.append((resolved, "known_path", False))

    if not discovered:
        return None, [], False

    primary_path, _, primary_in_path = discovered[0]
    return primary_path, discovered, primary_in_path


class BaseToolDetector(ABC):
    """Abstract base class for modular tool detectors."""

    tool_id: str
    display_name: str
    category: str
    docs_url: Optional[str] = None

    @abstractmethod
    def detect(self) -> ToolDetection:
        """Inspect host environment and return a normalized ToolDetection."""
