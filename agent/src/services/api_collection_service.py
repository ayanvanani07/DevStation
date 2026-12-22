"""Service layer for API collections and nested folders."""

from __future__ import annotations

from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy import asc
from sqlalchemy.orm import Session, selectinload

from src.models.api_workbench import ApiCollection, ApiFolder
from src.models.workspace import Workspace
from src.schema.api_collection_schema import (
    ApiFolderSchema,
    CollectionCreateRequest,
    CollectionDetailSchema,
    CollectionSummarySchema,
    CollectionUpdateRequest,
    FolderCreateRequest,
    FolderUpdateRequest,
)
from src.services.api_request_service import to_saved_request_schema
from src.utils.secret_vault import delete_secret


def _get_collection_or_404(db: Session, collection_id: int) -> ApiCollection:
    col = (
        db.query(ApiCollection)
        .options(
            selectinload(ApiCollection.folders),
            selectinload(ApiCollection.requests),
        )
        .filter(ApiCollection.id == collection_id)
        .first()
    )
    if col is None:
        raise HTTPException(status_code=404, detail=f"Collection {collection_id} not found.")
    return col


def _to_folder_schema(folder: ApiFolder) -> ApiFolderSchema:
    return ApiFolderSchema(
        id=folder.id,
        collection_id=folder.collection_id,
        parent_folder_id=folder.parent_folder_id,
        name=folder.name,
        position=folder.position,
        created_at=folder.created_at,
        updated_at=folder.updated_at,
    )


def _to_collection_summary(col: ApiCollection) -> CollectionSummarySchema:
    return CollectionSummarySchema(
        id=col.id,
        name=col.name,
        description=col.description,
        workspace_id=col.workspace_id,
        folder_count=len(col.folders),
        request_count=len(col.requests),
        created_at=col.created_at,
        updated_at=col.updated_at,
    )


def _to_collection_detail(col: ApiCollection) -> CollectionDetailSchema:
    summary = _to_collection_summary(col)
    return CollectionDetailSchema(
        **summary.model_dump(),
        folders=[_to_folder_schema(f) for f in col.folders],
        requests=[to_saved_request_schema(r) for r in col.requests],
    )


def list_collections(db: Session, search: Optional[str] = None) -> List[CollectionDetailSchema]:
    rows = (
        db.query(ApiCollection)
        .options(
            selectinload(ApiCollection.folders),
            selectinload(ApiCollection.requests),
        )
        .order_by(asc(ApiCollection.name))
        .all()
    )
    q = (search or "").strip().lower()
    if not q:
        return [_to_collection_detail(c) for c in rows]

    results: List[CollectionDetailSchema] = []
    for col in rows:
        col_match = q in f"{col.name} {col.description or ''}".lower()
        matching_requests = [
            r
            for r in col.requests
            if q in f"{r.name} {r.method} {r.url}".lower()
        ]
        if col_match or matching_requests:
            detail = _to_collection_detail(col)
            if not col_match:
                detail.requests = [to_saved_request_schema(r) for r in matching_requests]
            results.append(detail)
    return results


def create_collection(db: Session, payload: CollectionCreateRequest) -> CollectionDetailSchema:
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Collection name cannot be empty.")
    if payload.workspace_id is not None:
        if db.query(Workspace).filter(Workspace.id == payload.workspace_id).first() is None:
            raise HTTPException(status_code=404, detail=f"Workspace {payload.workspace_id} not found.")

    col = ApiCollection(
        name=name,
        description=(payload.description or "").strip() or None,
        workspace_id=payload.workspace_id,
    )
    db.add(col)
    db.commit()
    return _to_collection_detail(_get_collection_or_404(db, col.id))


def get_collection(db: Session, collection_id: int) -> CollectionDetailSchema:
    return _to_collection_detail(_get_collection_or_404(db, collection_id))


def update_collection(
    db: Session, collection_id: int, payload: CollectionUpdateRequest
) -> CollectionDetailSchema:
    col = _get_collection_or_404(db, collection_id)
    if payload.name is not None:
        cleaned = payload.name.strip()
        if not cleaned:
            raise HTTPException(status_code=400, detail="Collection name cannot be empty.")
        col.name = cleaned
    if payload.description is not None:
        col.description = payload.description.strip() or None
    if payload.workspace_id is not None:
        col.workspace_id = payload.workspace_id
    db.commit()
    return _to_collection_detail(_get_collection_or_404(db, col.id))


def delete_collection(db: Session, collection_id: int) -> dict:
    col = _get_collection_or_404(db, collection_id)
    for req in col.requests:
        auth = (req.request_configuration or {}).get("auth") or {}
        if auth.get("secret_ref"):
            delete_secret(db, auth["secret_ref"])
    name = col.name
    db.delete(col)
    db.commit()
    return {"deleted": True, "collection_id": collection_id, "message": f"Deleted '{name}'."}


def create_folder(
    db: Session, collection_id: int, payload: FolderCreateRequest
) -> ApiFolderSchema:
    _get_collection_or_404(db, collection_id)
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Folder name cannot be empty.")
    if payload.parent_folder_id is not None:
        parent = (
            db.query(ApiFolder)
            .filter(
                ApiFolder.id == payload.parent_folder_id,
                ApiFolder.collection_id == collection_id,
            )
            .first()
        )
        if parent is None:
            raise HTTPException(status_code=404, detail="Parent folder not found in collection.")

    folder = ApiFolder(
        collection_id=collection_id,
        parent_folder_id=payload.parent_folder_id,
        name=name,
        position=payload.position,
    )
    db.add(folder)
    db.commit()
    db.refresh(folder)
    return _to_folder_schema(folder)


def update_folder(
    db: Session, collection_id: int, folder_id: int, payload: FolderUpdateRequest
) -> ApiFolderSchema:
    folder = (
        db.query(ApiFolder)
        .filter(ApiFolder.id == folder_id, ApiFolder.collection_id == collection_id)
        .first()
    )
    if folder is None:
        raise HTTPException(status_code=404, detail="Folder not found.")
    if payload.name is not None:
        cleaned = payload.name.strip()
        if not cleaned:
            raise HTTPException(status_code=400, detail="Folder name cannot be empty.")
        folder.name = cleaned
    if payload.parent_folder_id is not None:
        folder.parent_folder_id = payload.parent_folder_id
    if payload.position is not None:
        folder.position = payload.position
    db.commit()
    db.refresh(folder)
    return _to_folder_schema(folder)


def delete_folder(db: Session, collection_id: int, folder_id: int) -> dict:
    folder = (
        db.query(ApiFolder)
        .filter(ApiFolder.id == folder_id, ApiFolder.collection_id == collection_id)
        .first()
    )
    if folder is None:
        raise HTTPException(status_code=404, detail="Folder not found.")
    db.delete(folder)
    db.commit()
    return {"deleted": True, "folder_id": folder_id}
