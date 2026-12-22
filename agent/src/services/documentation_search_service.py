"""Cross-project documentation, heading, OpenAPI endpoint, and snippet search."""

from __future__ import annotations

from typing import List, Optional

from sqlalchemy.orm import Session

from src.models.documentation import CodeSnippet, DocumentationIndex
from src.models.project import Project
from src.schema.documentation_schema import SearchResultItemSchema
from src.services.documentation_discovery_service import discover_project_documentation
from src.services.openapi_documentation_service import (
    inspect_project_openapi_document,
    list_project_openapi_documents,
)


def _snippet_context(text: str, query_lower: str) -> str:
    if not text:
        return ""
    idx = text.lower().find(query_lower)
    if idx < 0:
        return text[:180]
    start = max(0, idx - 50)
    end = min(len(text), idx + len(query_lower) + 110)
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(text) else ""
    return f"{prefix}{text[start:end]}{suffix}"


def search_documentation(
    db: Session,
    query: str,
    project_id: Optional[int] = None,
    file_type: Optional[str] = None,
    limit: int = 40,
) -> List[SearchResultItemSchema]:
    """Search incremental DocumentationIndex, CodeSnippet, and OpenAPI endpoints without exposing secrets."""
    cleaned = (query or "").strip()
    if not cleaned:
        return []
    q_low = cleaned.lower()

    if project_id is not None:
        # Ensure index for the selected project is fresh
        discover_project_documentation(db, project_id)

    names = {p.id: p.name for p in db.query(Project.id, Project.name).all()}
    results: List[SearchResultItemSchema] = []

    idx_query = db.query(DocumentationIndex)
    if project_id is not None:
        idx_query = idx_query.filter(DocumentationIndex.project_id == project_id)
    if file_type:
        idx_query = idx_query.filter(DocumentationIndex.file_type == file_type)

    for row in idx_query.all():
        headings = [str(h) for h in (row.headings or [])]
        haystack = " ".join(
            [row.file_path, row.title or "", " ".join(headings), row.search_excerpt or ""]
        ).lower()
        if q_low in haystack:
            matched_heading = next((h for h in headings if q_low in h.lower()), None)
            ctx = matched_heading or _snippet_context(row.search_excerpt or row.file_path, q_low)
            results.append(
                SearchResultItemSchema(
                    source_type="documentation",
                    project_id=row.project_id,
                    project_name=names.get(row.project_id),
                    file_path=row.file_path,
                    title=row.title or row.file_path,
                    matched_context=ctx,
                    headings=headings[:8],
                )
            )
            if len(results) >= limit:
                return results

    # Search Snippets unless filtered strictly to non-snippet file type
    if not file_type or file_type == "snippet":
        snip_q = db.query(CodeSnippet)
        if project_id is not None:
            snip_q = snip_q.filter(CodeSnippet.project_id == project_id)
        for snip in snip_q.all():
            hay = " ".join([snip.title, snip.description or "", snip.language, snip.code_content]).lower()
            if q_low in hay:
                results.append(
                    SearchResultItemSchema(
                        source_type="snippet",
                        project_id=snip.project_id,
                        project_name=names.get(snip.project_id) if snip.project_id else None,
                        snippet_id=snip.id,
                        title=snip.title,
                        matched_context=_snippet_context(snip.description or snip.code_content, q_low),
                    )
                )
                if len(results) >= limit:
                    return results

    # Search OpenAPI endpoints when scoped to a project or file_type == 'openapi'
    if project_id is not None and (not file_type or file_type == "openapi"):
        for doc in list_project_openapi_documents(db, project_id):
            if not doc.valid:
                continue
            try:
                spec = inspect_project_openapi_document(db, doc.document_id)
            except Exception:
                continue
            for ep in spec.get("endpoints") or []:
                hay = f"{ep['method']} {ep['path']} {ep['summary']} {ep['description']}".lower()
                if q_low in hay:
                    results.append(
                        SearchResultItemSchema(
                            source_type="openapi",
                            project_id=project_id,
                            project_name=names.get(project_id),
                            file_path=doc.file_path,
                            title=f"{ep['method']} {ep['path']}",
                            matched_context=ep["summary"] or ep["description"],
                        )
                    )
                    if len(results) >= limit:
                        return results

    return results
