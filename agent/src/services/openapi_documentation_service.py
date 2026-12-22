"""Service layer for discovering, validating, and inspecting OpenAPI 3.x documents."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any, Dict, List

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.integrations.openapi.spec_inspector import inspect_openapi_spec
from src.schema.documentation_schema import OpenApiDocumentListItem
from src.services.documentation_discovery_service import (
    discover_project_documentation,
    resolve_doc_project_root,
)
from src.utils.path_security import PathValidationError, is_sensitive_filename, resolve_safe_subpath

MAX_OPENAPI_BYTES = 2 * 1024 * 1024


def encode_document_id(project_id: int, rel_path: str) -> str:
    raw = f"{project_id}:{rel_path}".encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_document_id(document_id: str) -> tuple[int, str]:
    try:
        padded = document_id + "=" * (-len(document_id) % 4)
        decoded = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
        pid_str, rel_path = decoded.split(":", 1)
        return int(pid_str), rel_path
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid OpenAPI document identifier.") from exc


def list_project_openapi_documents(
    db: Session,
    project_id: int,
) -> List[OpenApiDocumentListItem]:
    """List OpenAPI documents inside a registered project root cleanly."""
    _, root = resolve_doc_project_root(db, project_id)
    discovery = discover_project_documentation(db, project_id)
    items: List[OpenApiDocumentListItem] = []

    for entry in discovery.files:
        if entry.category != "openapi":
            continue
        target = (root / entry.file_path).resolve()
        if not target.is_file() or target.stat().st_size > MAX_OPENAPI_BYTES:
            continue
        try:
            text = target.read_text(encoding="utf-8", errors="replace")
            inspected = inspect_openapi_spec(text, source_name=entry.file_path)
            items.append(
                OpenApiDocumentListItem(
                    document_id=encode_document_id(project_id, entry.file_path),
                    project_id=project_id,
                    file_path=entry.file_path,
                    title=inspected["title"],
                    openapi_version=inspected["openapi_version"] or "unknown",
                    endpoint_count=inspected["endpoint_count"],
                    valid=inspected["valid"],
                    errors=inspected["errors"],
                )
            )
        except HTTPException as exc:
            items.append(
                OpenApiDocumentListItem(
                    document_id=encode_document_id(project_id, entry.file_path),
                    project_id=project_id,
                    file_path=entry.file_path,
                    title=entry.name,
                    openapi_version="invalid",
                    endpoint_count=0,
                    valid=False,
                    errors=[str(exc.detail)],
                )
            )
    return items


def inspect_project_openapi_document(
    db: Session,
    document_id: str,
) -> Dict[str, Any]:
    """Inspect a project OpenAPI document by opaque project+path document_id."""
    project_id, rel_path = decode_document_id(document_id)
    _, root = resolve_doc_project_root(db, project_id)
    try:
        target = resolve_safe_subpath(root, rel_path)
    except PathValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if is_sensitive_filename(target.name):
        raise HTTPException(status_code=403, detail="Access to sensitive files is forbidden.")
    if not target.is_file():
        raise HTTPException(status_code=404, detail=f"OpenAPI document '{rel_path}' not found.")
    if target.stat().st_size > MAX_OPENAPI_BYTES:
        raise HTTPException(status_code=413, detail="OpenAPI document exceeds 2 MB limit.")

    text = target.read_text(encoding="utf-8", errors="replace")
    result = inspect_openapi_spec(text, source_name=rel_path)
    result["document_id"] = document_id
    result["project_id"] = project_id
    result["file_path"] = rel_path
    return result


def validate_openapi_content(content: str, source_name: str = "custom-openapi") -> Dict[str, Any]:
    if len(content.encode("utf-8")) > MAX_OPENAPI_BYTES:
        raise HTTPException(status_code=413, detail="OpenAPI content exceeds 2 MB limit.")
    return inspect_openapi_spec(content, source_name=source_name)
