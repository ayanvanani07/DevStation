"""Service layer for Docker volume inspection, creation, and data-loss-confirmed removal."""

from __future__ import annotations

from typing import Dict, List

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.integrations.docker import volume_adapter
from src.integrations.docker.base import DockerIntegrationError
from src.models.activity import Activity
from src.schema.docker_schema import (
    DockerVolumeDetailSchema,
    DockerVolumeSummarySchema,
    VolumeCreateRequest,
    VolumeRemoveRequest,
)


def list_volumes() -> List[DockerVolumeSummarySchema]:
    try:
        return [DockerVolumeSummarySchema(**v) for v in volume_adapter.list_volumes()]
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def inspect_volume(volume_name: str) -> DockerVolumeDetailSchema:
    try:
        return DockerVolumeDetailSchema(**volume_adapter.inspect_volume(volume_name))
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def create_volume(db: Session, payload: VolumeCreateRequest) -> DockerVolumeDetailSchema:
    try:
        detail = volume_adapter.create_volume(payload.name, driver=payload.driver)
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    db.add(
        Activity(
            entity_type="docker_volume",
            action="docker.volume_created",
            message=f"Created Docker volume '{detail['name']}' (driver={detail['driver']}).",
        )
    )
    db.commit()
    return DockerVolumeDetailSchema(**detail)


def remove_volume(
    db: Session, volume_name: str, payload: VolumeRemoveRequest
) -> Dict[str, object]:
    if not payload.confirm_permanent_data_loss:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Removing volume '{volume_name}' permanently destroys its persistent data. "
                "Explicit confirmation (confirm_permanent_data_loss=true) is required."
            ),
        )
    try:
        detail = volume_adapter.inspect_volume(volume_name)
        assoc = detail.get("associated_containers") or []
        if assoc and not payload.force:
            names = ", ".join(c["name"] or c["id"] for c in assoc)
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Volume '{volume_name}' is attached to container(s): {names}. "
                    "Remove or stop the attached containers first."
                ),
            )
        res = volume_adapter.remove_volume(volume_name, force=payload.force)
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    db.add(
        Activity(
            entity_type="docker_volume",
            action="docker.volume_removed",
            message=f"Removed Docker volume '{volume_name}'.",
        )
    )
    db.commit()
    return res
