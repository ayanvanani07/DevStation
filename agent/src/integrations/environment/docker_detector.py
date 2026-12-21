"""Docker CLI, Docker Daemon, and Docker Compose detectors."""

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

_VER_RE = re.compile(r"v?(\d+\.\d+\.\d+(?:-[a-zA-Z0-9.]+)?)")


class DockerDetector(BaseToolDetector):
    tool_id = "docker"
    display_name = "Docker"
    category = "container"
    docs_url = "https://docs.docker.com/"

    def detect(self) -> ToolDetection:
        primary, found_list, in_path = find_executables(
            ["docker"],
            fallback_paths=[r"%ProgramFiles%\Docker\Docker\resources\bin\docker.exe"],
        )
        if not primary:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=False,
                health="missing",
                diagnostic_message="Docker CLI was not found on PATH.",
                details={"daemon_running": False, "engine_status": "not_installed"},
                docs_url=self.docs_url,
            )

        ver_res = run_safe_command([primary, "--version"], timeout=4.0)
        if ver_res.timed_out:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=True,
                executable_path=primary,
                installation_source=found_list[0][1],
                in_path=in_path,
                health="error",
                diagnostic_message=ver_res.error or "Docker CLI timed out.",
                details={"daemon_running": False, "engine_status": "error"},
                docs_url=self.docs_url,
            )

        if not ver_res.ok:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=True,
                executable_path=primary,
                installation_source=found_list[0][1],
                in_path=in_path,
                health="error",
                diagnostic_message=ver_res.combined_output or "Docker version command failed.",
                details={"daemon_running": False, "engine_status": "error"},
                docs_url=self.docs_url,
            )

        cli_match = _VER_RE.search(ver_res.combined_output)
        cli_ver = cli_match.group(1) if cli_match else None

        # Probe daemon without ever starting Docker Desktop automatically.
        daemon_res = run_safe_command(
            [primary, "info", "--format", "{{.ServerVersion}}"],
            timeout=4.0,
        )
        if daemon_res.ok and daemon_res.stdout:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=True,
                version=cli_ver,
                executable_path=primary,
                installation_source=found_list[0][1],
                in_path=in_path,
                detected_at=utc_iso(),
                health="available",
                diagnostic_message=(
                    f"Docker CLI {cli_ver or ''} and Docker Engine ({daemon_res.stdout.strip()}) are running."
                ).strip(),
                installations=[
                    InstallationInfo(executable_path=p, version=cli_ver, source=s, in_path=ip)
                    for p, s, ip in found_list
                ],
                details={
                    "daemon_running": True,
                    "server_version": daemon_res.stdout.strip(),
                    "engine_status": "running",
                },
                docs_url=self.docs_url,
            )

        return ToolDetection(
            tool_id=self.tool_id,
            display_name=self.display_name,
            category=self.category,
            installed=True,
            version=cli_ver,
            executable_path=primary,
            installation_source=found_list[0][1],
            in_path=in_path,
            detected_at=utc_iso(),
            health="warning",
            diagnostic_message=(
                "Docker CLI is installed, but the Docker daemon is not running or unreachable."
            ),
            installations=[
                InstallationInfo(executable_path=p, version=cli_ver, source=s, in_path=ip)
                for p, s, ip in found_list
            ],
            details={
                "daemon_running": False,
                "engine_status": "daemon_unavailable",
                "daemon_error": daemon_res.error or daemon_res.combined_output,
            },
            docs_url=self.docs_url,
        )


class DockerComposeDetector(BaseToolDetector):
    tool_id = "docker_compose"
    display_name = "Docker Compose"
    category = "container"
    docs_url = "https://docs.docker.com/compose/"

    def detect(self) -> ToolDetection:
        docker_exe, _, docker_in_path = find_executables(
            ["docker"],
            fallback_paths=[r"%ProgramFiles%\Docker\Docker\resources\bin\docker.exe"],
        )
        if docker_exe:
            res = run_safe_command([docker_exe, "compose", "version"], timeout=4.0)
            if res.ok:
                match = _VER_RE.search(res.combined_output)
                ver = match.group(1) if match else None
                return ToolDetection(
                    tool_id=self.tool_id,
                    display_name=self.display_name,
                    category=self.category,
                    installed=True,
                    version=ver,
                    executable_path=docker_exe,
                    installation_source="docker_plugin",
                    in_path=docker_in_path,
                    detected_at=utc_iso(),
                    health="available" if ver else "warning",
                    diagnostic_message=f"Docker Compose plugin {ver or ''} is available.".strip(),
                    docs_url=self.docs_url,
                )

        standalone, _, standalone_in_path = find_executables(["docker-compose"])
        if standalone:
            res = run_safe_command([standalone, "--version"], timeout=4.0)
            if res.ok:
                match = _VER_RE.search(res.combined_output)
                ver = match.group(1) if match else None
                return ToolDetection(
                    tool_id=self.tool_id,
                    display_name=self.display_name,
                    category=self.category,
                    installed=True,
                    version=ver,
                    executable_path=standalone,
                    installation_source="PATH",
                    in_path=standalone_in_path,
                    detected_at=utc_iso(),
                    health="available" if ver else "warning",
                    diagnostic_message=f"Standalone docker-compose {ver or ''} is available.".strip(),
                    docs_url=self.docs_url,
                )

        return ToolDetection(
            tool_id=self.tool_id,
            display_name=self.display_name,
            category=self.category,
            installed=False,
            health="missing",
            diagnostic_message="Docker Compose was not detected.",
            docs_url=self.docs_url,
        )
