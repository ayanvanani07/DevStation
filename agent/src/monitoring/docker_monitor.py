"""Docker monitoring aggregator reusing Phase 9 Docker services."""

from __future__ import annotations

from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.monitoring.schemas import DockerMonitorContainerSchema, DockerMonitorSummarySchema
from src.services import (
    docker_compose_service,
    docker_container_service,
    docker_environment_service,
    docker_stats_service,
)


def _parse_percent(raw: Optional[str]) -> Optional[float]:
    if not raw:
        return None
    cleaned = raw.strip().rstrip("%").strip()
    try:
        return round(float(cleaned), 1)
    except ValueError:
        return None


def collect_docker_summary(db: Session, include_stats: bool = True) -> DockerMonitorSummarySchema:
    """Collect real Docker Engine, container, and Compose state via Phase 9 services."""
    status_info = docker_environment_service.get_status()
    containers: List[DockerMonitorContainerSchema] = []
    running_count = 0
    stopped_count = 0
    compose_count = 0

    if status_info.daemon_running:
        try:
            raw_containers = docker_container_service.list_containers(all_containers=True)
        except HTTPException:
            raw_containers = []

        stats_budget = 8 if include_stats else 0
        for item in raw_containers:
            is_running = (item.state or "").lower() == "running"
            if is_running:
                running_count += 1
            else:
                stopped_count += 1

            cpu_pct: Optional[float] = None
            mem_pct: Optional[float] = None
            mem_text: Optional[str] = None
            if is_running and stats_budget > 0:
                stats_budget -= 1
                try:
                    st = docker_stats_service.get_container_stats(item.id)
                    if st.available:
                        cpu_pct = _parse_percent(st.cpu_percent)
                        mem_pct = _parse_percent(st.mem_percent)
                        mem_text = st.mem_usage
                except HTTPException:
                    pass

            containers.append(
                DockerMonitorContainerSchema(
                    id=item.id,
                    short_id=item.short_id,
                    name=item.name,
                    image=item.image,
                    state=item.state,
                    status=item.status,
                    created_at=item.created_at,
                    cpu_percent=cpu_pct,
                    memory_percent=mem_pct,
                    memory_usage_text=mem_text,
                )
            )

        try:
            compose_projects = docker_compose_service.discover_compose_projects(db)
            compose_count = len(compose_projects)
        except HTTPException:
            compose_count = 0

    diag = (
        status_info.troubleshooting
        or (
            "Docker Engine running."
            if status_info.daemon_running
            else f"Docker status: {status_info.engine_status}."
        )
    )

    return DockerMonitorSummarySchema(
        available=status_info.cli_available,
        daemon_running=status_info.daemon_running,
        health_status=status_info.engine_status,
        cli_version=status_info.cli_version,
        engine_version=status_info.engine_version,
        compose_version=status_info.compose_version,
        active_context=status_info.active_context,
        diagnostic_message=diag,
        running_count=running_count,
        stopped_count=stopped_count,
        total_count=len(containers),
        compose_project_count=compose_count,
        containers=containers,
    )
