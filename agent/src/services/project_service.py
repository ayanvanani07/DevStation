"""Business logic service for Project registration, discovery, browsing, and actions."""

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session, selectinload

from database.base import utc_now
from src.models.activity import Activity
from src.models.project import Project, ProjectTechnology
from src.models.workspace import Workspace, WorkspaceProject
from src.schema.project import (
    EditorInfoSchema,
    ProjectActionResponse,
    ProjectActivitySchema,
    ProjectCreateRequest,
    ProjectDetailSchema,
    ProjectGitResponse,
    ProjectInspectResponse,
    ProjectStructureResponse,
    ProjectSummarySchema,
    ProjectTechnologySchema,
    ProjectUpdateRequest,
    ProjectWorkspaceRef,
    StructureEntrySchema,
)
from src.services.discovery_service import DiscoveryResult, inspect_project_directory
from src.services.git_service import inspect_project_git
from src.services.system_actions import (
    ActionUnavailableError,
    detect_installed_editors,
    open_project_folder,
    open_project_in_editor,
)
from src.utils.path_security import (
    PathValidationError,
    is_sensitive_filename,
    resolve_safe_subpath,
    validate_project_directory,
)

logger = logging.getLogger("devstation.projects")

_MAX_PREVIEW_BYTES = 64 * 1024


def _record_activity(
    db: Session,
    entity_type: str,
    entity_id: Optional[int],
    project_id: Optional[int],
    action: str,
    message: str,
) -> None:
    db.add(
        Activity(
            entity_type=entity_type,
            entity_id=entity_id,
            project_id=project_id,
            action=action,
            message=message,
        )
    )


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


def _to_project_detail(db: Session, project: Project) -> ProjectDetailSchema:
    activities = (
        db.query(Activity)
        .filter(Activity.project_id == project.id)
        .order_by(desc(Activity.created_at), desc(Activity.id))
        .limit(25)
        .all()
    )
    editors = [EditorInfoSchema(**item) for item in detect_installed_editors()]
    summary = _to_project_summary(project)
    return ProjectDetailSchema(
        **summary.model_dump(),
        technologies=[
            ProjectTechnologySchema(
                id=t.id,
                name=t.name,
                category=t.category,
                version=t.version,
                detection_source=t.detection_source,
            )
            for t in project.technologies
        ],
        workspaces=[
            ProjectWorkspaceRef(id=w.id, name=w.name, is_default=w.is_default)
            for w in project.workspaces
        ],
        activities=[
            ProjectActivitySchema(
                id=a.id,
                action=a.action,
                message=a.message,
                created_at=a.created_at,
            )
            for a in activities
        ],
        available_editors=editors,
    )


def _apply_discovery_to_project(project: Project, discovery: DiscoveryResult) -> None:
    project.detected_technologies = discovery.detected_technologies
    project.detected_frameworks = discovery.detected_frameworks
    project.package_manager = discovery.package_manager
    project.has_git = discovery.has_git
    project.git_branch = discovery.git_branch
    if discovery.git_remote_url and not project.git_remote_url:
        project.git_remote_url = discovery.git_remote_url

    project.technologies.clear()
    for item in discovery.technology_items:
        project.technologies.append(
            ProjectTechnology(
                name=item.name,
                category=item.category,
                version=item.version,
                detection_source=item.detection_source,
            )
        )


def _get_project_or_404(db: Session, project_id: int) -> Project:
    project = (
        db.query(Project)
        .options(selectinload(Project.technologies), selectinload(Project.workspaces))
        .filter(Project.id == project_id)
        .first()
    )
    if project is None:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found.")
    return project


def inspect_candidate_directory(db: Session, raw_path: str) -> ProjectInspectResponse:
    """Validate and inspect a directory read-only prior to registration."""
    try:
        resolved, norm_key = validate_project_directory(raw_path)
    except PathValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    existing = db.query(Project).filter(Project.normalized_path == norm_key).first()
    discovery = inspect_project_directory(resolved)

    return ProjectInspectResponse(
        suggested_name=discovery.suggested_name,
        path=discovery.path,
        primary_technology=discovery.primary_technology,
        detected_technologies=discovery.detected_technologies,
        detected_frameworks=discovery.detected_frameworks,
        package_manager=discovery.package_manager,
        manifest_files=discovery.manifest_files,
        has_git=discovery.has_git,
        git_branch=discovery.git_branch,
        git_remote_url=discovery.git_remote_url,
        last_modified_at=discovery.last_modified_at,
        already_registered=existing is not None,
        existing_project_id=existing.id if existing else None,
        technology_items=[
            ProjectTechnologySchema(
                name=t.name,
                category=t.category,
                version=t.version,
                detection_source=t.detection_source,
            )
            for t in discovery.technology_items
        ],
    )


