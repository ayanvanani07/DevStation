"""Project registration, discovery, browsing, Git, and OS action routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from database.connection import get_db
from src.schema.project import (
    EditorInfoSchema,
    ProjectActionResponse,
    ProjectCreateRequest,
    ProjectDetailSchema,
    ProjectFavoriteRequest,
    ProjectGitResponse,
    ProjectInspectRequest,
    ProjectInspectResponse,
    ProjectOpenEditorRequest,
    ProjectStructureResponse,
    ProjectSummarySchema,
    ProjectUpdateRequest,
)
from src.services import project_service
from src.services.system_actions import detect_installed_editors

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=List[ProjectSummarySchema], summary="List registered projects")
async def list_projects(
    search: Optional[str] = Query(default=None),
    technology: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    favorite_only: bool = Query(default=False),
    workspace_id: Optional[int] = Query(default=None),
    sort_by: str = Query(default="updated_at"),
    db: Session = Depends(get_db),
) -> List[ProjectSummarySchema]:
    return project_service.list_projects(
        db=db,
        search=search,
        technology=technology,
        category=category,
        favorite_only=favorite_only,
        workspace_id=workspace_id,
        sort_by=sort_by,
    )


@router.get("/editors", response_model=List[EditorInfoSchema], summary="Detect installed editors")
async def list_available_editors() -> List[EditorInfoSchema]:
    return [EditorInfoSchema(**item) for item in detect_installed_editors()]


@router.post(
    "/inspect",
    response_model=ProjectInspectResponse,
    summary="Inspect a local project directory read-only",
)
async def inspect_project_path(
    payload: ProjectInspectRequest,
    db: Session = Depends(get_db),
) -> ProjectInspectResponse:
    return project_service.inspect_candidate_directory(db, payload.path)


@router.post(
    "",
    response_model=ProjectDetailSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Register an existing local project",
)
async def create_project(
    payload: ProjectCreateRequest,
    db: Session = Depends(get_db),
) -> ProjectDetailSchema:
    return project_service.register_project(db, payload)


@router.get("/{project_id}", response_model=ProjectDetailSchema, summary="Get project details")
async def get_project(project_id: int, db: Session = Depends(get_db)) -> ProjectDetailSchema:
    return project_service.get_project_details(db, project_id)


@router.patch("/{project_id}", response_model=ProjectDetailSchema, summary="Update project details")
async def update_project(
    project_id: int,
    payload: ProjectUpdateRequest,
    db: Session = Depends(get_db),
) -> ProjectDetailSchema:
    return project_service.update_project_details(db, project_id, payload)


@router.delete("/{project_id}", summary="Unregister project without deleting files")
async def delete_project(project_id: int, db: Session = Depends(get_db)) -> dict:
    return project_service.unregister_project(db, project_id)


@router.post(
    "/{project_id}/refresh",
    response_model=ProjectDetailSchema,
    summary="Refresh project technology and Git inspection",
)
async def refresh_project(project_id: int, db: Session = Depends(get_db)) -> ProjectDetailSchema:
    return project_service.refresh_project_inspection(db, project_id)


@router.get(
    "/{project_id}/structure",
    response_model=ProjectStructureResponse,
    summary="Browse project directory tree or preview safe text file",
)
async def get_project_structure(
    project_id: int,
    path: str = Query(default=""),
    preview: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> ProjectStructureResponse:
    return project_service.browse_project_structure(db, project_id, relative_path=path, preview=preview)


@router.get(
    "/{project_id}/git",
    response_model=ProjectGitResponse,
    summary="Inspect Git repository status",
)
async def get_project_git(project_id: int, db: Session = Depends(get_db)) -> ProjectGitResponse:
    return project_service.get_project_git_status(db, project_id)


@router.post(
    "/{project_id}/favorite",
    response_model=ProjectDetailSchema,
    summary="Toggle or set project favorite state",
)
async def toggle_favorite(
    project_id: int,
    payload: Optional[ProjectFavoriteRequest] = None,
    db: Session = Depends(get_db),
) -> ProjectDetailSchema:
    explicit = payload.is_favorite if payload else None
    return project_service.toggle_project_favorite(db, project_id, is_favorite=explicit)


@router.post(
    "/{project_id}/open-folder",
    response_model=ProjectActionResponse,
    summary="Open project directory in OS file explorer",
)
async def open_folder(project_id: int, db: Session = Depends(get_db)) -> ProjectActionResponse:
    return project_service.open_folder_action(db, project_id)


@router.post(
    "/{project_id}/open-editor",
    response_model=ProjectActionResponse,
    summary="Open project in an installed code editor",
)
async def open_editor(
    project_id: int,
    payload: Optional[ProjectOpenEditorRequest] = None,
    db: Session = Depends(get_db),
) -> ProjectActionResponse:
    editor_id = payload.editor_id if payload else None
    return project_service.open_editor_action(db, project_id, editor_id=editor_id)
