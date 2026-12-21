"""Service layer for environment detection, TTL caching, and diagnostics."""

from __future__ import annotations

import logging
import os
import platform
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional

import psutil
from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.integrations.environment.base_detector import ToolDetection
from src.integrations.environment.node_detector import detect_node_version_managers
from src.integrations.environment.python_detector import discover_python_installations
from src.integrations.environment.registry import DetectorRegistry, build_default_registry
from src.models.project import Project
from src.schema.environment_schema import (
    EnvironmentDiagnosticSchema,
    EnvironmentOverviewResponse,
    EnvironmentSummarySchema,
    EnvironmentSystemSchema,
    NodeVersionManagerSchema,
    NodeVersionsResponse,
    PythonInterpretersResponse,
    PythonVirtualEnvSchema,
    ToolInstallationSchema,
    ToolStatusSchema,
)

logger = logging.getLogger("devstation.environment")

_GUIDANCE_BY_TOOL: Dict[str, str] = {
    "python": "Install Python 3.12+ from python.org and enable 'Add Python to PATH'.",
    "node": "Install Node.js LTS from nodejs.org or via a version manager (nvm-windows, fnm, Volta).",
    "npm": "npm is bundled with Node.js; ensure the Node.js directory is on PATH.",
    "npx": "npx is bundled with Node.js/npm; ensure Node.js is on PATH.",
    "git": "Install Git for Windows from git-scm.com and restart DevStation.",
    "docker": "Install Docker Desktop for Windows and start the Docker daemon to use containers.",
    "docker_compose": "Docker Compose v2 is included with Docker Desktop.",
    "postgresql": "Install PostgreSQL or PostgreSQL command-line tools to enable psql checks.",
    "mysql": "Install MySQL Client or MySQL Server and add its bin directory to PATH.",
    "sqlite": "Install sqlite3 CLI tools if direct shell access is needed (Python includes embedded SQLite).",
    "uv": "Install uv from docs.astral.sh/uv for fast Python package management.",
    "poetry": "Install Poetry using the official installer or pipx.",
}


def _to_tool_schema(item: ToolDetection) -> ToolStatusSchema:
    return ToolStatusSchema(
        tool_id=item.tool_id,
        display_name=item.display_name,
        category=item.category,
        installed=item.installed,
        version=item.version,
        executable_path=item.executable_path,
        installation_source=item.installation_source,
        in_path=item.in_path,
        detected_at=item.detected_at,
        health=item.health,
        diagnostic_message=item.diagnostic_message,
        installations=[
            ToolInstallationSchema(
                executable_path=inst.executable_path,
                version=inst.version,
                source=inst.source,
                in_path=inst.in_path,
                label=inst.label,
            )
            for inst in item.installations
        ],
        details=item.details,
        docs_url=item.docs_url,
    )


def get_system_environment() -> EnvironmentSystemSchema:
    """Return safe, non-sensitive host environment and resource metadata."""
    mem = psutil.virtual_memory()
    anchor = str(Path.home().anchor or "/")
    disk = psutil.disk_usage(anchor)
    path_raw = os.environ.get("PATH", "")
    path_entries = [entry for entry in path_raw.split(os.pathsep) if entry.strip()]

    return EnvironmentSystemSchema(
        os=platform.system(),
        os_release=platform.release(),
        platform=platform.platform(),
        architecture=platform.machine(),
        hostname=platform.node(),
        python_version=platform.python_version(),
        path_entries_count=len(path_entries),
        cpu_count=os.cpu_count() or 1,
        memory_total_mb=round(mem.total / (1024 * 1024), 1),
        memory_available_mb=round(mem.available / (1024 * 1024), 1),
        disk_free_gb=round(disk.free / (1024 * 1024 * 1024), 2),
    )


def _build_diagnostics(tools: List[ToolStatusSchema]) -> List[EnvironmentDiagnosticSchema]:
    diagnostics: List[EnvironmentDiagnosticSchema] = []
    for tool in tools:
        if tool.health in ("warning", "missing", "error", "unknown"):
            diagnostics.append(
                EnvironmentDiagnosticSchema(
                    tool_id=tool.tool_id,
                    display_name=tool.display_name,
                    category=tool.category,
                    health=tool.health,
                    message=tool.diagnostic_message,
                    guidance=_GUIDANCE_BY_TOOL.get(tool.tool_id),
                )
            )
    return diagnostics


def _build_summary(
    tools: List[ToolStatusSchema],
    last_scan_dt: datetime,
    expires_dt: datetime,
    cached: bool,
) -> EnvironmentSummarySchema:
    available = sum(1 for t in tools if t.health == "available")
    warning = sum(1 for t in tools if t.health == "warning")
    missing = sum(1 for t in tools if t.health == "missing")
    error = sum(1 for t in tools if t.health == "error")
    unknown = sum(1 for t in tools if t.health == "unknown")
    installed = sum(1 for t in tools if t.installed)

    if error > 0:
        overall_health = "error"
    elif warning > 0 or missing > 0:
        overall_health = "warning"
    else:
        overall_health = "available"

    return EnvironmentSummarySchema(
        total_tools=len(tools),
        installed_count=installed,
        available_count=available,
        warning_count=warning,
        missing_count=missing,
        error_count=error,
        unknown_count=unknown,
        overall_health=overall_health,
        last_scan_at=last_scan_dt.isoformat(),
        cache_expires_at=expires_dt.isoformat(),
        cached=cached,
    )