def register_project(db: Session, payload: ProjectCreateRequest) -> ProjectDetailSchema:
    """Register an existing local directory without copying or modifying project files."""
    try:
        resolved, norm_key = validate_project_directory(payload.path)
    except PathValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    existing = db.query(Project).filter(Project.normalized_path == norm_key).first()
    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Directory is already registered under project '{existing.name}'.",
        )

    workspace = None
    if payload.workspace_id is not None:
        workspace = db.query(Workspace).filter(Workspace.id == payload.workspace_id).first()
        if workspace is None:
            raise HTTPException(
                status_code=404,
                detail=f"Target workspace {payload.workspace_id} not found.",
            )

    discovery = inspect_project_directory(resolved)
    cleaned_name = (payload.name or "").strip() or discovery.suggested_name
    cleaned_tech = (payload.primary_technology or "").strip() or discovery.primary_technology
    cleaned_tags = sorted({tag.strip() for tag in payload.tags if tag and tag.strip()})

    project = Project(
        name=cleaned_name,
        path=str(resolved),
        normalized_path=norm_key,
        description=(payload.description or "").strip() or None,
        category=(payload.category or "application").strip() or "application",
        primary_technology=cleaned_tech,
        tags=cleaned_tags,
        git_remote_url=(payload.git_remote_url or "").strip() or discovery.git_remote_url,
        is_favorite=payload.is_favorite,
    )
    _apply_discovery_to_project(project, discovery)

    db.add(project)
    db.flush()

    if workspace is not None:
        db.add(WorkspaceProject(workspace_id=workspace.id, project_id=project.id))
        workspace.last_used_at = utc_now()

    _record_activity(
        db,
        entity_type="project",
        entity_id=project.id,
        project_id=project.id,
        action="project.registered",
        message=f"Registered project '{project.name}' at {project.path}.",
    )
    db.commit()

    logger.info("Registered project id=%s name=%s", project.id, project.name)
    return _to_project_detail(db, _get_project_or_404(db, project.id))


def list_projects(
    db: Session,
    search: Optional[str] = None,
    technology: Optional[str] = None,
    category: Optional[str] = None,
    favorite_only: bool = False,
    workspace_id: Optional[int] = None,
    sort_by: str = "updated_at",
) -> List[ProjectSummarySchema]:
    """List registered projects with optional search, filters, and sorting."""
    query = db.query(Project)

    if workspace_id is not None:
        query = query.join(WorkspaceProject, WorkspaceProject.project_id == Project.id).filter(
            WorkspaceProject.workspace_id == workspace_id
        )

    if favorite_only:
        query = query.filter(Project.is_favorite.is_(True))

    if category and category.lower() != "all":
        query = query.filter(Project.category == category)

    if sort_by == "name":
        query = query.order_by(asc(Project.name))
    elif sort_by == "last_opened":
        query = query.order_by(desc(Project.last_opened_at), desc(Project.updated_at))
    elif sort_by == "created_at":
        query = query.order_by(desc(Project.created_at))
    else:
        query = query.order_by(desc(Project.is_favorite), desc(Project.updated_at))

    rows = query.all()

    search_term = (search or "").strip().lower()
    tech_filter = (technology or "").strip().lower()

    results: List[ProjectSummarySchema] = []
    for project in rows:
        if search_term:
            haystack = " ".join(
                [
                    project.name,
                    project.path,
                    project.description or "",
                    project.primary_technology,
                    " ".join(project.detected_technologies or []),
                    " ".join(project.detected_frameworks or []),
                    " ".join(project.tags or []),
                ]
            ).lower()
            if search_term not in haystack:
                continue

        if tech_filter and tech_filter != "all":
            tech_pool = {
                project.primary_technology.lower(),
                *(t.lower() for t in (project.detected_technologies or [])),
                *(f.lower() for f in (project.detected_frameworks or [])),
            }
            if tech_filter not in tech_pool:
                continue

        results.append(_to_project_summary(project))

    return results


