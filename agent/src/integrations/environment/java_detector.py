"""Java runtime, Maven, and Gradle build tool detectors."""

from __future__ import annotations

import re
from typing import Optional

from src.integrations.environment.base_detector import (
    BaseToolDetector,
    InstallationInfo,
    ToolDetection,
    find_executables,
    run_safe_command,
    utc_iso,
)

_JAVA_VER_RE = re.compile(r'version\s+"([^"]+)"|(\d+\.\d+\.\d+)')


def _parse_java_version(output: str) -> Optional[str]:
    match = _JAVA_VER_RE.search(output or "")
    if not match:
        return None
    return match.group(1) or match.group(2)


class JavaDetector(BaseToolDetector):
    tool_id = "java"
    display_name = "Java"
    category = "language"
    docs_url = "https://docs.oracle.com/en/java/"

    def detect(self) -> ToolDetection:
        primary, found_list, in_path = find_executables(
            ["java"],
            fallback_paths=[r"%JAVA_HOME%\bin\java.exe"],
        )
        if not primary:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=False,
                health="missing",
                diagnostic_message="Java executable was not found on PATH or JAVA_HOME.",
                docs_url=self.docs_url,
            )

        res = run_safe_command([primary, "-version"], timeout=4.0)
        if res.timed_out or not res.ok:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=True,
                executable_path=primary,
                installation_source=found_list[0][1],
                in_path=in_path,
                health="error",
                diagnostic_message=res.error or res.combined_output or "Failed to query Java version.",
                docs_url=self.docs_url,
            )

        ver = _parse_java_version(res.combined_output)
        return ToolDetection(
            tool_id=self.tool_id,
            display_name=self.display_name,
            category=self.category,
            installed=True,
            version=ver,
            executable_path=primary,
            installation_source=found_list[0][1],
            in_path=in_path,
            detected_at=utc_iso(),
            health="available" if ver and in_path else "warning",
            diagnostic_message=(
                f"Java {ver} is available."
                if ver
                else "Java executed, but version output could not be parsed."
            ),
            installations=[
                InstallationInfo(executable_path=p, version=ver, source=s, in_path=ip)
                for p, s, ip in found_list
            ],
            docs_url=self.docs_url,
        )
