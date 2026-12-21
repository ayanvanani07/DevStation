"""Git CLI detector with safe non-credential config diagnostics."""

from __future__ import annotations

import re

from src.integrations.environment.base_detector import (
    BaseToolDetector,
    InstallationInfo,
    ToolDetection,
    find_executables,
    run_safe_command,
    utc_iso,
)

_GIT_VER_RE = re.compile(r"git version\s+(\S+)")


class GitDetector(BaseToolDetector):
    tool_id = "git"
    display_name = "Git"
    category = "version_control"
    docs_url = "https://git-scm.com/doc"

    def detect(self) -> ToolDetection:
        primary, found_list, in_path = find_executables(
            ["git"],
            fallback_paths=[
                r"%ProgramFiles%\Git\cmd\git.exe",
                r"%LOCALAPPDATA%\Programs\Git\cmd\git.exe",
            ],
        )
        if not primary:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=False,
                health="missing",
                diagnostic_message="Git CLI was not found on PATH or standard install locations.",
                docs_url=self.docs_url,
            )

        res = run_safe_command([primary, "--version"], timeout=3.5)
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
                diagnostic_message=res.error or res.combined_output or "Git version probe failed.",
                docs_url=self.docs_url,
            )

        match = _GIT_VER_RE.search(res.combined_output)
        ver = match.group(1) if match else None

        # Read safe non-sensitive global Git config flags only.
        default_branch_res = run_safe_command(
            [primary, "config", "--global", "--get", "init.defaultBranch"],
            timeout=2.5,
        )
        user_name_res = run_safe_command(
            [primary, "config", "--global", "--get", "user.name"],
            timeout=2.5,
        )
        user_email_res = run_safe_command(
            [primary, "config", "--global", "--get", "user.email"],
            timeout=2.5,
        )

        details = {
            "global_config_available": user_name_res.ok or user_email_res.ok,
            "user_identity_configured": bool(user_name_res.ok and user_email_res.ok),
            "default_branch": default_branch_res.stdout.strip() if default_branch_res.ok else None,
        }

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
                f"Git {ver} is available."
                if ver
                else "Git executed, but version output could not be parsed."
            ),
            installations=[
                InstallationInfo(executable_path=p, version=ver, source=s, in_path=ip)
                for p, s, ip in found_list
            ],
            details=details,
            docs_url=self.docs_url,
        )
