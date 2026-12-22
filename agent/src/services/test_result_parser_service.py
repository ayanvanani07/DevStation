"""Service normalizing structured and raw outputs from real test runs."""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Tuple

from src.integrations.quality.parsers import (
    ParsedTestResult,
    parse_junit_xml,
    parse_vitest_jest_json,
)


def evaluate_test_execution(
    exit_code: Optional[int],
    timed_out: bool,
    canceled: bool,
    stdout: str,
    stderr: str,
    junit_xml_text: Optional[str] = None,
    vitest_json_text: Optional[str] = None,
    project_root: Optional[Path] = None,
) -> Tuple[str, ParsedTestResult, str]:
    """Combine exit status, output presence, and structured reports into canonical status and counts."""
    parsed = ParsedTestResult(parsed_available=False)

    if vitest_json_text:
        parsed = parse_vitest_jest_json(vitest_json_text, project_root=project_root)
    elif junit_xml_text:
        parsed = parse_junit_xml(junit_xml_text)

    updated_stderr = stderr or ""

    if canceled:
        return "Canceled", parsed, updated_stderr
    if timed_out:
        return "Error", parsed, updated_stderr
    if exit_code is None:
        return "Error", parsed, updated_stderr

    # Never interpret completely silent empty execution without structured report as Passed
    if not parsed.parsed_available and not stdout.strip() and not updated_stderr.strip():
        note = "Test process produced empty output and no structured report; marked Unknown rather than Passed."
        updated_stderr = note
        return "Unknown", parsed, updated_stderr

    if parsed.parsed_available:
        if (parsed.failed_tests or 0) > 0 or exit_code != 0:
            return "Failed", parsed, updated_stderr
        return "Passed", parsed, updated_stderr

    return ("Passed" if exit_code == 0 else "Failed"), parsed, updated_stderr