def get_project_details(db: Session, project_id: int) -> ProjectDetailSchema:
    """Return full details for a single registered project."""
    project = _get_project_or_404(db, project_id)
    return _to_project_detail(db, project)


def update_project_details(
    db: Session, project_id: int, payload: ProjectUpdateRequest
) -> ProjectDetailSchema:
    """Update editable metadata on a registered project."""
    project = _get_project_or_404(db, project_id)

    if payload.name is not None:
        cleaned = payload.name.strip()
        if not cleaned:
            raise HTTPException(status_code=400, detail="Project name cannot be empty.")
        project.name = cleaned
    if payload.description is not None:
        project.description = payload.description.strip() or None
    if payload.category is not None:
        project.category = payload.category.strip() or project.category
    if payload.primary_technology is not None:
        project.primary_technology = payload.primary_technology.strip() or project.primary_technology
    if payload.tags is not None:
        project.tags = sorted({tag.strip() for tag in payload.tags if tag and tag.strip()})
    if payload.git_remote_url is not None:
        project.git_remote_url = payload.git_remote_url.strip() or None
    if payload.is_favorite is not None:
        project.is_favorite = payload.is_favorite

    _record_activity(
        db,
        entity_type="project",
        entity_id=project.id,
        project_id=project.id,
        action="project.updated",
        message=f"Updated settings for project '{project.name}'.",
    )
    db.commit()
    return _to_project_detail(db, _get_project_or_404(db, project.id))


def unregister_project(db: Session, project_id: int) -> dict:
    """Remove project registration from DevStation without deleting physical files."""
    project = _get_project_or_404(db, project_id)
    name = project.name
    path = project.path

    _record_activity(
        db,
        entity_type="project",
        entity_id=project_id,
        project_id=None,
        action="project.unregistered",
        message=f"Removed project '{name}' ({path}) from DevStation.",
    )
    db.delete(project)
    db.commit()
    logger.info("Unregistered project id=%s name=%s (files preserved)", project_id, name)
    return {
        "removed": True,
        "project_id": project_id,
        "message": f"Project '{name}' was removed from DevStation. Files on disk were not modified.",
    }


def refresh_project_inspection(db: Session, project_id: int) -> ProjectDetailSchema:
    """Re-run read-only technology and Git inspection for a registered project."""
    project = _get_project_or_404(db, project_id)
    project_root = Path(project.path)
    if not project_root.is_dir():
        raise HTTPException(
            status_code=400,
            detail=f"Registered project directory no longer exists on disk: {project.path}",
        )

    discovery = inspect_project_directory(project_root)
    if project.primary_technology == "unknown" and discovery.primary_technology != "unknown":
        project.primary_technology = discovery.primary_technology
    _apply_discovery_to_project(project, discovery)

    _record_activity(
        db,
        entity_type="project",
        entity_id=project.id,
        project_id=project.id,
        action="project.refreshed",
        message=f"Refreshed technology inspection for '{project.name}'.",
    )
    db.commit()
    return _to_project_detail(db, _get_project_or_404(db, project.id))


def toggle_project_favorite(
    db: Session, project_id: int, is_favorite: Optional[bool] = None
) -> ProjectDetailSchema:
    """Toggle or set favorite flag for a project."""
    project = _get_project_or_404(db, project_id)
    project.is_favorite = (not project.is_favorite) if is_favorite is None else is_favorite

    _record_activity(
        db,
        entity_type="project",
        entity_id=project.id,
        project_id=project.id,
        action="project.favorite",
        message=(
            f"Marked '{project.name}' as favorite."
            if project.is_favorite
            else f"Removed '{project.name}' from favorites."
        ),
    )
    db.commit()
    return _to_project_detail(db, _get_project_or_404(db, project.id))


