"""HTTP routes for API Workbench environments and masked variables."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from database.connection import get_db
from src.schema.api_environment_schema import (
    ApiEnvironmentCreateRequest,
    ApiEnvironmentSchema,
    ApiEnvironmentUpdateRequest,
)
from src.services import api_environment_service

router = APIRouter(prefix="/api-workbench/environments", tags=["api-environments"])


@router.get("", response_model=List[ApiEnvironmentSchema], summary="List API environments")
async def list_environments(db: Session = Depends(get_db)) -> List[ApiEnvironmentSchema]:
    return api_environment_service.list_environments(db)


@router.post(
    "",
    response_model=ApiEnvironmentSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Create API environment",
)
async def create_environment(
    payload: ApiEnvironmentCreateRequest, db: Session = Depends(get_db)
) -> ApiEnvironmentSchema:
    return api_environment_service.create_environment(db, payload)


@router.get(
    "/{environment_id}",
    response_model=ApiEnvironmentSchema,
    summary="Get API environment",
)
async def get_environment(
    environment_id: int, db: Session = Depends(get_db)
) -> ApiEnvironmentSchema:
    return api_environment_service.get_environment(db, environment_id)


@router.patch(
    "/{environment_id}",
    response_model=ApiEnvironmentSchema,
    summary="Update API environment and variables",
)
async def update_environment(
    environment_id: int,
    payload: ApiEnvironmentUpdateRequest,
    db: Session = Depends(get_db),
) -> ApiEnvironmentSchema:
    return api_environment_service.update_environment(db, environment_id, payload)


@router.delete("/{environment_id}", summary="Delete API environment")
async def delete_environment(environment_id: int, db: Session = Depends(get_db)) -> dict:
    return api_environment_service.delete_environment(db, environment_id)


@router.post(
    "/{environment_id}/activate",
    response_model=ApiEnvironmentSchema,
    summary="Set active API environment",
)
async def activate_environment(
    environment_id: int, db: Session = Depends(get_db)
) -> ApiEnvironmentSchema:
    return api_environment_service.activate_environment(db, environment_id)