class EnvironmentService:
    """Coordinates environment scans with explicit short-lived in-memory caching."""

    def __init__(
        self,
        registry: Optional[DetectorRegistry] = None,
        cache_ttl_seconds: int = 30,
    ) -> None:
        self.registry = registry or build_default_registry()
        self.cache_ttl_seconds = cache_ttl_seconds
        self._cached_tools: Optional[List[ToolStatusSchema]] = None
        self._last_scan_dt: Optional[datetime] = None
        self._last_scan_monotonic: Optional[float] = None

    def _is_cache_valid(self) -> bool:
        if (
            self._cached_tools is None
            or self._last_scan_dt is None
            or self._last_scan_monotonic is None
        ):
            return False
        return (time.monotonic() - self._last_scan_monotonic) < self.cache_ttl_seconds

    def scan(self, force: bool = True) -> EnvironmentOverviewResponse:
        """Scan host development tools, reusing valid TTL cache unless force=True."""
        used_cache = False
        if not force and self._is_cache_valid():
            assert self._cached_tools is not None
            assert self._last_scan_dt is not None
            tools = self._cached_tools
            scan_dt = self._last_scan_dt
            used_cache = True
        else:
            logger.info("Running host development environment scan (force=%s)", force)
            detections = self.registry.run_all()
            tools = [_to_tool_schema(d) for d in detections]
            scan_dt = datetime.now(timezone.utc)
            self._cached_tools = tools
            self._last_scan_dt = scan_dt
            self._last_scan_monotonic = time.monotonic()

        expires_dt = scan_dt + timedelta(seconds=self.cache_ttl_seconds)
        summary = _build_summary(tools, scan_dt, expires_dt, cached=used_cache)
        diagnostics = _build_diagnostics(tools)
        system = get_system_environment()

        return EnvironmentOverviewResponse(
            summary=summary,
            tools=tools,
            diagnostics=diagnostics,
            system=system,
        )

    def get_summary(self, force: bool = False) -> EnvironmentSummarySchema:
        return self.scan(force=force).summary

    def list_tools(
        self,
        category: Optional[str] = None,
        health: Optional[str] = None,
        installed: Optional[bool] = None,
        search: Optional[str] = None,
        force: bool = False,
    ) -> List[ToolStatusSchema]:
        tools = self.scan(force=force).tools
        q = (search or "").strip().lower()
        cat_filter = (category or "").strip().lower()
        health_filter = (health or "").strip().lower()

        filtered: List[ToolStatusSchema] = []
        for tool in tools:
            if cat_filter and cat_filter != "all" and tool.category.lower() != cat_filter:
                continue
            if health_filter and health_filter != "all" and tool.health.lower() != health_filter:
                continue
            if installed is not None and tool.installed != installed:
                continue
            if q:
                haystack = (
                    f"{tool.tool_id} {tool.display_name} {tool.category} "
                    f"{tool.version or ''} {tool.executable_path or ''}"
                ).lower()
                if q not in haystack:
                    continue
            filtered.append(tool)

        return filtered

    def get_tool(self, tool_id: str, refresh: bool = False) -> ToolStatusSchema:
        if self.registry.get(tool_id) is None:
            raise HTTPException(status_code=404, detail=f"Unknown environment tool '{tool_id}'.")

        if refresh or not self._is_cache_valid():
            detection = self.registry.run_one(tool_id)
            assert detection is not None
            updated = _to_tool_schema(detection)
            if self._cached_tools is not None:
                self._cached_tools = [
                    updated if t.tool_id == tool_id else t for t in self._cached_tools
                ]
            return updated

        assert self._cached_tools is not None
        for tool in self._cached_tools:
            if tool.tool_id == tool_id:
                return tool

        detection = self.registry.run_one(tool_id)
        assert detection is not None
        return _to_tool_schema(detection)

    def get_diagnostics(self, force: bool = False) -> List[EnvironmentDiagnosticSchema]:
        return self.scan(force=force).diagnostics

    def get_python_interpreters(self, db: Session) -> PythonInterpretersResponse:
        project_paths = [row.path for row in db.query(Project.path).all()]
        discovery = discover_python_installations(project_paths=project_paths)
        installations = [
            ToolInstallationSchema(
                executable_path=inst.executable_path,
                version=inst.version,
                source=inst.source,
                in_path=inst.in_path,
                label=inst.label,
            )
            for inst in discovery["installations"]  # type: ignore[index]
        ]
        venvs = [
            PythonVirtualEnvSchema(**item)
            for item in discovery["virtual_environments"]  # type: ignore[index]
        ]
        return PythonInterpretersResponse(
            current_agent_interpreter=sys.executable,
            installations=installations,
            virtual_environments=venvs,
        )

    def get_node_versions(self) -> NodeVersionsResponse:
        node_tool = self.get_tool("node", refresh=True)
        managers = [
            NodeVersionManagerSchema(**m) for m in detect_node_version_managers()
        ]
        return NodeVersionsResponse(
            node_installed=node_tool.installed,
            active_version=node_tool.version,
            executable_path=node_tool.executable_path,
            installations=node_tool.installations,
            version_managers=managers,
        )


environment_service = EnvironmentService()