def browse_project_structure(
    db: Session, project_id: int, relative_path: str = "", preview: bool = False
) -> ProjectStructureResponse:
    """Browse directories or read safe non-sensitive text previews inside a project root."""
    project = _get_project_or_404(db, project_id)
    project_root = Path(project.path).resolve()
    if not project_root.is_dir():
        raise HTTPException(status_code=400, detail="Project directory is missing on disk.")

    try:
        target = resolve_safe_subpath(project_root, relative_path)
    except PathValidationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    if not target.exists():
        raise HTTPException(status_code=404, detail="Requested path does not exist inside project.")

    rel_norm = "" if target == project_root else target.relative_to(project_root).as_posix()
    parent_rel: Optional[str] = None
    if target != project_root:
        parent = target.parent
        parent_rel = "" if parent == project_root else parent.relative_to(project_root).as_posix()

    if target.is_dir():
        entries: List[StructureEntrySchema] = []
        try:
            children = sorted(
                target.iterdir(),
                key=lambda item: (not item.is_dir(), item.name.lower()),
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail="Directory is not readable.") from exc

        for child in children:
            if child.name == ".git":
                continue
            is_dir = child.is_dir()
            sensitive = False if is_dir else is_sensitive_filename(child.name)
            try:
                stat = child.stat()
                size = None if is_dir else stat.st_size
                modified_at = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat()
            except OSError:
                size = None
                modified_at = None

            entries.append(
                StructureEntrySchema(
                    name=child.name,
                    relative_path=child.relative_to(project_root).as_posix(),
                    is_directory=is_dir,
                    size=size,
                    modified_at=modified_at,
                    is_sensitive=sensitive,
                )
            )

        return ProjectStructureResponse(
            project_id=project.id,
            current_path=rel_norm,
            parent_path=parent_rel,
            mode="directory",
            entries=entries,
        )

    if not preview:
        return ProjectStructureResponse(
            project_id=project.id,
            current_path=rel_norm,
            parent_path=parent_rel,
            mode="file",
        )

    if is_sensitive_filename(target.name):
        raise HTTPException(
            status_code=403,
            detail="Preview blocked: sensitive files and secrets are hidden for security.",
        )

    try:
        size = target.stat().st_size
        if size > _MAX_PREVIEW_BYTES:
            return ProjectStructureResponse(
                project_id=project.id,
                current_path=rel_norm,
                parent_path=parent_rel,
                mode="file",
                preview_blocked=True,
                preview_reason=f"File exceeds {_MAX_PREVIEW_BYTES // 1024} KB preview limit.",
            )
        raw_bytes = target.read_bytes()
        if b"\x00" in raw_bytes:
            return ProjectStructureResponse(
                project_id=project.id,
                current_path=rel_norm,
                parent_path=parent_rel,
                mode="file",
                preview_blocked=True,
                preview_reason="Binary files cannot be previewed as text.",
            )
        content = raw_bytes.decode("utf-8", errors="replace")
    except OSError as exc:
        raise HTTPException(status_code=400, detail=f"Unable to read file: {exc}") from exc

    return ProjectStructureResponse(
        project_id=project.id,
        current_path=rel_norm,
        parent_path=parent_rel,
        mode="file",
        file_content=content,
    )


def get_project_git_status(db: Session, project_id: int) -> ProjectGitResponse:
    """Return live read-only Git repository inspection for a project."""
    project = _get_project_or_404(db, project_id)
    project_root = Path(project.path)
    if not project_root.is_dir():
        return ProjectGitResponse(
            is_git_repo=False,
            error=f"Project directory no longer exists: {project.path}",
        )
    data = inspect_project_git(project_root)
    return ProjectGitResponse(**data)


def open_folder_action(db: Session, project_id: int) -> ProjectActionResponse:
    """Open the registered project directory in the host OS file manager."""
    project = _get_project_or_404(db, project_id)
    try:
        open_project_folder(Path(project.path))
    except ActionUnavailableError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    project.last_opened_at = utc_now()
    _record_activity(
        db,
        entity_type="project",
        entity_id=project.id,
        project_id=project.id,
        action="project.opened_folder",
        message=f"Opened project folder for '{project.name}'.",
    )
    db.commit()
    return ProjectActionResponse(success=True, message=f"Opened folder: {project.path}")


def open_editor_action(
    db: Session, project_id: int, editor_id: Optional[str] = None
) -> ProjectActionResponse:
    """Launch a detected code editor for the registered project directory."""
    project = _get_project_or_404(db, project_id)
    try:
        chosen = open_project_in_editor(Path(project.path), editor_id=editor_id)
    except ActionUnavailableError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    project.last_opened_at = utc_now()
    _record_activity(
        db,
        entity_type="project",
        entity_id=project.id,
        project_id=project.id,
        action="project.opened_editor",
        message=f"Opened '{project.name}' in {chosen['name']}.",
    )
    db.commit()
    return ProjectActionResponse(
        success=True,
        message=f"Launched {chosen['name']} for '{project.name}'.",
        editor=EditorInfoSchema(**chosen),
    )
