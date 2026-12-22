"""HTTP routes for Phase 9 Docker & DevOps Management."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from database.connection import get_db
from src.models.activity import Activity
from src.schema.docker_schema import (
    ComposeActionRequest,
    ComposeInspectRequest,
    ComposeProjectDetailSchema,
    ComposeProjectSummarySchema,
    ContainerDetailSchema,
    ContainerExecRequest,
    ContainerExecResponse,
    ContainerRemoveRequest,
    ContainerStatsSchema,
    ContainerSummarySchema,
    DockerContextSchema,
    DockerContextSwitchRequest,
    DockerImageDetailSchema,
    DockerImageSummarySchema,
    DockerInfoSchema,
    DockerNetworkDetailSchema,
    DockerNetworkSummarySchema,
    DockerStatusSchema,
    DockerVolumeDetailSchema,
    DockerVolumeSummarySchema,
    ImagePullRequest,
    ImageRemoveRequest,
    NetworkCreateRequest,
    NetworkRemoveRequest,
    VolumeCreateRequest,
    VolumeRemoveRequest,
)
from src.schema.project import ProjectActivitySchema
from src.services import (
    docker_compose_service,
    docker_container_service,
    docker_environment_service,
    docker_image_service,
    docker_network_service,
    docker_stats_service,
    docker_volume_service,
)

router = APIRouter(prefix="/docker", tags=["docker"])


# ---------------------------------------------------------------------------
# Environment & Contexts
# ---------------------------------------------------------------------------


@router.get("/status", response_model=DockerStatusSchema, summary="Get Docker CLI, Compose & Engine status")
def get_docker_status() -> DockerStatusSchema:
    return docker_environment_service.get_status()


@router.get("/info", response_model=DockerInfoSchema, summary="Get Docker Engine info")
def get_docker_info() -> DockerInfoSchema:
    return docker_environment_service.get_info()


@router.get("/contexts", response_model=List[DockerContextSchema], summary="List Docker contexts")
def list_docker_contexts() -> List[DockerContextSchema]:
    return docker_environment_service.list_contexts()


@router.post("/contexts/switch", summary="Switch active Docker context with confirmation")
def switch_docker_context(
    payload: DockerContextSwitchRequest, db: Session = Depends(get_db)
) -> dict:
    return docker_environment_service.switch_context(db, payload)


@router.get("/activity", response_model=List[ProjectActivitySchema], summary="List recent Docker activity")
def list_docker_activity(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[ProjectActivitySchema]:
    rows = db.scalars(
        select(Activity)
        .where(
            Activity.entity_type.in_(
                [
                    "docker",
                    "docker_container",
                    "docker_image",
                    "docker_volume",
                    "docker_network",
                    "docker_compose",
                ]
            )
        )
        .order_by(desc(Activity.created_at), desc(Activity.id))
        .limit(limit)
    ).all()
    return [
        ProjectActivitySchema(
            id=r.id,
            action=r.action,
            message=r.message,
            created_at=r.created_at,
        )
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Containers, Logs, Stats & In-Container Exec
# ---------------------------------------------------------------------------


@router.get("/containers", response_model=List[ContainerSummarySchema], summary="List Docker containers")
def list_containers(all_containers: bool = Query(default=True, alias="all")) -> List[ContainerSummarySchema]:
    return docker_container_service.list_containers(all_containers=all_containers)


@router.get(
    "/containers/{container_id}",
    response_model=ContainerDetailSchema,
    summary="Inspect Docker container",
)
def inspect_container(container_id: str) -> ContainerDetailSchema:
    return docker_container_service.inspect_container(container_id)


@router.post("/containers/{container_id}/start", summary="Start Docker container")
def start_container(container_id: str, db: Session = Depends(get_db)) -> dict:
    return docker_container_service.run_lifecycle_action(db, container_id, "start")


@router.post("/containers/{container_id}/stop", summary="Stop Docker container")
def stop_container(container_id: str, db: Session = Depends(get_db)) -> dict:
    return docker_container_service.run_lifecycle_action(db, container_id, "stop")


@router.post("/containers/{container_id}/restart", summary="Restart Docker container")
def restart_container(container_id: str, db: Session = Depends(get_db)) -> dict:
    return docker_container_service.run_lifecycle_action(db, container_id, "restart")


@router.post("/containers/{container_id}/pause", summary="Pause Docker container")
def pause_container(container_id: str, db: Session = Depends(get_db)) -> dict:
    return docker_container_service.run_lifecycle_action(db, container_id, "pause")


@router.post("/containers/{container_id}/unpause", summary="Unpause Docker container")
def unpause_container(container_id: str, db: Session = Depends(get_db)) -> dict:
    return docker_container_service.run_lifecycle_action(db, container_id, "unpause")


@router.delete("/containers/{container_id}", summary="Remove Docker container with confirmation")
def remove_container(
    container_id: str,
    confirm_remove: Optional[bool] = Query(default=None),
    force: Optional[bool] = Query(default=None),
    payload: Optional[ContainerRemoveRequest] = Body(default=None),
    db: Session = Depends(get_db),
) -> dict:
    req = payload or ContainerRemoveRequest(
        confirm_remove=bool(confirm_remove),
        force=bool(force),
    )
    if confirm_remove is True:
        req.confirm_remove = True
    if force is True:
        req.force = True
    return docker_container_service.remove_container(db, container_id, req)


@router.get("/containers/{container_id}/logs", summary="Fetch container logs")
def get_container_logs(
    container_id: str,
    tail: int = Query(default=200, ge=1, le=2000),
    since: Optional[str] = Query(default=None),
) -> dict:
    return docker_container_service.get_logs(container_id, tail=tail, since=since)


@router.get(
    "/containers/{container_id}/stats",
    response_model=ContainerStatsSchema,
    summary="Fetch real container resource statistics",
)
def get_container_stats(container_id: str) -> ContainerStatsSchema:
    return docker_stats_service.get_container_stats(container_id)


@router.post(
    "/containers/{container_id}/exec",
    response_model=ContainerExecResponse,
    summary="Execute command inside running container",
)
def exec_in_container(
    container_id: str,
    payload: ContainerExecRequest,
    db: Session = Depends(get_db),
) -> ContainerExecResponse:
    return docker_container_service.exec_command(db, container_id, payload)


# ---------------------------------------------------------------------------
# Images
# ---------------------------------------------------------------------------


@router.get("/images", response_model=List[DockerImageSummarySchema], summary="List local Docker images")
def list_images(search: Optional[str] = Query(default=None)) -> List[DockerImageSummarySchema]:
    return docker_image_service.list_images(search=search)


@router.get(
    "/images/{image_id:path}",
    response_model=DockerImageDetailSchema,
    summary="Inspect Docker image details, layers, and referencing containers",
)
def inspect_image(image_id: str) -> DockerImageDetailSchema:
    return docker_image_service.inspect_image(image_id)


@router.post("/images/pull", summary="Pull Docker image from registry")
def pull_image(payload: ImagePullRequest, db: Session = Depends(get_db)) -> dict:
    return docker_image_service.pull_image(db, payload)


@router.delete("/images/{image_id:path}", summary="Remove Docker image with confirmation")
def remove_image(
    image_id: str,
    confirm_remove: Optional[bool] = Query(default=None),
    force: Optional[bool] = Query(default=None),
    payload: Optional[ImageRemoveRequest] = Body(default=None),
    db: Session = Depends(get_db),
) -> dict:
    req = payload or ImageRemoveRequest(
        confirm_remove=bool(confirm_remove),
        force=bool(force),
    )
    if confirm_remove is True:
        req.confirm_remove = True
    if force is True:
        req.force = True
    return docker_image_service.remove_image(db, image_id, req)


# ---------------------------------------------------------------------------
# Volumes
# ---------------------------------------------------------------------------


@router.get("/volumes", response_model=List[DockerVolumeSummarySchema], summary="List Docker volumes")
def list_volumes() -> List[DockerVolumeSummarySchema]:
    return docker_volume_service.list_volumes()


@router.post("/volumes", response_model=DockerVolumeDetailSchema, summary="Create Docker volume")
def create_volume(
    payload: VolumeCreateRequest, db: Session = Depends(get_db)
) -> DockerVolumeDetailSchema:
    return docker_volume_service.create_volume(db, payload)


@router.get(
    "/volumes/{volume_name}",
    response_model=DockerVolumeDetailSchema,
    summary="Inspect Docker volume",
)
def inspect_volume(volume_name: str) -> DockerVolumeDetailSchema:
    return docker_volume_service.inspect_volume(volume_name)


@router.delete("/volumes/{volume_name}", summary="Remove Docker volume with permanent data-loss confirmation")
def remove_volume(
    volume_name: str,
    confirm_permanent_data_loss: Optional[bool] = Query(default=None),
    force: Optional[bool] = Query(default=None),
    payload: Optional[VolumeRemoveRequest] = Body(default=None),
    db: Session = Depends(get_db),
) -> dict:
    req = payload or VolumeRemoveRequest(
        confirm_permanent_data_loss=bool(confirm_permanent_data_loss),
        force=bool(force),
    )
    if confirm_permanent_data_loss is True:
        req.confirm_permanent_data_loss = True
    if force is True:
        req.force = True
    return docker_volume_service.remove_volume(db, volume_name, req)


# ---------------------------------------------------------------------------
# Networks
# ---------------------------------------------------------------------------


@router.get("/networks", response_model=List[DockerNetworkSummarySchema], summary="List Docker networks")
def list_networks() -> List[DockerNetworkSummarySchema]:
    return docker_network_service.list_networks()


@router.post("/networks", response_model=DockerNetworkDetailSchema, summary="Create Docker network")
def create_network(
    payload: NetworkCreateRequest, db: Session = Depends(get_db)
) -> DockerNetworkDetailSchema:
    return docker_network_service.create_network(db, payload)


@router.get(
    "/networks/{network_id}",
    response_model=DockerNetworkDetailSchema,
    summary="Inspect Docker network",
)
def inspect_network(network_id: str) -> DockerNetworkDetailSchema:
    return docker_network_service.inspect_network(network_id)


@router.delete("/networks/{network_id}", summary="Remove Docker network with confirmation")
def remove_network(
    network_id: str,
    confirm_remove: Optional[bool] = Query(default=None),
    payload: Optional[NetworkRemoveRequest] = Body(default=None),
    db: Session = Depends(get_db),
) -> dict:
    req = payload or NetworkRemoveRequest(confirm_remove=bool(confirm_remove))
    if confirm_remove is True:
        req.confirm_remove = True
    return docker_network_service.remove_network(db, network_id, req)


# ---------------------------------------------------------------------------
# Docker Compose
# ---------------------------------------------------------------------------


@router.get(
    "/compose/projects",
    response_model=List[ComposeProjectSummarySchema],
    summary="Discover Docker Compose files in registered DevStation projects",
)
def list_compose_projects(db: Session = Depends(get_db)) -> List[ComposeProjectSummarySchema]:
    return docker_compose_service.discover_compose_projects(db)


@router.post(
    "/compose/inspect",
    response_model=ComposeProjectDetailSchema,
    summary="Inspect validated Compose project services and config",
)
def inspect_compose(
    payload: ComposeInspectRequest, db: Session = Depends(get_db)
) -> ComposeProjectDetailSchema:
    return docker_compose_service.inspect_compose_project(db, payload.project_id)


@router.post("/compose/up", summary="Start Compose services (`docker compose up -d`)")
def compose_up(payload: ComposeActionRequest, db: Session = Depends(get_db)) -> dict:
    return docker_compose_service.run_compose_operation(db, "up", payload)


@router.post("/compose/down", summary="Tear down Compose services (`docker compose down`)")
def compose_down(payload: ComposeActionRequest, db: Session = Depends(get_db)) -> dict:
    return docker_compose_service.run_compose_operation(db, "down", payload)


@router.post("/compose/start", summary="Start stopped Compose services")
def compose_start(payload: ComposeActionRequest, db: Session = Depends(get_db)) -> dict:
    return docker_compose_service.run_compose_operation(db, "start", payload)


@router.post("/compose/stop", summary="Stop Compose services")
def compose_stop(payload: ComposeActionRequest, db: Session = Depends(get_db)) -> dict:
    return docker_compose_service.run_compose_operation(db, "stop", payload)


@router.post("/compose/restart", summary="Restart Compose services")
def compose_restart(payload: ComposeActionRequest, db: Session = Depends(get_db)) -> dict:
    return docker_compose_service.run_compose_operation(db, "restart", payload)


@router.post("/compose/pull", summary="Pull Compose service images")
def compose_pull(payload: ComposeActionRequest, db: Session = Depends(get_db)) -> dict:
    return docker_compose_service.run_compose_operation(db, "pull", payload)


@router.post("/compose/build", summary="Build Compose services")
def compose_build(payload: ComposeActionRequest, db: Session = Depends(get_db)) -> dict:
    return docker_compose_service.run_compose_operation(db, "build", payload)


@router.get("/compose/logs", summary="Fetch Docker Compose service logs")
def get_compose_logs(
    project_id: int = Query(...),
    service: Optional[str] = Query(default=None),
    tail: int = Query(default=200, ge=1, le=2000),
    db: Session = Depends(get_db),
) -> dict:
    return docker_compose_service.get_compose_logs(db, project_id, service=service, tail=tail)
