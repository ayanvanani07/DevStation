"""Service layer for Docker network inspection, creation, and container-checked removal."""

from __future__ import annotations

from typing import Dict, List

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.integrations.docker import network_adapter
from src.integrations.docker.base import DockerIntegrationError
from src.models.activity import Activity
from src.schema.docker_schema import (
    DockerNetworkDetailSchema,
    DockerNetworkSummarySchema,
    NetworkCreateRequest,
    NetworkRemoveRequest,
)


def list_networks() -> List[DockerNetworkSummarySchema]:
    try:
        return [DockerNetworkSummarySchema(**n) for n in network_adapter.list_networks()]
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def inspect_network(network_id: str) -> DockerNetworkDetailSchema:
    try:
        return DockerNetworkDetailSchema(**network_adapter.inspect_network(network_id))
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def create_network(db: Session, payload: NetworkCreateRequest) -> DockerNetworkDetailSchema:
    try:
        detail = network_adapter.create_network(
            payload.name, driver=payload.driver, subnet=payload.subnet
        )
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    db.add(
        Activity(
            entity_type="docker_network",
            action="docker.network_created",
            message=f"Created Docker network '{detail['name']}' (driver={detail['driver']}).",
        )
    )
    db.commit()
    return DockerNetworkDetailSchema(**detail)


def remove_network(
    db: Session, network_id: str, payload: NetworkRemoveRequest
) -> Dict[str, object]:
    if not payload.confirm_remove:
        raise HTTPException(
            status_code=409,
            detail="Removing a Docker network requires explicit confirmation (confirm_remove=true).",
        )
    try:
        detail = network_adapter.inspect_network(network_id)
        connected = detail.get("connected_containers") or []
        if connected:
            names = ", ".join(c.get("name") or c.get("id") for c in connected)
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Network '{detail['name']}' still has connected containers: {names}. "
                    "Stop or disconnect containers before removing this network."
                ),
            )
        res = network_adapter.remove_network(network_id)
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    db.add(
        Activity(
            entity_type="docker_network",
            action="docker.network_removed",
            message=f"Removed Docker network '{network_id}'.",
        )
    )
    db.commit()
    return res
