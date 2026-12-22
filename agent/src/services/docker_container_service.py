"""Service layer for Docker container listing, lifecycle, logs, and in-container command exec."""

from __future__ import annotations

from typing import Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.integrations.docker import container_adapter
from src.integrations.docker.base import DockerIntegrationError
from src.models.activity import Activity
from src.schema.docker_schema import (
    ContainerDetailSchema,
    ContainerExecRequest,
    ContainerExecResponse,
    ContainerRemoveRequest,
    ContainerSummarySchema,
)


def list_containers(all_containers: bool = True) -> List[ContainerSummarySchema]:
    try:
        items = container_adapter.list_containers(all_containers=all_containers)
        return [ContainerSummarySchema(**item) for item in items]
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def inspect_container(container_id: str) -> ContainerDetailSchema:
    try:
        detail = container_adapter.inspect_container(container_id)
        return ContainerDetailSchema(**detail)
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def run_lifecycle_action(
    db: Session, container_id: str, action: str
) -> Dict[str, object]:
    try:
        res = container_adapter.container_lifecycle_action(container_id, action)
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    db.add(
        Activity(
            entity_type="docker_container",
            action=f"docker.container_{action}",
            message=f"Executed '{action}' on container '{container_id}'.",
        )
    )
    db.commit()
    return res


def remove_container(
    db: Session, container_id: str, payload: ContainerRemoveRequest
) -> Dict[str, object]:
    if not payload.confirm_remove:
        raise HTTPException(
            status_code=409,
            detail="Removing a container requires explicit confirmation (confirm_remove=true).",
        )
    try:
        detail = container_adapter.inspect_container(container_id)
        if detail.get("running") and not payload.force:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Container '{detail['name']}' is currently running. Stop it first or confirm "
                    "force-removal (force=true, confirm_remove=true). Mounted anonymous volumes may remain or become orphaned."
                ),
            )
        res = container_adapter.container_lifecycle_action(
            container_id, "rm", force=payload.force
        )
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    db.add(
        Activity(
            entity_type="docker_container",
            action="docker.container_removed",
            message=f"Removed container '{container_id}' (force={payload.force}).",
        )
    )
    db.commit()
    return res


def get_logs(
    container_id: str, *, tail: int = 200, since: Optional[str] = None
) -> Dict[str, object]:
    try:
        lines = container_adapter.get_container_logs(container_id, tail=tail, since=since)
        return {"container_id": container_id, "lines": lines}
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def exec_command(
    db: Session, container_id: str, payload: ContainerExecRequest
) -> ContainerExecResponse:
    try:
        res = container_adapter.exec_in_container(
            container_id,
            command=payload.command,
            shell=payload.shell,
            workdir=payload.workdir,
            timeout=payload.timeout_seconds,
        )
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    db.add(
        Activity(
            entity_type="docker_container",
            action="docker.container_exec",
            message=f"Executed command inside container '{container_id}' (exit={res['exit_code']}).",
        )
    )
    db.commit()
    return ContainerExecResponse(**res)
