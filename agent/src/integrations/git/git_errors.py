"""Git validation, credential redaction, and domain exception types."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlparse, urlunparse

from src.utils.path_security import PathValidationError, resolve_safe_subpath

_REF_INVALID_RE = re.compile(r"[\x00-\x1f\x7f~^:?*\[\\\s]")
_REMOTE_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_URL_CREDS_RE = re.compile(r"(https?://)([^/@\s]+)@", re.IGNORECASE)
_COMMIT_HASH_RE = re.compile(r"^[0-9a-fA-F]{4,64}$")


class GitIntegrationError(RuntimeError):
    """Base error for Git CLI integration failures."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class GitUnavailableError(GitIntegrationError):
    """Raised when Git CLI is missing or unusable."""

    def __init__(self, message: str = "Git CLI is not installed or unavailable on PATH.") -> None:
        super().__init__(message, status_code=503)


class InvalidRepositoryError(GitIntegrationError):
    """Raised when a target directory is missing or not a valid Git work tree."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=400)


class GitCommandError(GitIntegrationError):
    """Raised when a Git CLI command fails or times out."""

    def __init__(self, message: str, returncode: int | None = None, status_code: int = 400) -> None:
        super().__init__(redact_git_text(message), status_code=status_code)
        self.returncode = returncode


def redact_git_url(url: str) -> str:
    """Strip embedded username/password/token credentials from HTTP/HTTPS remote URLs."""
    raw = (url or "").strip()
    if not raw:
        return raw
    try:
        parsed = urlparse(raw)
        if parsed.scheme in ("http", "https") and parsed.netloc and "@" in parsed.netloc:
            host_part = parsed.netloc.split("@", 1)[1]
            return urlunparse(parsed._replace(netloc=f"[REDACTED]@{host_part}"))
    except ValueError:
        pass
    return _URL_CREDS_RE.sub(r"\1[REDACTED]@", raw)


def redact_git_text(text: str) -> str:
    """Redact any embedded HTTP(S) credentials appearing in Git stderr/stdout output."""
    if not text:
        return ""
    return _URL_CREDS_RE.sub(r"\1[REDACTED]@", text)


def validate_git_ref_name(name: str, label: str = "branch") -> str:
    """Validate a branch or tag name against Git rules and option-injection attempts."""
    cleaned = (name or "").strip()
    if not cleaned:
        raise GitIntegrationError(f"The {label} name cannot be empty.")
    if cleaned.startswith("-") or cleaned.startswith("/") or cleaned.endswith("/"):
        raise GitIntegrationError(f"Invalid {label} name: '{cleaned}'.")
    if ".." in cleaned or "@{" in cleaned or cleaned.endswith(".lock") or "//" in cleaned:
        raise GitIntegrationError(f"Invalid {label} name: '{cleaned}'.")
    if _REF_INVALID_RE.search(cleaned):
        raise GitIntegrationError(f"Invalid characters in {label} name: '{cleaned}'.")
    return cleaned


def validate_remote_name(name: str) -> str:
    """Validate a Git remote alias."""
    cleaned = (name or "").strip()
    if not cleaned or cleaned.startswith("-") or not _REMOTE_NAME_RE.match(cleaned):
        raise GitIntegrationError(f"Invalid remote name: '{cleaned}'.")
    return cleaned


def validate_remote_url(url: str) -> str:
    """Validate a remote URL (HTTPS, HTTP, SSH, or local git path) safely."""
    cleaned = (url or "").strip()
    if not cleaned or cleaned.startswith("-") or any(ch in cleaned for ch in ("\n", "\r", "\x00")):
        raise GitIntegrationError("Invalid remote repository URL.")
    return cleaned


def validate_commit_ref(ref: str) -> str:
    """Validate a commit hash or safe ref target."""
    cleaned = (ref or "").strip()
    if _COMMIT_HASH_RE.match(cleaned):
        return cleaned
    return validate_git_ref_name(cleaned, label="commit reference")


def validate_repo_relative_path(repo_root: Path, rel_path: str) -> str:
    """Ensure a file path stays strictly inside the validated repository root."""
    cleaned = (rel_path or "").strip()
    if not cleaned:
        raise GitIntegrationError("File path cannot be empty.")
    try:
        resolved = resolve_safe_subpath(repo_root, cleaned)
    except PathValidationError as exc:
        raise GitIntegrationError(str(exc), status_code=403) from exc
    return resolved.relative_to(repo_root.resolve()).as_posix()
