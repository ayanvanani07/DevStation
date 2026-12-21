"""Business logic service for Workspaces and many-to-many project memberships."""

import logging
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session, selectinload

from database.base import utc_now
from src.models.activity import Activity
from src.models.project import Project
from src.models.workspace import Workspace, WorkspaceProject
from src.schema.project import ProjectSummarySchema
from src.schema.workspace import (
    WorkspaceCreateRequest,
    WorkspaceDetailSchema,
    WorkspaceSummarySchema,
    WorkspaceUpdateRequest,
)

logger = logging.getLogger("devstation.workspaces")


def _to_project_summary(project: Project) -> ProjectSummarySchema:
    return ProjectSummarySchema(
        id=project.id,
        name=project.name,
        path=project.path,
        description=project.description,
        category=project.category,
        primary_technology=project.primary_technology,
        detected_technologies=list(project.detected_technologies or []),
        detected_frameworks=list(project.detected_frameworks or []),
        package_manager=project.package_manager,
        tags=list(project.tags or []),
        has_git=project.has_git,
        git_branch=project.git_branch,
        git_remote_url=project.git_remote_url,
        is_favorite=project.is_favorite,
        last_opened_at=project.last_opened_at,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def _to_workspace_summary(workspace: Workspace) -> WorkspaceSummarySchema:
    return WorkspaceSummarySchema(
        id=workspace.id,
        name=workspace.name,
        description=workspace.description,
        is_default=workspace.is_default,
        project_count=len(workspace.projects),
        last_used_at=workspace.last_used_at,
        created_at=workspace.created_at,
        updated_at=workspace.updated_at,
    )


def _to_workspace_detail(
    workspace: Workspace, project_search: Optional[str] = None
) -> WorkspaceDetailSchema:
    summary = _to_workspace_summary(workspace)
    search_term = (project_search or "").strip().lower()
    projects: List[ProjectSummarySchema] = []
    for project in sorted(workspace.projects, key=lambda p: p.name.lower()):
        if search_term:
            haystack = (
                f"{project.name} {project.path} {project.primary_technology} "
                f"{' '.join(project.detected_frameworks or [])}"
            ).lower()
            if search_term not in haystack:
                continue
        projects.append(_to_project_summary(project))

    return WorkspaceDetailSchema(**summary.model_dump(), projects=projects)


def _get_workspace_or_404(db: Session, workspace_id: int) -> Workspace:
    workspace = (
        db.query(Workspace)
        .options(selectinload(Workspace.projects))
        .filter(Workspace.id == workspace_id)
        .first()
    )
    if workspace is None:
        raise HTTPException(status_code=404, detail=f"Workspace {workspace_id} not found.")
    return workspace


def list_workspaces(db: Session, search: Optional[str] = None) -> List[WorkspaceSummarySchema]:
    """List all workspaces ordered by default, recently used, and name."""
    rows = (
        db.query(Workspace)
        .options(selectinload(Workspace.projects))
        .order_by(desc(Workspace.is_default), desc(Workspace.last_used_at), asc(Workspace.name))
        .all()
    )

    search_term = (search or "").strip().lower()
    results: List[WorkspaceSummarySchema] = []
    for ws in rows:
        if search_term:
            haystack = f"{ws.name} {ws.description or ''}".lower()
            if search_term not in haystack:
                continue
        results.append(_to_workspace_summary(ws))
    return results


def create_workspace(db: Session, payload: WorkspaceCreateRequest) -> WorkspaceDetailSchema:
    """Create a workspace and optionally attach existing projects."""
    cleaned_name = payload.name.strip()
    if not cleaned_name:
        raise HTTPException(status_code=400, detail="Workspace name cannot be empty.")

    duplicate = db.query(Workspace).filter(Workspace.name == cleaned_name).first()
    if duplicate is not None:
        raise HTTPException(
            status_code=409, detail=f"Workspace '{cleaned_name}' already exists."
        )

    if payload.is_default:
        db.query(Workspace).update({Workspace.is_default: False})

    workspace = Workspace(
        name=cleaned_name,
        description=(payload.description or "").strip() or None,
        is_default=payload.is_default,
        last_used_at=utc_now(),
    )
    db.add(workspace)
    db.flush()

    unique_project_ids = list(dict.fromkeys(payload.project_ids))
    for pid in unique_project_ids:
        project = db.query(Project).filter(Project.id == pid).first()
        if project is None:
            raise HTTPException(status_code=404, detail=f"Project {pid} not found.")
        db.add(WorkspaceProject(workspace_id=workspace.id, project_id=pid))

    db.add(
        Activity(
            entity_type="workspace",
            entity_id=workspace.id,
            action="workspace.created",
            message=f"Created workspace '{workspace.name}'.",
        )
    )
    db.commit()
    logger.info("Created workspace id=%s name=%s", workspace.id, workspace.name)
    return _to_workspace_detail(_get_workspace_or_404(db, workspace.id))


def get_workspace_details(
    db: Session, workspace_id: int, search: Optional[str] = None
) -> WorkspaceDetailSchema:
    """Return workspace details and record recent workspace usage."""
    workspace = _get_workspace_or_404(db, workspace_id)
    workspace.last_used_at = utc_now()
    db.commit()
    return _to_workspace_detail(_get_workspace_or_404(db, workspace_id), project_search=search)


def update_workspace_details(
    db: Session, workspace_id: int, payload: WorkspaceUpdateRequest
) -> WorkspaceDetailSchema:
    """Update workspace name, description, or default status."""
    workspace = _get_workspace_or_404(db, workspace_id)

    if payload.name is not None:
        cleaned_name = payload.name.strip()
        if not cleaned_name:
            raise HTTPException(status_code=400, detail="Workspace name cannot be empty.")
        duplicate = (
            db.query(Workspace)
            .filter(Workspace.name == cleaned_name, Workspace.id != workspace_id)
            .first()
        )
        if duplicate is not None:
            raise HTTPException(
                status_code=409, detail=f"Workspace '{cleaned_name}' already exists."
            )
        workspace.name = cleaned_name

    if payload.description is not None:
        workspace.description = payload.description.strip() or None

    if payload.is_default is not None:
        if payload.is_default:
            db.query(Workspace).filter(Workspace.id != workspace_id).update(
                {Workspace.is_default: False}
            )
        workspace.is_default = payload.is_default

    workspace.last_used_at = utc_now()
    db.commit()
    return _to_workspace_detail(_get_workspace_or_404(db, workspace.id))


def delete_workspace(db: Session, workspace_id: int) -> dict:
    """Delete a workspace without deleting its member projects or physical directories."""
    workspace = _get_workspace_or_404(db, workspace_id)
    name = workspace.name
    db.delete(workspace)
    db.commit()
    logger.info("Deleted workspace id=%s name=%s (projects preserved)", workspace_id, name)
    return {
        "deleted": True,
        "workspace_id": workspace_id,
        "message": f"Workspace '{name}' deleted. Projects inside it were preserved.",
    }


def add_projects_to_workspace(
    db: Session, workspace_id: int, project_ids: List[int]
) -> WorkspaceDetailSchema:
    """Attach one or more registered projects to a workspace, preventing duplicates."""
    workspace = _get_workspace_or_404(db, workspace_id)
    existing_ids = {p.id for p in workspace.projects}

    added_names: List[str] = []
    for pid in dict.fromkeys(project_ids):
        project = db.query(Project).filter(Project.id == pid).first()
        if project is None:
            raise HTTPException(status_code=404, detail=f"Project {pid} not found.")
        if pid in existing_ids:
            raise HTTPException(
                status_code=409,
                detail=f"Project '{project.name}' is already in workspace '{workspace.name}'.",
            )
        db.add(WorkspaceProject(workspace_id=workspace.id, project_id=pid))
        db.add(
            Activity(
                entity_type="workspace",
                entity_id=workspace.id,
                project_id=project.id,
                action="workspace.project_added",
                message=f"Added '{project.name}' to workspace '{workspace.name}'.",
            )
        )
        added_names.append(project.name)

    workspace.last_used_at = utc_now()
    db.commit()
    logger.info("Added projects %s to workspace id=%s", added_names, workspace.id)
    return _to_workspace_detail(_get_workspace_or_404(db, workspace.id))


def remove_project_from_workspace(
    db: Session, workspace_id: int, project_id: int
) -> WorkspaceDetailSchema:
    """Remove a project association from a workspace without deleting the project."""
    workspace = _get_workspace_or_404(db, workspace_id)
    link = (
        db.query(WorkspaceProject)
        .filter(
            WorkspaceProject.workspace_id == workspace_id,
            WorkspaceProject.project_id == project_id,
        )
        .first()
    )
    if link is None:
        raise HTTPException(
            status_code=404,
            detail=f"Project {project_id} is not assigned to workspace {workspace_id}.",
        )

    project = db.query(Project).filter(Project.id == project_id).first()
    db.delete(link)
    if project is not None:
        db.add(
            Activity(
                entity_type="workspace",
                entity_id=workspace.id,
                project_id=project.id,
                action="workspace.project_removed",
                message=f"Removed '{project.name}' from workspace '{workspace.name}'.",
            )
        )

    workspace.last_used_at = utc_now()
    db.commit()
    return _to_workspace_detail(_get_workspace_or_404(db, workspace.id))
