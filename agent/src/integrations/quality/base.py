"""Shared types, validation helpers, and redaction utilities for Phase 10 Quality integration."""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from src.utils.path_security import PathValidationError, resolve_safe_subpath

TEST_STATUSES = ("Queued", "Running", "Passed", "Failed", "Canceled", "Error", "Unknown")
FINDING_SEVERITIES = ("Error", "Warning", "Information", "Unknown")
QUALITY_HEALTH_STATUSES = ("Healthy", "Needs Attention", "Failing", "Not Checked")

MAX_OUTPUT_CHARS = 128_000
MAX_STORED_RUNS_PER_PROJECT = 100

_SHELL_META_RE = re.compile(r"[;&|`$><\r\n]")
_SELECTOR_RE = re.compile(r"^[A-Za-z0-9_.:/\-\s\[\]=,]+$")
_SENSITIVE_ASSIGN_RE = re.compile(
    r"(?i)\b([A-Z0-9_]*(?:PASSWORD|PASSWD|SECRET|TOKEN|API_KEY|APIKEY|PRIVATE_KEY|ACCESS_KEY)[A-Z0-9_]*)\s*=\s*(['\"]?)[^\s'\"]+\2"
)
_BEARER_RE = re.compile(r"(?i)\b(Bearer|Basic)\s+[A-Za-z0-9\-._~+/]+=*")
_URL_CRED_RE = re.compile(r"(https?://)([^/\s:@]+):([^/\s@]+)@")


class QualityIntegrationError(RuntimeError):
    """Structured error raised by quality tool detection, execution, or parsing."""

    def __init__(self, message: str, status_code: int = 400, code: str = "quality_error") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


@dataclass
class DetectedQualityTool:
    """Normalized record of a discovered or missing testing/quality tool."""

    tool_id: str
    name: str
    ecosystem: str
    category: str  # testing | linting | formatting | typechecking | coverage
    installed: bool
    scope: str = "missing"  # project | global | missing
    executable_path: Optional[str] = None
    version: Optional[str] = None
    config_files: List[str] = field(default_factory=list)
    available_scripts: List[str] = field(default_factory=list)
    diagnostic: Optional[str] = None
    supports_file_target: bool = True
    supports_test_selector: bool = False
    supports_coverage: bool = False

    def to_dict(self) -> Dict[str, object]:
        return {
            "tool_id": self.tool_id,
            "name": self.name,
            "ecosystem": self.ecosystem,
            "category": self.category,
            "installed": self.installed,
            "scope": self.scope,
            "executable_path": self.executable_path,
            "version": self.version,
            "config_files": list(self.config_files),
            "available_scripts": list(self.available_scripts),
            "diagnostic": self.diagnostic,
            "supports_file_target": self.supports_file_target,
            "supports_test_selector": self.supports_test_selector,
            "supports_coverage": self.supports_coverage,
        }


def redact_quality_output(text: Optional[str]) -> str:
    """Redact credentials, tokens, and inline URL passwords from command output."""
    if not text:
        return ""
    masked = _URL_CRED_RE.sub(r"\1[REDACTED]@".replace("\\1", r"\1"), text)
    masked = _BEARER_RE.sub(r"\1 [REDACTED]", masked)
    masked = _SENSITIVE_ASSIGN_RE.sub(r"\1=[REDACTED]", masked)
    return masked


def truncate_output(text: str, max_chars: int = MAX_OUTPUT_CHARS) -> tuple[str, bool]:
    """Bound stored stdout/stderr excerpts cleanly without dropping the tail diagnostics."""
    if len(text) <= max_chars:
        return text, False
    half = max_chars // 2
    clipped = (
        text[:half]
        + f"\n... [TRUNCATED {len(text) - max_chars} characters by DevStation retention policy] ...\n"
        + text[-half:]
    )
    return clipped, True


def validate_target_subpath(project_root: Path, target_path: Optional[str]) -> Optional[str]:
    """Validate an optional relative file/folder target strictly within the registered project root."""
    if not target_path or not target_path.strip():
        return None
    cleaned = target_path.strip()
    try:
        resolved = resolve_safe_subpath(project_root, cleaned)
    except PathValidationError as exc:
        raise QualityIntegrationError(str(exc), status_code=400, code="path_traversal_blocked") from exc
    if not resolved.exists():
        raise QualityIntegrationError(
            f"Target path does not exist inside project: {cleaned}",
            status_code=400,
            code="target_not_found",
        )
    return str(resolved.relative_to(project_root.resolve())).replace("\\", "/")


def validate_test_selector(selector: Optional[str]) -> Optional[str]:
    """Validate a test filter / node selector string against shell injection characters."""
    if not selector or not selector.strip():
        return None
    cleaned = selector.strip()
    if len(cleaned) > 200 or _SHELL_META_RE.search(cleaned) or not _SELECTOR_RE.match(cleaned):
        raise QualityIntegrationError(
            "Test selector contains unsupported or unsafe characters.",
            status_code=400,
            code="invalid_selector",
        )
    return cleaned


def parse_safe_command_tokens(
    raw_command: str,
    allowed_executables: List[str],
) -> List[str]:
    """Parse a custom command string into argument tokens and enforce tool allowlisting."""
    cleaned = (raw_command or "").strip()
    if not cleaned:
        raise QualityIntegrationError("Custom command cannot be empty.", status_code=400)
    if _SHELL_META_RE.search(cleaned):
        raise QualityIntegrationError(
            "Shell metacharacters (;, &, |, >, <, $, `) are forbidden in quality commands.",
            status_code=400,
            code="unsafe_command",
        )
    try:
        tokens = shlex.split(cleaned, posix=False)
    except ValueError as exc:
        raise QualityIntegrationError(f"Malformed command syntax: {exc}", status_code=400) from exc
    if not tokens:
        raise QualityIntegrationError("Custom command cannot be empty.", status_code=400)

    head_name = Path(tokens[0].strip('"').strip("'")).name.lower()
    if head_name.endswith((".exe", ".cmd", ".bat")):
        head_base = head_name.rsplit(".", 1)[0]
    else:
        head_base = head_name

    allowed_normalized = {item.lower() for item in allowed_executables}
    if head_name not in allowed_normalized and head_base not in allowed_normalized:
        raise QualityIntegrationError(
            f"Executable '{head_name}' is not an allowed detected quality tool for this project.",
            status_code=400,
            code="unrecognized_command_tool",
        )
    return [tok.strip('"') if tok.startswith('"') and tok.endswith('"') else tok for tok in tokens]
