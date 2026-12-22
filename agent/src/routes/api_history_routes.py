"""HTTP routes for redacted API Workbench request execution history."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from database.connection import get_db
from src.schema.api_response_schema import HistoryDetailSchema, HistorySummarySchema
from src.services import api_history_service

router = APIRouter(prefix="/api-workbench/history", tags=["api-history"])


@router.get("", response_model=List[HistorySummarySchema], summary="List request execution history")
async def list_history(
    search: Optional[str] = Query(default=None),
    method: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> List[HistorySummarySchema]:
    return api_history_service.list_history(db, search=search, method=method, limit=limit)


@router.get(
    "/{history_id}",
    response_model=HistoryDetailSchema,
    summary="Get redacted request history details",
)
async def get_history_detail(
    history_id: int, db: Session = Depends(get_db)
) -> HistoryDetailSchema:
    return api_history_service.get_history_detail(db, history_id)


@router.delete("/{history_id}", summary="Delete a single history entry")
async def delete_history_entry(history_id: int, db: Session = Depends(get_db)) -> dict:
    return api_history_service.delete_history_entry(db, history_id)


@router.delete("", summary="Clear all request execution history")
async def clear_history(db: Session = Depends(get_db)) -> dict:
    return api_history_service.clear_history(db)
