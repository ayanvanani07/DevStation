"""FastAPI routes for Phase 11 Documentation Explorer, Markdown Editor, Generator, Configs, and OpenAPI Viewer."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from database.connection import get_db
from src.schema.documentation_schema import (
    DocumentationDiscoveryResponse,
    DocumentationFileContentResponse,
    DocumentationFileWriteRequest,
    DocumentationGenerateRequest,
    DocumentationGenerateResponse,
    DocumentationHistorySchema,
    DocumentationTemplateSchema,
    DocumentationTreeNodeSchema,
    MarkdownPreviewRequest,
    MarkdownPreviewResponse,
    OpenApiDocumentListItem,
    OpenApiValidateRequest,
    ProjectConfigFileSchema,
    SearchResultItemSchema,
)
from src.services import (
    configuration_inspection_service,
    documentation_discovery_service,
    documentation_file_service,
    documentation_generator_service,
    documentation_search_service,
    markdown_service,
    openapi_documentation_service,
)

router = APIRouter(prefix="/documentation", tags=["Documentation"])


# --- Discovery & Search ---

@router.get("/projects/{project_id}/files", response_model=DocumentationDiscoveryResponse)
def list_project_documentation_files(
    project_id: int,
    ignore_dirs: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> DocumentationDiscoveryResponse:
    extras = [d.strip() for d in ignore_dirs.split(",")] if ignore_dirs else None
    return documentation_discovery_service.discover_project_documentation(
        db, project_id, extra_ignored_dirs=extras
    )


@router.get("/projects/{project_id}/tree", response_model=List[DocumentationTreeNodeSchema])
def get_project_documentation_tree(
    project_id: int,
    ignore_dirs: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[DocumentationTreeNodeSchema]:
    extras = [d.strip() for d in ignore_dirs.split(",")] if ignore_dirs else None
    discovery = documentation_discovery_service.discover_project_documentation(
        db, project_id, extra_ignored_dirs=extras
    )
    return documentation_discovery_service.build_documentation_tree(discovery.files)


@router.post("/projects/{project_id}/refresh", response_model=DocumentationDiscoveryResponse)
def refresh_project_documentation(
    project_id: int,
    ignore_dirs: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> DocumentationDiscoveryResponse:
    extras = [d.strip() for d in ignore_dirs.split(",")] if ignore_dirs else None
    return documentation_discovery_service.discover_project_documentation(
        db, project_id, extra_ignored_dirs=extras
    )


@router.get("/projects/{project_id}/search", response_model=List[SearchResultItemSchema])
def search_project_documentation(
    project_id: int,
    q: str = Query(min_length=1),
    file_type: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[SearchResultItemSchema]:
    return documentation_search_service.search_documentation(
        db, query=q, project_id=project_id, file_type=file_type
    )


@router.get("/search", response_model=List[SearchResultItemSchema])
def search_all_documentation(
    q: str = Query(min_length=1),
    project_id: Optional[int] = Query(default=None),
    file_type: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[SearchResultItemSchema]:
    return documentation_search_service.search_documentation(
        db, query=q, project_id=project_id, file_type=file_type
    )


@router.get("/projects/{project_id}/configurations", response_model=List[ProjectConfigFileSchema])
def inspect_project_configurations(
    project_id: int,
    db: Session = Depends(get_db),
) -> List[ProjectConfigFileSchema]:
    return configuration_inspection_service.inspect_project_configurations(db, project_id)


# --- Files, History & Markdown Preview ---

@router.get("/files", response_model=List[DocumentationHistorySchema])
def list_recent_documentation_files(
    project_id: Optional[int] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[DocumentationHistorySchema]:
    return documentation_file_service.list_recent_documentation_history(
        db, project_id=project_id, limit=limit
    )


@router.get("/file", response_model=DocumentationFileContentResponse)
def read_documentation_file(
    project_id: int = Query(...),
    path: str = Query(min_length=1),
    db: Session = Depends(get_db),
) -> DocumentationFileContentResponse:
    return documentation_file_service.read_documentation_file(db, project_id, path)


@router.put("/file", response_model=DocumentationFileContentResponse)
def save_documentation_file(
    payload: DocumentationFileWriteRequest,
    db: Session = Depends(get_db),
) -> DocumentationFileContentResponse:
    return documentation_file_service.write_documentation_file(db, payload, create_only=False)


@router.post("/file/create", response_model=DocumentationFileContentResponse, status_code=201)
def create_documentation_file(
    payload: DocumentationFileWriteRequest,
    db: Session = Depends(get_db),
) -> DocumentationFileContentResponse:
    return documentation_file_service.write_documentation_file(db, payload, create_only=True)


@router.post("/file/preview", response_model=MarkdownPreviewResponse)
def preview_markdown_content(
    payload: MarkdownPreviewRequest,
    db: Session = Depends(get_db),
) -> MarkdownPreviewResponse:
    return markdown_service.preview_markdown(
        db,
        content=payload.content,
        project_id=payload.project_id,
        allow_external_images=payload.allow_external_images,
    )


# --- Generators & Templates ---

@router.get("/templates", response_model=List[DocumentationTemplateSchema])
def list_documentation_templates(
    db: Session = Depends(get_db),
) -> List[DocumentationTemplateSchema]:
    return documentation_generator_service.list_templates(db)


@router.post("/generate/preview", response_model=DocumentationGenerateResponse)
def preview_generated_documentation(
    payload: DocumentationGenerateRequest,
    db: Session = Depends(get_db),
) -> DocumentationGenerateResponse:
    return documentation_generator_service.preview_generated_documentation(db, payload)


@router.post("/generate", response_model=DocumentationGenerateResponse, status_code=201)
def generate_and_save_documentation(
    payload: DocumentationGenerateRequest,
    db: Session = Depends(get_db),
) -> DocumentationGenerateResponse:
    return documentation_generator_service.generate_and_save_documentation(db, payload)


# --- API Documentation Viewer (OpenAPI 3.x) ---

@router.get("/projects/{project_id}/openapi", response_model=List[OpenApiDocumentListItem])
def list_project_openapi_documents(
    project_id: int,
    db: Session = Depends(get_db),
) -> List[OpenApiDocumentListItem]:
    return openapi_documentation_service.list_project_openapi_documents(db, project_id)


@router.post("/openapi/validate")
def validate_openapi_spec(payload: OpenApiValidateRequest) -> Dict[str, Any]:
    return openapi_documentation_service.validate_openapi_content(
        payload.content, source_name=payload.source_name
    )


@router.get("/openapi/{document_id}")
def inspect_openapi_document(
    document_id: str,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return openapi_documentation_service.inspect_project_openapi_document(db, document_id)
