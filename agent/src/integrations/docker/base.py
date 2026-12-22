"""Shared Docker validation, identifier safety, error classification, and env-redaction helpers."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from src.utils.secret_vault import is_sensitive_key

_IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
_IMAGE_REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/:@-]{0,255}$")
_ALLOWED_EXEC_SHELLS = {"/bin/sh", "/bin/bash", "sh", "bash", "ash", "zsh", "pwsh", "cmd"}


class DockerIntegrationError(RuntimeError):
    """Structured exception raised by Docker adapters and CLI runner."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 400,
        cli_missing: bool = False,
        daemon_unavailable: bool = False,
        permission_denied: bool = False,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.cli_missing = cli_missing
        self.daemon_unavailable = daemon_unavailable
        self.permission_denied = permission_denied


def validate_docker_identifier(value: str, label: str = "identifier") -> str:
    """Validate container ID/name, volume name, network ID/name, or context name safely."""
    cleaned = (value or "").strip()
    if not cleaned:
        raise DockerIntegrationError(f"Docker {label} cannot be empty.", status_code=400)
    if cleaned.startswith("-") or ".." in cleaned or not _IDENTIFIER_RE.match(cleaned):
        raise DockerIntegrationError(
            f"Invalid Docker {label} '{value}'. Allowed characters: A-Z, a-z, 0-9, '.', '_', '-'.",
            status_code=400,
        )
    return cleaned


def validate_image_reference(value: str) -> str:
    """Validate image repository:tag or sha256 digest without option injection."""
    cleaned = (value or "").strip()
    if not cleaned:
        raise DockerIntegrationError("Docker image reference cannot be empty.", status_code=400)
    if cleaned.startswith("-") or ".." in cleaned or not _IMAGE_REF_RE.match(cleaned):
        raise DockerIntegrationError(
            f"Invalid Docker image reference '{value}'.",
            status_code=400,
        )
    return cleaned


def validate_exec_shell(shell: Optional[str]) -> str:
    chosen = (shell or "/bin/sh").strip()
    if chosen not in _ALLOWED_EXEC_SHELLS:
        raise DockerIntegrationError(
            f"Unsupported container shell '{chosen}'. Allowed: {', '.join(sorted(_ALLOWED_EXEC_SHELLS))}",
            status_code=400,
        )
    return chosen


def redact_docker_env_list(raw_env: Any) -> List[Dict[str, Any]]:
    """Mask sensitive environment variables before sending container config to the UI."""
    if not isinstance(raw_env, list):
        return []
    result: List[Dict[str, Any]] = []
    for entry in raw_env:
        text = str(entry or "")
        if "=" in text:
            key, val = text.split("=", 1)
        else:
            key, val = text, ""
        sensitive = is_sensitive_key(key)
        result.append(
            {
                "key": key,
                "value": "••••••••" if sensitive else val,
                "is_sensitive": sensitive,
            }
        )
    return result


def classify_docker_cli_error(stderr: str, returncode: int = 1) -> DockerIntegrationError:
    """Map raw Docker Engine / CLI stderr to actionable DevStation errors."""
    msg = (stderr or "").strip() or f"Docker CLI exited with status {returncode}."
    lower = msg.lower()

    if (
        "permission denied" in lower
        or "access is denied" in lower
        or "got permission denied while trying to connect" in lower
    ):
        return DockerIntegrationError(
            f"Docker daemon permission error: {msg}",
            status_code=403,
            permission_denied=True,
            daemon_unavailable=True,
        )

    if (
        "cannot connect to the docker daemon" in lower
        or "is the docker daemon running" in lower
        or "failed to connect to the docker api" in lower
        or "error during connect" in lower
        or "the system cannot find the file specified" in lower
        or "dockerdesktoplinuxengine" in lower
    ):
        return DockerIntegrationError(
            "Docker Engine / daemon is not running or unreachable. Start Docker Desktop (or your local Docker daemon) and retry.",
            status_code=503,
            daemon_unavailable=True,
        )

    if "no such container" in lower or "no such image" in lower or "no such volume" in lower or "no such network" in lower or "not found" in lower:
        return DockerIntegrationError(msg, status_code=404)

    return DockerIntegrationError(msg, status_code=400)


def split_json_lines_or_array(raw: str) -> List[Dict[str, Any]]:
    """Parse either a JSON array or newline-delimited JSON objects emitted by Docker CLI."""
    import json

    cleaned = (raw or "").strip()
    if not cleaned:
        return []
    if cleaned.startswith("["):
        parsed = json.loads(cleaned)
        return [item for item in parsed if isinstance(item, dict)] if isinstance(parsed, list) else []

    items: List[Dict[str, Any]] = []
    for line in cleaned.splitlines():
        line = line.strip()
        if not line:
            continue
        parsed = json.loads(line)
        if isinstance(parsed, dict):
            items.append(parsed)
    return items
