"""Security utilities for validating project roots, preventing path traversal, and hiding secrets."""

import os
from pathlib import Path
from typing import Set, Tuple

_SENSITIVE_EXACT_NAMES: Set[str] = {
    ".env",
    ".npmrc",
    ".pypirc",
    ".netrc",
    "id_rsa",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
    "secrets.json",
    "secrets.yaml",
    "secrets.yml",
    "credentials.json",
}

_SENSITIVE_EXTENSIONS: Set[str] = {
    ".pem",
    ".key",
    ".pfx",
    ".p12",
    ".crt",
    ".cer",
    ".der",
    ".kdbx",
    ".db",
    ".sqlite",
    ".sqlite3",
}


class PathValidationError(ValueError):
    """Raised when a supplied filesystem path is invalid, inaccessible, or unsafe."""


def normalize_path_key(path: Path) -> str:
    """Return a canonical OS-normalized string for case-safe duplicate comparison."""
    return os.path.normcase(os.path.normpath(str(path.resolve())))


def _disallowed_system_roots() -> Set[str]:
    """Build normalized paths that must never be registered as project directories."""
    candidates = {
        Path.home(),
        Path("/"),
        Path("/bin"),
        Path("/sbin"),
        Path("/usr"),
        Path("/etc"),
        Path("/var"),
        Path("/System"),
        Path("/Library"),
    }

    for env_key in ("SystemRoot", "WINDIR", "ProgramFiles", "ProgramFiles(x86)", "ProgramData"):
        val = os.environ.get(env_key)
        if val:
            candidates.add(Path(val))

    return {normalize_path_key(p) for p in candidates if p.exists()}


def validate_project_directory(raw_path: str) -> Tuple[Path, str]:
    """Validate an existing, accessible, non-system directory for project registration."""
    cleaned = (raw_path or "").strip()
    if not cleaned:
        raise PathValidationError("Project directory path cannot be empty.")

    try:
        resolved = Path(cleaned).expanduser().resolve()
    except OSError as exc:
        raise PathValidationError(f"Invalid project path: {exc}") from exc

    if not resolved.exists():
        raise PathValidationError(f"Project directory does not exist: {resolved}")
    if not resolved.is_dir():
        raise PathValidationError(f"Path is not a directory: {resolved}")

    # Reject drive roots (e.g. C:\ or /) and critical OS directories.
    if resolved == resolved.parent:
        raise PathValidationError("Cannot register a filesystem drive root as a project.")

    norm_key = normalize_path_key(resolved)
    if norm_key in _disallowed_system_roots():
        raise PathValidationError(
            f"Cannot register protected system or user-root directory: {resolved}"
        )

    try:
        with os.scandir(resolved) as it:
            next(it, None)
    except PermissionError as exc:
        raise PathValidationError(f"Directory is not accessible: {resolved}") from exc
    except OSError as exc:
        raise PathValidationError(f"Unable to read directory {resolved}: {exc}") from exc

    return resolved, norm_key


def resolve_safe_subpath(project_root: Path, relative_path: str = "") -> Path:
    """Resolve a relative path strictly inside a registered project root."""
    root_resolved = project_root.resolve()
    rel = (relative_path or "").strip().replace("\\", "/")
    if not rel or rel == ".":
        return root_resolved

    rel_path = Path(rel)
    if rel_path.is_absolute() or ".." in rel_path.parts:
        raise PathValidationError("Path traversal outside the registered project root is forbidden.")

    candidate = (root_resolved / rel_path).resolve()
    if not candidate.is_relative_to(root_resolved):
        raise PathValidationError("Resolved path escapes the registered project directory.")

    return candidate


def is_sensitive_filename(filename: str) -> bool:
    """Return True if a filename likely contains credentials, keys, or local secrets."""
    lower = filename.lower()
    if lower in {".env.example", ".env.sample", ".env.template"}:
        return False
    if lower in _SENSITIVE_EXACT_NAMES:
        return True
    if lower.startswith(".env."):
        return True
    if any(lower.endswith(ext) for ext in _SENSITIVE_EXTENSIONS):
        return True
    if "secret" in lower or "credential" in lower or "private_key" in lower:
        return True
    return False
