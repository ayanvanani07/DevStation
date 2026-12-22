"""Service layer for safe Markdown rendering and sanitization."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from src.integrations.documentation.markdown_renderer import render_markdown_to_safe_html
from src.schema.documentation_schema import MarkdownPreviewResponse
from src.services.documentation_discovery_service import resolve_doc_project_root


def preview_markdown(
    db: Session,
    content: str,
    project_id: Optional[int] = None,
    allow_external_images: bool = False,
) -> MarkdownPreviewResponse:
    """Render Markdown to strictly sanitized HTML without executing scripts or remote payloads."""
    project_root: Optional[Path] = None
    if project_id is not None:
        _, project_root = resolve_doc_project_root(db, project_id)

    rendered = render_markdown_to_safe_html(
        content=content,
        project_root=project_root,
        allow_external_images=allow_external_images,
    )
    return MarkdownPreviewResponse(**rendered)
