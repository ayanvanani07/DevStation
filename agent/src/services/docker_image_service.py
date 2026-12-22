"""Service layer for Docker image listing, inspection, pull, and confirmation-guarded removal."""

from __future__ import annotations

from typing import Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.integrations.docker import image_adapter
from src.integrations.docker.base import DockerIntegrationError
from src.models.activity import Activity
from src.schema.docker_schema import (
    DockerImageDetailSchema,
    DockerImageSummarySchema,
    ImagePullRequest,
    ImageRemoveRequest,
)


def list_images(search: Optional[str] = None) -> List[DockerImageSummarySchema]:
    try:
        return [DockerImageSummarySchema(**img) for img in image_adapter.list_images(search=search)]
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def inspect_image(image_id: str) -> DockerImageDetailSchema:
    try:
        return DockerImageDetailSchema(**image_adapter.inspect_image(image_id))
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def pull_image(db: Session, payload: ImagePullRequest) -> Dict[str, object]:
    try:
        res = image_adapter.pull_image(payload.image)
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    db.add(
        Activity(
            entity_type="docker_image",
            action="docker.image_pulled",
            message=f"Pulled Docker image '{res['image']}'.",
        )
    )
    db.commit()
    return res


def remove_image(
    db: Session, image_id: str, payload: ImageRemoveRequest
) -> Dict[str, object]:
    if not payload.confirm_remove:
        raise HTTPException(
            status_code=409,
            detail="Removing a Docker image requires explicit confirmation (confirm_remove=true).",
        )
    try:
        detail = image_adapter.inspect_image(image_id)
        assoc = detail.get("associated_containers") or []
        if assoc and not payload.force:
            names = ", ".join(c["name"] or c["id"] for c in assoc)
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Image is referenced by existing container(s): {names}. "
                    "Remove those containers first or confirm force removal."
                ),
            )
        res = image_adapter.remove_image(image_id, force=payload.force)
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    db.add(
        Activity(
            entity_type="docker_image",
            action="docker.image_removed",
            message=f"Removed Docker image '{image_id}'.",
        )
    )
    db.commit()
    return res
