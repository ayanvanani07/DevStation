"""Service layer for database schema, table, column, index, constraint, and relationship inspection."""

from __future__ import annotations

from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.integrations.databases.base import DatabaseIntegrationError, redact_database_error
from src.integrations.databases.registry import get_database_adapter
from src.schema.database_schema import (
    DatabaseSchemaInfo,
    DatabaseTableSummary,
    TableColumnSchema,
    TableDetailSchema,
    TableIndexSchema,
)
from src.services.database_connection_service import (
    build_connection_config,
    get_connection_row_or_404,
)


def list_schemas(db: Session, connection_id: int) -> List[DatabaseSchemaInfo]:
    row = get_connection_row_or_404(db, connection_id)
    cfg = build_connection_config(db, row)
    adapter = get_database_adapter(row.database_type)
    try:
        items = adapter.list_schemas(cfg)
    except DatabaseIntegrationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=redact_database_error(exc.message, cfg.password),
        ) from exc
    return [DatabaseSchemaInfo(**item) for item in items]


def list_tables(
    db: Session,
    connection_id: int,
    *,
    schema_name: Optional[str] = None,
    search: Optional[str] = None,
) -> List[DatabaseTableSummary]:
    row = get_connection_row_or_404(db, connection_id)
    cfg = build_connection_config(db, row)
    adapter = get_database_adapter(row.database_type)
    try:
        items = adapter.list_tables(cfg, schema_name=schema_name, search=search)
    except DatabaseIntegrationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=redact_database_error(exc.message, cfg.password),
        ) from exc
    return [DatabaseTableSummary(**item) for item in items]


def inspect_table(
    db: Session,
    connection_id: int,
    table_name: str,
    *,
    schema_name: Optional[str] = None,
) -> TableDetailSchema:
    row = get_connection_row_or_404(db, connection_id)
    cfg = build_connection_config(db, row)
    adapter = get_database_adapter(row.database_type)
    try:
        detail = adapter.inspect_table(cfg, table_name, schema_name=schema_name)
    except DatabaseIntegrationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=redact_database_error(exc.message, cfg.password),
        ) from exc
    return TableDetailSchema(**detail)


def get_table_columns(
    db: Session,
    connection_id: int,
    table_name: str,
    *,
    schema_name: Optional[str] = None,
) -> List[TableColumnSchema]:
    detail = inspect_table(db, connection_id, table_name, schema_name=schema_name)
    return detail.columns


def get_table_indexes(
    db: Session,
    connection_id: int,
    table_name: str,
    *,
    schema_name: Optional[str] = None,
) -> List[TableIndexSchema]:
    detail = inspect_table(db, connection_id, table_name, schema_name=schema_name)
    return detail.indexes
