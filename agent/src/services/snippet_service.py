"""Service layer for persistent Code Snippet Manager (never executes snippets)."""

from __future__ import annotations

import json
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.models.activity import Activity
from src.models.documentation import CodeSnippet
from src.models.project import Project
from src.schema.documentation_schema import (
    CodeSnippetCreateRequest,
    CodeSnippetSchema,
    CodeSnippetUpdateRequest,
)


def _serialize_snippet(row: CodeSnippet, project_name: Optional[str] = None) -> CodeSnippetSchema:
    return CodeSnippetSchema(
        id=row.id,
        title=row.title,
        description=row.description,
        language=row.language,
        code_content=row.code_content,
        tags=list(row.tags or []),
        is_favorite=bool(row.is_favorite),
        project_id=row.project_id,
        project_name=project_name,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def list_snippets(
    db: Session,
    language: Optional[str] = None,
    tag: Optional[str] = None,
    project_id: Optional[int] = None,
    favorites_only: bool = False,
    search: Optional[str] = None,
) -> List[CodeSnippetSchema]:
    query = db.query(CodeSnippet)
    if language:
        query = query.filter(CodeSnippet.language.ilike(language.strip()))
    if project_id is not None:
        query = query.filter(CodeSnippet.project_id == project_id)
    if favorites_only:
        query = query.filter(CodeSnippet.is_favorite.is_(True))
    if search:
        pat = f"%{search.strip()}%"
        query = query.filter(
            (CodeSnippet.title.ilike(pat))
            | (CodeSnippet.description.ilike(pat))
            | (CodeSnippet.code_content.ilike(pat))
        )

    rows = query.order_by(CodeSnippet.is_favorite.desc(), CodeSnippet.updated_at.desc()).all()
    if tag:
        target_tag = tag.strip().lower()
        rows = [r for r in rows if any(str(t).lower() == target_tag for t in (r.tags or []))]

    names = {p.id: p.name for p in db.query(Project.id, Project.name).all()}
    return [_serialize_snippet(r, names.get(r.project_id)) for r in rows]


def get_snippet(db: Session, snippet_id: int) -> CodeSnippetSchema:
    row = db.query(CodeSnippet).filter(CodeSnippet.id == snippet_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Snippet {snippet_id} not found.")
    proj_name = (
        db.query(Project.name).filter(Project.id == row.project_id).scalar()
        if row.project_id is not None
        else None
    )
    return _serialize_snippet(row, proj_name)


def create_snippet(db: Session, payload: CodeSnippetCreateRequest) -> CodeSnippetSchema:
    proj_name = None
    if payload.project_id is not None:
        proj = db.query(Project).filter(Project.id == payload.project_id).first()
        if proj is None:
            raise HTTPException(status_code=404, detail=f"Project {payload.project_id} not found.")
        proj_name = proj.name

    clean_tags = sorted({t.strip() for t in payload.tags if t and t.strip()})
    row = CodeSnippet(
        title=payload.title.strip(),
        description=payload.description,
        language=payload.language.strip().lower(),
        code_content=payload.code_content,
        tags=clean_tags,
        is_favorite=payload.is_favorite,
        project_id=payload.project_id,
    )
    db.add(row)
    db.flush()
    db.add(
        Activity(
            entity_type="documentation",
            entity_id=row.id,
            project_id=row.project_id,
            action="documentation.snippet_created",
            message=f"Saved code snippet '{row.title}' ({row.language}).",
        )
    )
    db.commit()
    db.refresh(row)
    return _serialize_snippet(row, proj_name)


def update_snippet(db: Session, snippet_id: int, payload: CodeSnippetUpdateRequest) -> CodeSnippetSchema:
    row = db.query(CodeSnippet).filter(CodeSnippet.id == snippet_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Snippet {snippet_id} not found.")

    if payload.title is not None:
        row.title = payload.title.strip()
    if payload.description is not None:
        row.description = payload.description
    if payload.language is not None:
        row.language = payload.language.strip().lower()
    if payload.code_content is not None:
        row.code_content = payload.code_content
    if payload.tags is not None:
        row.tags = sorted({t.strip() for t in payload.tags if t and t.strip()})
    if payload.is_favorite is not None:
        row.is_favorite = payload.is_favorite
    if payload.project_id is not None:
        proj = db.query(Project).filter(Project.id == payload.project_id).first()
        if proj is None:
            raise HTTPException(status_code=404, detail=f"Project {payload.project_id} not found.")
        row.project_id = payload.project_id

    db.commit()
    db.refresh(row)
    proj_name = (
        db.query(Project.name).filter(Project.id == row.project_id).scalar()
        if row.project_id is not None
        else None
    )
    return _serialize_snippet(row, proj_name)


def delete_snippet(db: Session, snippet_id: int) -> dict:
    row = db.query(CodeSnippet).filter(CodeSnippet.id == snippet_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Snippet {snippet_id} not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "snippet_id": snippet_id}


def export_snippets(db: Session, format_type: str = "json") -> dict:
    items = [s.model_dump(mode="json") for s in list_snippets(db)]
    if format_type == "markdown":
        parts = ["# DevStation Code Snippets\n"]
        for s in items:
            parts.append(f"## {s['title']} ({s['language']})")
            if s.get("description"):
                parts.append(str(s["description"]))
            parts.append(f"```{s['language']}\n{s['code_content']}\n```\n")
        return {"format": "markdown", "content": "\n".join(parts), "count": len(items)}
    return {"format": "json", "content": json.dumps(items, indent=2), "count": len(items)}
