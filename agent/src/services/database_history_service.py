"""Service layer for bounded SQL query execution history (credentials excluded)."""

from __future__ import annotations

from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy import delete, desc, select
from sqlalchemy.orm import Session

from src.integrations.databases.base import redact_database_error
from src.models.database_manager import DatabaseConnection, DatabaseQueryHistory
from src.schema.database_schema import DatabaseHistorySchema

MAX_DB_HISTORY_ROWS = 500


def record_query_history(
    db: Session,
    *,
    connection_id: int,
    query_text: str,
    execution_status: str,
    execution_duration: float,
    returned_row_count: int = 0,
    error_summary: Optional[str] = None,
    secret_to_redact: Optional[str] = None,
) -> DatabaseQueryHistory:
    safe_error = (
        redact_database_error(error_summary, secret_to_redact)[:2000]
        if error_summary
        else None
    )
    row = DatabaseQueryHistory(
        connection_id=connection_id,
        query_text=query_text,
        execution_status=execution_status,
        execution_duration=round(float(execution_duration), 2),
        returned_row_count=max(0, int(returned_row_count)),
        error_summary=safe_error,
    )
    db.add(row)
    db.flush()

    overflow_ids = db.scalars(
        select(DatabaseQueryHistory.id)
        .order_by(desc(DatabaseQueryHistory.executed_at), desc(DatabaseQueryHistory.id))
        .offset(MAX_DB_HISTORY_ROWS)
    ).all()
    if overflow_ids:
        db.execute(
            delete(DatabaseQueryHistory).where(DatabaseQueryHistory.id.in_(list(overflow_ids)))
        )
    db.commit()
    db.refresh(row)

    return row


def list_history(
    db: Session,
    *,
    connection_id: Optional[int] = None,
    search: Optional[str] = None,
    limit: int = 100,
) -> List[DatabaseHistorySchema]:
    stmt = (
        select(DatabaseQueryHistory, DatabaseConnection.name)
        .outerjoin(
            DatabaseConnection,
            DatabaseConnection.id == DatabaseQueryHistory.connection_id,
        )
        .order_by(desc(DatabaseQueryHistory.executed_at), desc(DatabaseQueryHistory.id))
        .limit(max(1, min(500, limit)))
    )
    if connection_id is not None:
        stmt = stmt.where(DatabaseQueryHistory.connection_id == connection_id)

    rows = db.execute(stmt).all()
    result: List[DatabaseHistorySchema] = []
    q = (search or "").strip().lower()
    for hist, conn_name in rows:
        if q and q not in (hist.query_text or "").lower() and q not in (conn_name or "").lower():
            continue
        result.append(
            DatabaseHistorySchema(
                id=hist.id,
                connection_id=hist.connection_id,
                connection_name=conn_name,
                query_text=hist.query_text,
                execution_status=hist.execution_status,
                execution_duration=hist.execution_duration,
                returned_row_count=hist.returned_row_count,
                error_summary=hist.error_summary,
                executed_at=hist.executed_at,
            )
        )
    return result


def delete_history_entry(db: Session, history_id: int) -> dict:
    row = db.get(DatabaseQueryHistory, history_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Query history entry {history_id} not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": history_id}


def clear_history(db: Session, connection_id: Optional[int] = None) -> dict:
    stmt = delete(DatabaseQueryHistory)
    if connection_id is not None:
        stmt = stmt.where(DatabaseQueryHistory.connection_id == connection_id)
    res = db.execute(stmt)
    db.commit()
    return {"cleared": True, "deleted_count": int(res.rowcount or 0)}
