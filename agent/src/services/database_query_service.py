"""Controlled SQL execution service with statement validation, destructive confirmation, pagination, and cancellation."""

from __future__ import annotations

import logging
import math
import time
from typing import Any, Dict

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.integrations.databases.base import (
    DatabaseIntegrationError,
    MAX_PAGE_SIZE,
    MAX_QUERY_ROWS,
    analyze_sql_statement,
    cancel_active_query,
    format_sql_text,
    redact_database_error,
)
from src.integrations.databases.registry import get_database_adapter
from src.schema.database_schema import ExecuteSqlQueryRequest, ExecuteSqlQueryResponse, QueryColumnSchema
from src.services.database_connection_service import (
    build_connection_config,
    get_connection_row_or_404,
)
from src.services.database_history_service import record_query_history

logger = logging.getLogger("devstation.databases")


def execute_sql_query(
    db: Session, connection_id: int, payload: ExecuteSqlQueryRequest
) -> ExecuteSqlQueryResponse:
    row = get_connection_row_or_404(db, connection_id)
    cfg = build_connection_config(db, row)

    try:
        analysis = analyze_sql_statement(payload.query_text)
    except DatabaseIntegrationError as exc:
        record_query_history(
            db,
            connection_id=connection_id,
            query_text=payload.query_text,
            execution_status="error",
            execution_duration=0.0,
            returned_row_count=0,
            error_summary=exc.message,
            secret_to_redact=cfg.password,
        )
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    if cfg.is_read_only and analysis.is_write_query:
        msg = f"Connection '{cfg.name}' is configured as read-only; {analysis.primary_verb} queries are blocked."
        record_query_history(
            db,
            connection_id=connection_id,
            query_text=analysis.normalized_sql,
            execution_status="error",
            execution_duration=0.0,
            returned_row_count=0,
            error_summary=msg,
            secret_to_redact=cfg.password,
        )
        raise HTTPException(status_code=403, detail=msg)

    if analysis.is_destructive and not payload.confirm_destructive:
        raise HTTPException(
            status_code=409,
            detail={
                "message": analysis.destructive_reason
                or f"{analysis.primary_verb} statement requires explicit confirmation.",
                "requires_confirmation": True,
                "primary_verb": analysis.primary_verb,
            },
        )

    adapter = get_database_adapter(row.database_type)
    max_rows = max(1, min(MAX_QUERY_ROWS, int(payload.max_rows)))
    page_size = max(1, min(MAX_PAGE_SIZE, int(payload.page_size)))
    page = max(1, int(payload.page))

    t0 = time.perf_counter()
    try:
        output = adapter.execute_query(
            cfg,
            analysis.normalized_sql,
            max_rows=max_rows,
            timeout_seconds=payload.timeout_seconds,
        )
    except DatabaseIntegrationError as exc:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        status_label = "cancelled" if exc.status_code == 499 else "error"
        safe_msg = redact_database_error(exc.message, cfg.password)
        record_query_history(
            db,
            connection_id=connection_id,
            query_text=analysis.normalized_sql,
            execution_status=status_label,
            execution_duration=elapsed_ms,
            returned_row_count=0,
            error_summary=safe_msg,
            secret_to_redact=cfg.password,
        )
        raise HTTPException(status_code=exc.status_code, detail=safe_msg) from exc

    total_rows = output.total_rows_fetched
    total_pages = max(1, math.ceil(total_rows / page_size)) if total_rows > 0 else 1
    safe_page = min(page, total_pages)
    start_idx = (safe_page - 1) * page_size
    end_idx = start_idx + page_size
    page_rows = output.rows[start_idx:end_idx]

    hist = record_query_history(
        db,
        connection_id=connection_id,
        query_text=analysis.normalized_sql,
        execution_status="success",
        execution_duration=output.duration_ms,
        returned_row_count=output.affected_rows if not output.has_result_set else total_rows,
        error_summary=None,
        secret_to_redact=cfg.password,
    )

    return ExecuteSqlQueryResponse(
        connection_id=connection_id,
        status="success",
        primary_verb=analysis.primary_verb,
        has_result_set=output.has_result_set,
        columns=[QueryColumnSchema(**c) for c in output.columns],
        rows=page_rows,
        total_rows=total_rows,
        page=safe_page,
        page_size=page_size,
        total_pages=total_pages,
        affected_rows=output.affected_rows,
        truncated=output.truncated,
        duration_ms=output.duration_ms,
        history_id=hist.id,
    )


def cancel_query_for_connection(connection_id: int) -> Dict[str, Any]:
    cancelled = cancel_active_query(connection_id)
    return {
        "connection_id": connection_id,
        "cancelled": cancelled,
        "message": (
            "Cancellation signal sent to active query."
            if cancelled
            else "No active running query found for this connection."
        ),
    }


def format_sql(query_text: str) -> str:
    return format_sql_text(query_text)
