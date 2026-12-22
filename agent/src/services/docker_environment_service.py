"""Service layer for Docker environment status, Engine info, and contexts."""

from __future__ import annotations

from typing import Dict, List

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.integrations.docker import environment as docker_env
from src.integrations.docker.base import DockerIntegrationError
from src.models.activity import Activity
from src.schema.docker_schema import (
    DockerContextSchema,
    DockerContextSwitchRequest,
    DockerInfoSchema,
    DockerStatusSchema,
)


def get_status() -> DockerStatusSchema:
    return DockerStatusSchema(**docker_env.get_docker_status())


def get_info() -> DockerInfoSchema:
    try:
        return DockerInfoSchema(**docker_env.get_docker_info())
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def list_contexts() -> List[DockerContextSchema]:
    try:
        return [DockerContextSchema(**c) for c in docker_env.list_docker_contexts()]
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def switch_context(db: Session, payload: DockerContextSwitchRequest) -> Dict[str, object]:
    if not payload.confirm_switch:
        raise HTTPException(
            status_code=409,
            detail="Switching Docker context requires explicit user confirmation (confirm_switch=true).",
        )
    try:
        res = docker_env.switch_docker_context(payload.context_name)
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    db.add(
        Activity(
            entity_type="docker",
            action="docker.context_switched",
            message=f"Switched active Docker context to '{res['active_context']}'.",
        )
    )
    db.commit()
    return res
