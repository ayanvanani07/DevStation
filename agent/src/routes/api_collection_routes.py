"""HTTP routes for API Workbench collections and nested folders."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from database.connection import get_db
from src.schema.api_collection_schema import (
    ApiFolderSchema,
    CollectionCreateRequest,
    CollectionDetailSchema,
    CollectionUpdateRequest,
    FolderCreateRequest,
    FolderUpdateRequest,
)
from src.services import api_collection_service

router = APIRouter(prefix="/api-workbench/collections", tags=["api-collections"])


@router.get("", response_model=List[CollectionDetailSchema], summary="List API collections")
async def list_collections(
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[CollectionDetailSchema]:
    return api_collection_service.list_collections(db, search=search)


@router.post(
    "",
    response_model=CollectionDetailSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Create an API collection",
)
async def create_collection(
    payload: CollectionCreateRequest, db: Session = Depends(get_db)
) -> CollectionDetailSchema:
    return api_collection_service.create_collection(db, payload)


@router.get(
    "/{collection_id}",
    response_model=CollectionDetailSchema,
    summary="Get API collection details",
)
async def get_collection(
    collection_id: int, db: Session = Depends(get_db)
) -> CollectionDetailSchema:
    return api_collection_service.get_collection(db, collection_id)


@router.patch(
    "/{collection_id}",
    response_model=CollectionDetailSchema,
    summary="Update API collection",
)
async def update_collection(
    collection_id: int,
    payload: CollectionUpdateRequest,
    db: Session = Depends(get_db),
) -> CollectionDetailSchema:
    return api_collection_service.update_collection(db, collection_id, payload)


@router.delete("/{collection_id}", summary="Delete API collection")
async def delete_collection(collection_id: int, db: Session = Depends(get_db)) -> dict:
    return api_collection_service.delete_collection(db, collection_id)


@router.post(
    "/{collection_id}/folders",
    response_model=ApiFolderSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Create folder inside collection",
)
async def create_folder(
    collection_id: int,
    payload: FolderCreateRequest,
    db: Session = Depends(get_db),
) -> ApiFolderSchema:
    return api_collection_service.create_folder(db, collection_id, payload)


@router.patch(
    "/{collection_id}/folders/{folder_id}",
    response_model=ApiFolderSchema,
    summary="Update folder",
)
async def update_folder(
    collection_id: int,
    folder_id: int,
    payload: FolderUpdateRequest,
    db: Session = Depends(get_db),
) -> ApiFolderSchema:
    return api_collection_service.update_folder(db, collection_id, folder_id, payload)


@router.delete("/{collection_id}/folders/{folder_id}", summary="Delete folder")
async def delete_folder(
    collection_id: int, folder_id: int, db: Session = Depends(get_db)
) -> dict:
    return api_collection_service.delete_folder(db, collection_id, folder_id)
