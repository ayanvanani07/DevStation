"""Pydantic schemas for Phase 9 Docker & DevOps Management."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class DockerStatusSchema(BaseModel):
    cli_available: bool
    cli_version: Optional[str] = None
    executable_path: Optional[str] = None
    compose_available: bool
    compose_version: Optional[str] = None
    daemon_running: bool
    engine_status: str  # running | daemon_stopped | permission_denied | not_installed | connection_failed
    engine_version: Optional[str] = None
    active_context: Optional[str] = None
    operating_system: Optional[str] = None
    storage_driver: Optional[str] = None
    troubleshooting: Optional[str] = None


class DockerInfoSchema(BaseModel):
    server_version: Optional[str] = None
    operating_system: Optional[str] = None
    os_type: Optional[str] = None
    architecture: Optional[str] = None
    driver: Optional[str] = None
    cpus: Optional[int] = None
    memory_total_bytes: Optional[int] = None
    containers: Optional[int] = None
    containers_running: Optional[int] = None
    containers_paused: Optional[int] = None
    containers_stopped: Optional[int] = None
    images: Optional[int] = None
    docker_root_dir: Optional[str] = None


class DockerContextSchema(BaseModel):
    name: str
    description: Optional[str] = None
    docker_endpoint: Optional[str] = None
    current: bool = False
    error: Optional[str] = None


class DockerContextSwitchRequest(BaseModel):
    context_name: str = Field(..., min_length=1, max_length=128)
    confirm_switch: bool = False


class DockerEnvEntrySchema(BaseModel):
    key: str
    value: str
    is_sensitive: bool = False


class ContainerSummarySchema(BaseModel):
    id: str
    short_id: str
    name: str
    image: str
    state: str
    status: str
    created_at: Optional[str] = None
    ports: List[str] = Field(default_factory=list)
    networks: List[str] = Field(default_factory=list)
    command: Optional[str] = None


class ContainerDetailSchema(BaseModel):
    id: str
    short_id: str
    name: str
    image: str
    state: str
    running: bool
    paused: bool
    exit_code: Optional[int] = None
    restart_count: int = 0
    created_at: Optional[str] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    ports: List[str] = Field(default_factory=list)
    mounts: List[Dict[str, Any]] = Field(default_factory=list)
    networks: Dict[str, Any] = Field(default_factory=dict)
    env: List[DockerEnvEntrySchema] = Field(default_factory=list)
    restart_policy: Optional[str] = None


class ContainerRemoveRequest(BaseModel):
    force: bool = False
    confirm_remove: bool = False


class ContainerStatsSchema(BaseModel):
    container_id: str
    available: bool
    name: Optional[str] = None
    cpu_percent: Optional[str] = None
    mem_usage: Optional[str] = None
    mem_percent: Optional[str] = None
    net_io: Optional[str] = None
    block_io: Optional[str] = None
    pids: Optional[str] = None


class ContainerExecRequest(BaseModel):
    command: str = Field(..., min_length=1, max_length=4000)
    shell: str = Field(default="/bin/sh")
    workdir: Optional[str] = Field(default=None, max_length=512)
    timeout_seconds: float = Field(default=20.0, ge=1.0, le=60.0)


class ContainerExecResponse(BaseModel):
    container_id: str
    shell: str
    command: str
    exit_code: int
    stdout: str
    stderr: str
    executed_inside_container: bool = True


class DockerImageSummarySchema(BaseModel):
    id: str
    short_id: str
    repository: str
    tag: str
    size: str
    created_since: Optional[str] = None
    created_at: Optional[str] = None


class DockerImageDetailSchema(BaseModel):
    id: str
    short_id: str
    repo_tags: List[str] = Field(default_factory=list)
    repo_digests: List[str] = Field(default_factory=list)
    size_bytes: Optional[int] = None
    created_at: Optional[str] = None
    architecture: Optional[str] = None
    os: Optional[str] = None
    exposed_ports: List[str] = Field(default_factory=list)
    layers: List[Dict[str, Any]] = Field(default_factory=list)
    associated_containers: List[Dict[str, Any]] = Field(default_factory=list)


class ImagePullRequest(BaseModel):
    image: str = Field(..., min_length=1, max_length=256)


class ImageRemoveRequest(BaseModel):
    force: bool = False
    confirm_remove: bool = False


class DockerVolumeSummarySchema(BaseModel):
    name: str
    driver: str
    mountpoint: Optional[str] = None
    scope: Optional[str] = None


class DockerVolumeDetailSchema(DockerVolumeSummarySchema):
    created_at: Optional[str] = None
    labels: Dict[str, Any] = Field(default_factory=dict)
    options: Dict[str, Any] = Field(default_factory=dict)
    associated_containers: List[Dict[str, Any]] = Field(default_factory=list)


class VolumeCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    driver: str = Field(default="local", min_length=1, max_length=64)


class VolumeRemoveRequest(BaseModel):
    force: bool = False
    confirm_permanent_data_loss: bool = False


class DockerNetworkSummarySchema(BaseModel):
    id: str
    short_id: str
    name: str
    driver: str
    scope: str


class DockerNetworkDetailSchema(DockerNetworkSummarySchema):
    internal: bool = False
    created_at: Optional[str] = None
    ipam: List[Dict[str, Any]] = Field(default_factory=list)
    connected_containers: List[Dict[str, Any]] = Field(default_factory=list)


class NetworkCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    driver: str = Field(default="bridge", min_length=1, max_length=64)
    subnet: Optional[str] = Field(default=None, max_length=64)


class NetworkRemoveRequest(BaseModel):
    confirm_remove: bool = False


class ComposeProjectSummarySchema(BaseModel):
    project_id: int
    project_name: str
    project_path: str
    compose_file: str


class ComposeProjectDetailSchema(ComposeProjectSummarySchema):
    compose_name: str
    services: List[Dict[str, Any]] = Field(default_factory=list)
    volumes: List[str] = Field(default_factory=list)
    networks: List[str] = Field(default_factory=list)


class ComposeInspectRequest(BaseModel):
    project_id: int


class ComposeActionRequest(BaseModel):
    project_id: int
    build: bool = False
    remove_volumes: bool = False
    confirm_action: bool = False
