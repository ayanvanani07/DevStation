"""FastAPI routes for Phase 11 Code Snippet Manager."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from database.connection import get_db
from src.schema.documentation_schema import (
    CodeSnippetCreateRequest,
    CodeSnippetSchema,
    CodeSnippetUpdateRequest,
)
from src.services import snippet_service

router = APIRouter(prefix="/snippets", tags=["Code Snippets"])


@router.get("", response_model=List[CodeSnippetSchema])
def list_snippets(
    language: Optional[str] = Query(default=None),
    tag: Optional[str] = Query(default=None),
    project_id: Optional[int] = Query(default=None),
    favorites_only: bool = Query(default=False),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[CodeSnippetSchema]:
    return snippet_service.list_snippets(
        db,
        language=language,
        tag=tag,
        project_id=project_id,
        favorites_only=favorites_only,
        search=search,
    )


@router.get("/export")
def export_snippets(
    format: str = Query(default="json", pattern="^(json|markdown)$"),
    db: Session = Depends(get_db),
) -> dict:
    return snippet_service.export_snippets(db, format_type=format)


@router.post("", response_model=CodeSnippetSchema, status_code=201)
def create_snippet(
    payload: CodeSnippetCreateRequest,
    db: Session = Depends(get_db),
) -> CodeSnippetSchema:
    return snippet_service.create_snippet(db, payload)


@router.get("/{snippet_id}", response_model=CodeSnippetSchema)
def get_snippet(snippet_id: int, db: Session = Depends(get_db)) -> CodeSnippetSchema:
    return snippet_service.get_snippet(db, snippet_id)


@router.patch("/{snippet_id}", response_model=CodeSnippetSchema)
def update_snippet(
    snippet_id: int,
    payload: CodeSnippetUpdateRequest,
    db: Session = Depends(get_db),
) -> CodeSnippetSchema:
    return snippet_service.update_snippet(db, snippet_id, payload)


@router.delete("/{snippet_id}")
def delete_snippet(snippet_id: int, db: Session = Depends(get_db)) -> dict:
    return snippet_service.delete_snippet(db, snippet_id)
