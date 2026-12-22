"""Redacted HTTP request execution history service with bounded retention."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session

from src.models.api_workbench import ApiRequestHistory
from src.schema.api_response_schema import HistoryDetailSchema, HistorySummarySchema
from src.utils.secret_vault import redact_headers, redact_json_or_text, redact_url

MAX_HISTORY_ENTRIES = 500


def _to_history_summary(row: ApiRequestHistory) -> HistorySummarySchema:
    return HistorySummarySchema(
        id=row.id,
        saved_request_id=row.saved_request_id,
        collection_id=row.collection_id,
        request_name=row.request_name,
        method=row.method,
        redacted_url=row.redacted_url,
        status_code=row.status_code,
        duration_ms=row.duration_ms,
        response_size=row.response_size,
        response_content_type=row.response_content_type,
        execution_status=row.execution_status,
        error_message=row.error_message,
        assertions_summary=row.assertions_summary,
        executed_at=row.executed_at,
    )


def record_history_entry(
    db: Session,
    *,
    saved_request_id: Optional[int],
    collection_id: Optional[int],
    request_name: str,
    method: str,
    raw_url: str,
    headers: List[Dict[str, Any]],
    query_params: List[Dict[str, Any]],
    body_type: str,
    body_text: Optional[str],
    auth_type: str,
    status_code: Optional[int],
    duration_ms: Optional[float],
    response_size: int,
    response_content_type: Optional[str],
    execution_status: str,
    error_message: Optional[str],
    assertions_summary: Optional[Dict[str, Any]],
    sensitive_values: Optional[List[str]] = None,
) -> ApiRequestHistory:
    """Persist a redacted request execution record and enforce retention policy."""
    safe_url = redact_url(raw_url, sensitive_values=sensitive_values)
    safe_headers = redact_headers(headers, sensitive_values=sensitive_values)
    safe_params = redact_headers(query_params, sensitive_values=sensitive_values)
    safe_body = redact_json_or_text(body_text, sensitive_values=sensitive_values)
    safe_error = redact_json_or_text(error_message, sensitive_values=sensitive_values)

    snapshot = {
        "method": method,
        "url": safe_url,
        "headers": safe_headers,
        "query_params": safe_params,
        "body": {
            "type": body_type,
            "text": safe_body[:4000] if safe_body else "",
        },
        "auth": {"type": auth_type},
    }

    entry = ApiRequestHistory(
        saved_request_id=saved_request_id,
        collection_id=collection_id,
        request_name=request_name,
        method=method,
        redacted_url=safe_url,
        status_code=status_code,
        duration_ms=duration_ms,
        response_size=response_size,
        response_content_type=response_content_type,
        execution_status=execution_status,
        error_message=safe_error,
        redacted_request_snapshot=snapshot,
        assertions_summary=assertions_summary,
    )
    db.add(entry)
    db.flush()

    # Retention cap: remove oldest rows beyond MAX_HISTORY_ENTRIES.
    total = db.query(ApiRequestHistory).count()
    if total > MAX_HISTORY_ENTRIES:
        excess = total - MAX_HISTORY_ENTRIES
        old_rows = (
            db.query(ApiRequestHistory.id)
            .order_by(ApiRequestHistory.executed_at.asc(), ApiRequestHistory.id.asc())
            .limit(excess)
            .all()
        )
        old_ids = [r[0] for r in old_rows]
        if old_ids:
            db.query(ApiRequestHistory).filter(ApiRequestHistory.id.in_(old_ids)).delete(
                synchronize_session=False
            )

    db.commit()
    db.refresh(entry)
    return entry


def list_history(
    db: Session,
    search: Optional[str] = None,
    method: Optional[str] = None,
    limit: int = 50,
) -> List[HistorySummarySchema]:
    bounded = max(1, min(limit, 200))
    query = db.query(ApiRequestHistory)
    if method and method.upper() != "ALL":
        query = query.filter(ApiRequestHistory.method == method.upper())
    rows = (
        query.order_by(desc(ApiRequestHistory.executed_at), desc(ApiRequestHistory.id))
        .limit(bounded)
        .all()
    )
    q = (search or "").strip().lower()
    results = []
    for row in rows:
        if q and q not in f"{row.request_name} {row.redacted_url} {row.method}".lower():
            continue
        results.append(_to_history_summary(row))
    return results


def get_history_detail(db: Session, history_id: int) -> HistoryDetailSchema:
    row = db.query(ApiRequestHistory).filter(ApiRequestHistory.id == history_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail=f"History entry {history_id} not found.")
    summary = _to_history_summary(row)
    return HistoryDetailSchema(
        **summary.model_dump(),
        redacted_request_snapshot=row.redacted_request_snapshot or {},
    )


def delete_history_entry(db: Session, history_id: int) -> dict:
    row = db.query(ApiRequestHistory).filter(ApiRequestHistory.id == history_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail=f"History entry {history_id} not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "history_id": history_id}


def clear_history(db: Session) -> dict:
    count = db.query(ApiRequestHistory).delete()
    db.commit()
    return {"cleared": True, "deleted_count": count}
