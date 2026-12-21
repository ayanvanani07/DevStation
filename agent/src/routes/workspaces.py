"""Workspace management and project membership HTTP routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from database.connection import get_db
from src.schema.workspace import (
    WorkspaceAddProjectsRequest,
    WorkspaceCreateRequest,
    WorkspaceDetailSchema,
    WorkspaceSummarySchema,
    WorkspaceUpdateRequest,
)
from src.services import workspace_service

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("", response_model=List[WorkspaceSummarySchema], summary="List workspaces")
async def list_workspaces(
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[WorkspaceSummarySchema]:
    return workspace_service.list_workspaces(db, search=search)


@router.post(
    "",
    response_model=WorkspaceDetailSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Create a workspace",
)
async def create_workspace(
    payload: WorkspaceCreateRequest,
    db: Session = Depends(get_db),
) -> WorkspaceDetailSchema:
    return workspace_service.create_workspace(db, payload)


@router.get("/{workspace_id}", response_model=WorkspaceDetailSchema, summary="Get workspace details")
async def get_workspace(
    workspace_id: int,
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> WorkspaceDetailSchema:
    return workspace_service.get_workspace_details(db, workspace_id, search=search)


@router.patch(
    "/{workspace_id}",
    response_model=WorkspaceDetailSchema,
    summary="Update workspace metadata",
)
async def update_workspace(
    workspace_id: int,
    payload: WorkspaceUpdateRequest,
    db: Session = Depends(get_db),
) -> WorkspaceDetailSchema:
    return workspace_service.update_workspace_details(db, workspace_id, payload)


@router.delete("/{workspace_id}", summary="Delete workspace without deleting projects")
async def delete_workspace(workspace_id: int, db: Session = Depends(get_db)) -> dict:
    return workspace_service.delete_workspace(db, workspace_id)


@router.post(
    "/{workspace_id}/projects",
    response_model=WorkspaceDetailSchema,
    summary="Add projects to a workspace",
)
async def add_workspace_projects(
    workspace_id: int,
    payload: WorkspaceAddProjectsRequest,
    db: Session = Depends(get_db),
) -> WorkspaceDetailSchema:
    return workspace_service.add_projects_to_workspace(db, workspace_id, payload.project_ids)


@router.delete(
    "/{workspace_id}/projects/{project_id}",
    response_model=WorkspaceDetailSchema,
    summary="Remove a project from a workspace",
)
async def remove_workspace_project(
    workspace_id: int,
    project_id: int,
    db: Session = Depends(get_db),
) -> WorkspaceDetailSchema:
    return workspace_service.remove_project_from_workspace(db, workspace_id, project_id)
