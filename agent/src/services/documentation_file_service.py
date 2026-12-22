"""Safe file reading, editing, creating, and history tracking inside approved project roots."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.integrations.documentation.markdown_renderer import render_markdown_to_safe_html
from src.models.activity import Activity
from src.models.documentation import DocumentationHistory
from src.models.project import Project
from src.schema.documentation_schema import (
    DocumentationFileContentResponse,
    DocumentationFileWriteRequest,
    DocumentationHistorySchema,
)
from src.services.documentation_discovery_service import (
    resolve_doc_project_root,
    upsert_index_entry,
)
from src.utils.path_security import (
    PathValidationError,
    is_sensitive_filename,
    resolve_safe_subpath,
)

MAX_DOC_READ_BYTES = 512 * 1024
MAX_DOC_WRITE_BYTES = 1_048_576


def _resolve_target_path(root: Path, file_path: str) -> Path:
    try:
        target = resolve_safe_subpath(root, file_path)
    except PathValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if is_sensitive_filename(target.name):
        raise HTTPException(
            status_code=403,
            detail=f"Access to sensitive file '{target.name}' is restricted.",
        )
    return target


def read_documentation_file(
    db: Session,
    project_id: int,
    file_path: str,
) -> DocumentationFileContentResponse:
    """Safely read a documentation/text file inside a registered project root without modifying it."""
    project, root = resolve_doc_project_root(db, project_id)
    target = _resolve_target_path(root, file_path)

    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail=f"Documentation file '{file_path}' not found.")

    stat = target.stat()
    if stat.st_size > MAX_DOC_READ_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File '{file_path}' exceeds DevStation's {MAX_DOC_READ_BYTES // 1024} KB preview limit.",
        )

    raw = target.read_bytes()
    if b"\x00" in raw[:2048]:
        raise HTTPException(status_code=400, detail=f"Binary file '{file_path}' cannot be previewed as text.")

    text = raw.decode("utf-8", errors="replace")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    rel = str(target.relative_to(root)).replace("\\", "/")

    is_md = target.suffix.lower() in (".md", ".mdx") or target.name.lower().startswith("readme")
    rendered = (
        render_markdown_to_safe_html(text, project_root=root, allow_external_images=False)
        if is_md
        else {"sanitized_html": None, "headings": [], "blocked_elements": []}
    )

    db.add(DocumentationHistory(project_id=project.id, file_path=rel, action="opened"))
    db.commit()

    return DocumentationFileContentResponse(
        project_id=project.id,
        file_path=rel,
        name=target.name,
        category="markdown" if is_md else "reference",
        size_bytes=stat.st_size,
        modified_at=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
        content_hash=digest,
        content=text,
        sanitized_html=rendered["sanitized_html"],
        headings=rendered["headings"],
        blocked_elements=rendered["blocked_elements"],
    )


def write_documentation_file(
    db: Session,
    payload: DocumentationFileWriteRequest,
    create_only: bool = False,
) -> DocumentationFileContentResponse:
    """Create or save a Markdown/doc file inside an approved project root with overwrite confirmation."""
    project, root = resolve_doc_project_root(db, payload.project_id)
    target = _resolve_target_path(root, payload.file_path)

    encoded = payload.content.encode("utf-8")
    if len(encoded) > MAX_DOC_WRITE_BYTES:
        raise HTTPException(status_code=413, detail="Document exceeds maximum 1 MB write limit.")

    exists = target.exists()
    if exists and not payload.confirm_overwrite:
        raise HTTPException(
            status_code=409,
            detail=f"File '{payload.file_path}' already exists. Explicit confirmation (confirm_overwrite=true) is required to overwrite it.",
        )

    if exists and target.is_dir():
        raise HTTPException(status_code=400, detail=f"Target '{payload.file_path}' is a directory.")

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(payload.content, encoding="utf-8")
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=f"Permission denied writing '{payload.file_path}': {exc}") from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"Failed to write '{payload.file_path}': {exc}") from exc

    rel = str(target.relative_to(root)).replace("\\", "/")
    action = "edited" if exists else "created"
    upsert_index_entry(db, project.id, rel, "markdown", payload.content)
    db.add(DocumentationHistory(project_id=project.id, file_path=rel, action=action))
    db.add(
        Activity(
            entity_type="documentation",
            project_id=project.id,
            action=f"documentation.{action}",
            message=f"{'Updated' if exists else 'Created'} documentation file '{rel}' in '{project.name}'.",
        )
    )
    db.commit()

    stat = target.stat()
    digest = hashlib.sha256(encoded).hexdigest()
    rendered = render_markdown_to_safe_html(payload.content, project_root=root, allow_external_images=False)

    return DocumentationFileContentResponse(
        project_id=project.id,
        file_path=rel,
        name=target.name,
        category="markdown",
        size_bytes=stat.st_size,
        modified_at=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
        content_hash=digest,
        content=payload.content,
        sanitized_html=rendered["sanitized_html"],
        headings=rendered["headings"],
        blocked_elements=rendered["blocked_elements"],
    )


def list_recent_documentation_history(
    db: Session,
    project_id: Optional[int] = None,
    limit: int = 20,
) -> List[DocumentationHistorySchema]:
    query = db.query(DocumentationHistory)
    if project_id is not None:
        query = query.filter(DocumentationHistory.project_id == project_id)
    rows = query.order_by(DocumentationHistory.accessed_at.desc(), DocumentationHistory.id.desc()).limit(limit).all()
    names = {p.id: p.name for p in db.query(Project.id, Project.name).all()}
    return [
        DocumentationHistorySchema(
            id=r.id,
            project_id=r.project_id,
            project_name=names.get(r.project_id),
            file_path=r.file_path,
            action=r.action,
            accessed_at=r.accessed_at,
        )
        for r in rows
    ]
