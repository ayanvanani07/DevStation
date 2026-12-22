"""Service layer for real-time on-demand Docker container resource statistics."""

from __future__ import annotations

from fastapi import HTTPException

from src.integrations.docker import container_adapter
from src.integrations.docker.base import DockerIntegrationError
from src.schema.docker_schema import ContainerStatsSchema


def get_container_stats(container_id: str) -> ContainerStatsSchema:
    try:
        stats = container_adapter.get_container_stats(container_id)
        return ContainerStatsSchema(**stats)
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
