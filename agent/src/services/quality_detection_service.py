"""Service layer for project-specific quality tool detection and caching."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.integrations.quality.base import DetectedQualityTool
from src.integrations.quality.registry import quality_tool_registry
from src.models.activity import Activity
from src.models.project import Project
from src.schema.quality_schema import DetectedQualityToolSchema, ProjectToolsResponse
from src.utils.path_security import PathValidationError, validate_project_directory

_SCAN_CACHE: Dict[int, tuple[datetime, List[DetectedQualityTool]]] = {}


def clear_detection_cache(project_id: Optional[int] = None) -> None:
    if project_id is None:
        _SCAN_CACHE.clear()
    else:
        _SCAN_CACHE.pop(project_id, None)


def resolve_project_and_root(db: Session, project_id: int) -> Tuple[Project, Path]:
    """Fetch registered project and validate its root directory safely."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found.")
    try:
        resolved_root, _ = validate_project_directory(project.path)
    except PathValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return project, resolved_root


def detect_tools_for_project(
    db: Session,
    project_id: int,
    force_scan: bool = False,
) -> ProjectToolsResponse:
    """Detect testing, linting, formatting, type-checking, and coverage tools in a project."""
    project, root = resolve_project_and_root(db, project_id)

    cached = _SCAN_CACHE.get(project_id)
    if cached and not force_scan:
        scanned_at, tools = cached
    else:
        tools = quality_tool_registry.detect_for_project(root)
        scanned_at = datetime.now(timezone.utc)
        _SCAN_CACHE[project_id] = (scanned_at, tools)
        if force_scan:
            installed_count = sum(1 for t in tools if t.installed)
            db.add(
                Activity(
                    entity_type="quality",
                    project_id=project.id,
                    action="quality.tools_scanned",
                    message=f"Scanned quality tools for '{project.name}': {installed_count} installed, {len(tools) - installed_count} missing.",
                )
            )
            db.commit()

    installed_count = sum(1 for t in tools if t.installed)
    missing_count = len(tools) - installed_count
    return ProjectToolsResponse(
        project_id=project.id,
        project_name=project.name,
        project_path=str(root),
        scanned_at=scanned_at,
        installed_count=installed_count,
        missing_count=missing_count,
        tools=[DetectedQualityToolSchema(**t.to_dict()) for t in tools],
    )


def pick_installed_tool(
    tools: List[DetectedQualityToolSchema],
    category: str,
    requested_tool_id: Optional[str] = None,
) -> DetectedQualityToolSchema:
    """Resolve an installed tool matching tool_id or category, raising clean HTTP errors otherwise."""
    candidates = [t for t in tools if t.category == category]
    if requested_tool_id:
        req = requested_tool_id.strip().lower()
        exact = next((t for t in tools if t.tool_id.lower() == req), None)
        if exact is None:
            raise HTTPException(
                status_code=400,
                detail=f"Tool '{requested_tool_id}' was not detected for this project.",
            )
        if not exact.installed:
            raise HTTPException(
                status_code=400,
                detail=f"Tool '{exact.name}' is not installed ({exact.diagnostic or 'executable missing'}).",
            )
        return exact

    installed = [t for t in candidates if t.installed]
    if not installed:
        raise HTTPException(
            status_code=400,
            detail=f"No installed {category} tool was detected for this project. Run a scan or install a supported tool.",
        )
    return installed[0]
