"""Safe Git CLI subprocess runner using argument arrays and bounded output."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Sequence

from src.integrations.git.git_errors import GitUnavailableError, redact_git_text


@dataclass
class GitCommandResult:
    """Structured result from executing a Git CLI command."""

    ok: bool
    returncode: Optional[int]
    stdout: str
    stderr: str
    timed_out: bool = False
    truncated: bool = False
    not_installed: bool = False

    @property
    def error_message(self) -> str:
        text = self.stderr.strip() or self.stdout.strip() or "Git command failed."
        return redact_git_text(text)


def check_git_cli() -> dict:
    """Check whether Git CLI is installed on PATH and responsive."""
    git_exe = shutil.which("git")
    if not git_exe:
        return {"available": False, "executable": None, "version": None}
    try:
        proc = subprocess.run(
            [git_exe, "--version"],
            capture_output=True,
            text=True,
            timeout=4.0,
            shell=False,
            encoding="utf-8",
            errors="replace",
        )
        ver = proc.stdout.strip().replace("git version ", "") if proc.returncode == 0 else None
        return {"available": proc.returncode == 0, "executable": git_exe, "version": ver}
    except (OSError, subprocess.SubprocessError):
        return {"available": False, "executable": git_exe, "version": None}


def run_git(
    repo_root: Path,
    args: Sequence[str],
    timeout: float = 12.0,
    max_output_chars: int = 300_000,
    binary_safe: bool = False,
) -> GitCommandResult:
    """Execute `git -C <repo_root> <args...>` safely without shell interpolation."""
    git_exe = shutil.which("git")
    if not git_exe:
        raise GitUnavailableError()

    cmd = [git_exe, "-C", str(repo_root), *[str(a) for a in args]]
    try:
        completed = subprocess.run(
            cmd,
            capture_output=True,
            timeout=timeout,
            shell=False,
        )
    except subprocess.TimeoutExpired:
        return GitCommandResult(
            ok=False,
            returncode=None,
            stdout="",
            stderr=f"Git command timed out after {timeout:.1f}s.",
            timed_out=True,
        )
    except FileNotFoundError as exc:
        raise GitUnavailableError() from exc
    except OSError as exc:
        return GitCommandResult(
            ok=False,
            returncode=None,
            stdout="",
            stderr=f"Unable to run Git: {exc}",
        )

    raw_out = completed.stdout or b""
    raw_err = completed.stderr or b""
    truncated = len(raw_out) > max_output_chars

    if truncated and not binary_safe:
        raw_out = raw_out[:max_output_chars]

    stdout = raw_out.decode("utf-8", errors="replace")
    stderr = redact_git_text(raw_err.decode("utf-8", errors="replace"))

    return GitCommandResult(
        ok=completed.returncode == 0,
        returncode=completed.returncode,
        stdout=stdout,
        stderr=stderr,
        truncated=truncated,
    )
