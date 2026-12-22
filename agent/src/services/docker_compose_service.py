"""Service layer for safe Docker Compose discovery, inspection, lifecycle operations, and logs."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy import asc, select
from sqlalchemy.orm import Session

from src.integrations.docker import compose_adapter
from src.integrations.docker.base import DockerIntegrationError
from src.models.activity import Activity
from src.models.project import Project
from src.schema.docker_schema import (
    ComposeActionRequest,
    ComposeProjectDetailSchema,
    ComposeProjectSummarySchema,
)


def _resolve_approved_compose_project(db: Session, project_id: int) -> tuple[Project, Path, Path]:
    proj = db.get(Project, project_id)
    if proj is None:
        raise HTTPException(
            status_code=404,
            detail=f"Registered project {project_id} not found. Register projects under /projects first.",
        )
    project_dir = Path(proj.path).resolve()
    if not project_dir.is_dir():
        raise HTTPException(
            status_code=400, detail=f"Project directory no longer exists: {project_dir}"
        )
    compose_file = compose_adapter.find_compose_file(project_dir)
    if compose_file is None:
        raise HTTPException(
            status_code=404,
            detail=f"No compose.yaml / docker-compose.yml file found inside '{proj.name}'.",
        )
    return proj, project_dir, compose_file


def discover_compose_projects(db: Session) -> List[ComposeProjectSummarySchema]:
    """Read-only scan for Compose files inside registered DevStation project roots."""
    projects = db.scalars(select(Project).order_by(asc(Project.name))).all()
    discovered: List[ComposeProjectSummarySchema] = []
    for proj in projects:
        project_dir = Path(proj.path)
        if not project_dir.is_dir():
            continue
        compose_file = compose_adapter.find_compose_file(project_dir)
        if compose_file is not None:
            discovered.append(
                ComposeProjectSummarySchema(
                    project_id=proj.id,
                    project_name=proj.name,
                    project_path=str(project_dir),
                    compose_file=str(compose_file),
                )
            )
    return discovered


def inspect_compose_project(db: Session, project_id: int) -> ComposeProjectDetailSchema:
    proj, project_dir, compose_file = _resolve_approved_compose_project(db, project_id)
    try:
        data = compose_adapter.inspect_compose_project(project_dir, compose_file)
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    return ComposeProjectDetailSchema(
        project_id=proj.id,
        project_name=proj.name,
        project_path=str(project_dir),
        compose_file=str(compose_file),
        **{k: v for k, v in data.items() if k not in {"compose_file", "project_dir"}},
    )


def run_compose_operation(
    db: Session, operation: str, payload: ComposeActionRequest
) -> Dict[str, object]:
    if operation in {"down", "up", "build", "pull"} and not payload.confirm_action:
        raise HTTPException(
            status_code=409,
            detail=f"Executing 'docker compose {operation}' requires explicit confirmation (confirm_action=true).",
        )
    proj, project_dir, compose_file = _resolve_approved_compose_project(db, payload.project_id)
    try:
        res = compose_adapter.run_compose_operation(
            project_dir,
            compose_file,
            operation,
            build=payload.build,
            remove_volumes=payload.remove_volumes,
        )
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    db.add(
        Activity(
            entity_type="docker_compose",
            entity_id=proj.id,
            project_id=proj.id,
            action=f"docker.compose_{operation}",
            message=f"Executed 'docker compose {operation}' in project '{proj.name}'.",
        )
    )
    db.commit()
    return {**res, "project_id": proj.id, "project_name": proj.name}


def get_compose_logs(
    db: Session, project_id: int, *, service: Optional[str] = None, tail: int = 200
) -> Dict[str, object]:
    proj, project_dir, compose_file = _resolve_approved_compose_project(db, project_id)
    try:
        lines = compose_adapter.get_compose_logs(
            project_dir, compose_file, service=service, tail=tail
        )
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return {
        "project_id": proj.id,
        "project_name": proj.name,
        "lines": lines,
    }
