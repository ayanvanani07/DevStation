"""Service layer for persistent folder-organized SQL saved queries."""

from __future__ import annotations

from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy import asc, select
from sqlalchemy.orm import Session

from src.models.database_manager import DatabaseConnection, SavedQuery
from src.schema.database_schema import (
    SavedQueryCreateRequest,
    SavedQuerySchema,
    SavedQueryUpdateRequest,
)


def _to_schema(row: SavedQuery, conn_name: Optional[str]) -> SavedQuerySchema:
    return SavedQuerySchema(
        id=row.id,
        name=row.name,
        description=row.description,
        query_text=row.query_text,
        connection_id=row.connection_id,
        connection_name=conn_name,
        folder_name=row.folder_name,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def list_saved_queries(
    db: Session,
    *,
    connection_id: Optional[int] = None,
    folder_name: Optional[str] = None,
    search: Optional[str] = None,
) -> List[SavedQuerySchema]:
    stmt = (
        select(SavedQuery, DatabaseConnection.name)
        .outerjoin(DatabaseConnection, DatabaseConnection.id == SavedQuery.connection_id)
        .order_by(asc(SavedQuery.folder_name), asc(SavedQuery.name))
    )
    if connection_id is not None:
        stmt = stmt.where(SavedQuery.connection_id == connection_id)
    if folder_name and folder_name.strip():
        stmt = stmt.where(SavedQuery.folder_name == folder_name.strip())

    rows = db.execute(stmt).all()
    q = (search or "").strip().lower()
    result: List[SavedQuerySchema] = []
    for row, conn_name in rows:
        if q and (
            q not in (row.name or "").lower()
            and q not in (row.description or "").lower()
            and q not in (row.query_text or "").lower()
            and q not in (row.folder_name or "").lower()
        ):
            continue
        result.append(_to_schema(row, conn_name))
    return result


def create_saved_query(db: Session, payload: SavedQueryCreateRequest) -> SavedQuerySchema:
    conn_name: Optional[str] = None
    if payload.connection_id is not None:
        conn = db.get(DatabaseConnection, payload.connection_id)
        if conn is None:
            raise HTTPException(
                status_code=404,
                detail=f"Database connection {payload.connection_id} not found.",
            )
        conn_name = conn.name

    row = SavedQuery(
        name=payload.name.strip(),
        description=(payload.description or "").strip() or None,
        query_text=payload.query_text,
        connection_id=payload.connection_id,
        folder_name=payload.folder_name.strip() or "General",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _to_schema(row, conn_name)


def update_saved_query(
    db: Session, query_id: int, payload: SavedQueryUpdateRequest
) -> SavedQuerySchema:
    row = db.get(SavedQuery, query_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Saved query {query_id} not found.")

    if payload.name is not None:
        row.name = payload.name.strip()
    if payload.description is not None:
        row.description = payload.description.strip() or None
    if payload.query_text is not None:
        row.query_text = payload.query_text
    if payload.folder_name is not None:
        row.folder_name = payload.folder_name.strip() or "General"
    if payload.connection_id is not None:
        conn = db.get(DatabaseConnection, payload.connection_id)
        if conn is None:
            raise HTTPException(
                status_code=404,
                detail=f"Database connection {payload.connection_id} not found.",
            )
        row.connection_id = payload.connection_id

    db.commit()
    db.refresh(row)
    conn_name = row.connection.name if row.connection else None
    return _to_schema(row, conn_name)


def delete_saved_query(db: Session, query_id: int) -> dict:
    row = db.get(SavedQuery, query_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Saved query {query_id} not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": query_id}
