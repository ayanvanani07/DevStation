"""HTTP routes for request execution, validation, saved requests, and import/export."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from database.connection import get_db
from src.integrations.http.request_validator import determine_client_context
from src.schema.api_collection_schema import (
    ExportRequestPayload,
    ExportResponseSchema,
    ImportRequestPayload,
    ImportResponseSchema,
)
from src.schema.api_request_schema import (
    ExecuteHttpRequestPayload,
    ExecuteSavedRequestPayload,
    SaveHttpRequestPayload,
    SavedRequestSchema,
    UpdateHttpRequestPayload,
    ValidateHttpRequestPayload,
)
from src.schema.api_response_schema import (
    HttpExecutionResponseSchema,
    RequestValidationResponseSchema,
)
from src.services import api_import_export_service, api_request_service

router = APIRouter(prefix="/api-workbench", tags=["api-workbench"])


def _client_ctx(request: Request) -> str:
    principal = getattr(request.state, "principal", None)
    if principal is not None and principal.client_context == "remote_web":
        return "remote_web"
    client_host = request.client.host if request.client else None
    client_header = request.headers.get("x-devstation-client")
    return determine_client_context(client_host, client_header)


@router.post(
    "/execute",
    response_model=HttpExecutionResponseSchema,
    summary="Validate and execute an HTTP request",
)
def execute_http_request(
    payload: ExecuteHttpRequestPayload,
    request: Request,
    db: Session = Depends(get_db),
) -> HttpExecutionResponseSchema:
    return api_request_service.execute_request(
        db, payload, client_context=_client_ctx(request)
    )


@router.post(
    "/validate",
    response_model=RequestValidationResponseSchema,
    summary="Validate request URL, variables, TLS, and SSRF policy",
)
def validate_http_request(
    payload: ValidateHttpRequestPayload,
    request: Request,
    db: Session = Depends(get_db),
) -> RequestValidationResponseSchema:
    return api_request_service.validate_request(
        db, payload, client_context=_client_ctx(request)
    )


@router.get("/requests", response_model=List[SavedRequestSchema], summary="List saved requests")
async def list_saved_requests(
    collection_id: Optional[int] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[SavedRequestSchema]:
    return api_request_service.list_saved_requests(
        db, collection_id=collection_id, search=search
    )


@router.post(
    "/requests",
    response_model=SavedRequestSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Save an HTTP request",
)
async def create_saved_request(
    payload: SaveHttpRequestPayload,
    db: Session = Depends(get_db),
) -> SavedRequestSchema:
    return api_request_service.save_request(db, payload)


@router.get(
    "/requests/{request_id}",
    response_model=SavedRequestSchema,
    summary="Get saved request details",
)
async def get_saved_request(
    request_id: int, db: Session = Depends(get_db)
) -> SavedRequestSchema:
    return api_request_service.get_saved_request(db, request_id)


@router.patch(
    "/requests/{request_id}",
    response_model=SavedRequestSchema,
    summary="Update saved request",
)
async def update_saved_request(
    request_id: int,
    payload: UpdateHttpRequestPayload,
    db: Session = Depends(get_db),
) -> SavedRequestSchema:
    return api_request_service.update_saved_request(db, request_id, payload)


@router.delete("/requests/{request_id}", summary="Delete saved request")
async def delete_saved_request(request_id: int, db: Session = Depends(get_db)) -> dict:
    return api_request_service.delete_saved_request(db, request_id)


@router.post(
    "/requests/{request_id}/execute",
    response_model=HttpExecutionResponseSchema,
    summary="Execute a saved HTTP request",
)
def execute_saved_request(
    request_id: int,
    request: Request,
    payload: Optional[ExecuteSavedRequestPayload] = None,
    db: Session = Depends(get_db),
) -> HttpExecutionResponseSchema:
    env_id = payload.environment_id if payload else None
    return api_request_service.execute_saved_request_by_id(
        db,
        request_id,
        environment_id=env_id,
        client_context=_client_ctx(request),
    )


@router.post(
    "/requests/{request_id}/duplicate",
    response_model=SavedRequestSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Duplicate a saved request",
)
async def duplicate_saved_request(
    request_id: int, db: Session = Depends(get_db)
) -> SavedRequestSchema:
    return api_request_service.duplicate_saved_request(db, request_id)


@router.post(
    "/import",
    response_model=ImportResponseSchema,
    summary="Preview or import a Postman v2.1 or OpenAPI 3.x collection",
)
async def import_api_collection(
    payload: ImportRequestPayload,
    db: Session = Depends(get_db),
) -> ImportResponseSchema:
    return api_import_export_service.import_collection(db, payload)


@router.post(
    "/export",
    response_model=ExportResponseSchema,
    summary="Export an API collection to Postman v2.1 or OpenAPI 3.0.3",
)
async def export_api_collection(
    payload: ExportRequestPayload,
    db: Session = Depends(get_db),
) -> ExportResponseSchema:
    return api_import_export_service.export_collection(db, payload)
