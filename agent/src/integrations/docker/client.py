"""Centralized, argument-array Docker & Compose CLI execution client with timeouts and test overrides."""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional

from src.integrations.docker.base import DockerIntegrationError, classify_docker_cli_error


@dataclass
class DockerCmdResult:
    returncode: int
    stdout: str
    stderr: str
    timed_out: bool = False
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.timed_out and self.error is None


CommandRunnerFn = Callable[[List[str], Optional[str], float], DockerCmdResult]
_RUNNER_OVERRIDE: Optional[CommandRunnerFn] = None


def set_docker_command_runner(runner: Optional[CommandRunnerFn]) -> None:
    """Override subprocess runner in tests without mutating user containers or Docker Engine."""
    global _RUNNER_OVERRIDE
    _RUNNER_OVERRIDE = runner


def find_docker_executable() -> Optional[str]:
    found = shutil.which("docker")
    if found:
        return found
    fallback = os.path.expandvars(r"%ProgramFiles%\Docker\Docker\resources\bin\docker.exe")
    if os.path.isfile(fallback):
        return fallback
    return None


def _default_subprocess_runner(
    args: List[str], cwd: Optional[str], timeout: float
) -> DockerCmdResult:
    try:
        proc = subprocess.run(
            args,
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            shell=False,
        )
        return DockerCmdResult(
            returncode=proc.returncode,
            stdout=proc.stdout or "",
            stderr=proc.stderr or "",
        )
    except subprocess.TimeoutExpired:
        return DockerCmdResult(
            returncode=124,
            stdout="",
            stderr="",
            timed_out=True,
            error=f"Docker command timed out after {timeout:.1f}s.",
        )
    except FileNotFoundError:
        return DockerCmdResult(
            returncode=127,
            stdout="",
            stderr="",
            error="Docker executable not found on system.",
        )
    except PermissionError as exc:
        return DockerIntegrationError(str(exc), status_code=403, permission_denied=True)  # type: ignore[return-value]
    except OSError as exc:
        return DockerCmdResult(returncode=1, stdout="", stderr=str(exc), error=str(exc))


class DockerCliClient:
    """Executes allowlisted Docker and Compose subcommands via argument lists."""

    def resolve_executable(self) -> str:
        if _RUNNER_OVERRIDE is not None:
            return "docker"
        exe = find_docker_executable()
        if not exe:
            raise DockerIntegrationError(
                "Docker CLI is not installed or not found on PATH.",
                status_code=503,
                cli_missing=True,
                daemon_unavailable=True,
            )
        return exe

    def run_raw(
        self,
        subargs: List[str],
        *,
        cwd: Optional[Path] = None,
        timeout: float = 15.0,
    ) -> DockerCmdResult:
        exe = self.resolve_executable()
        args = [exe, *subargs]
        runner = _RUNNER_OVERRIDE or _default_subprocess_runner
        res = runner(args, str(cwd) if cwd else None, timeout)
        if res.timed_out:
            raise DockerIntegrationError(
                res.error or f"Docker command timed out after {timeout:.1f}s.",
                status_code=504,
            )
        return res

    def run_checked(
        self,
        subargs: List[str],
        *,
        cwd: Optional[Path] = None,
        timeout: float = 15.0,
    ) -> str:
        res = self.run_raw(subargs, cwd=cwd, timeout=timeout)
        if res.error:
            raise DockerIntegrationError(res.error, status_code=503, cli_missing=True)
        if res.returncode != 0:
            raise classify_docker_cli_error(res.stderr or res.stdout, res.returncode)
        return res.stdout


docker_client = DockerCliClient()
