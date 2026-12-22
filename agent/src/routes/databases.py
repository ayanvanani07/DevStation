"""HTTP routes for Phase 7 Database Management connections, explorer, queries, history, and saved queries."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from database.connection import get_db
from src.schema.database_schema import (
    DatabaseConnectionCreateRequest,
    DatabaseConnectionSchema,
    DatabaseConnectionTestRequest,
    DatabaseConnectionTestResponse,
    DatabaseConnectionUpdateRequest,
    DatabaseHistorySchema,
    DatabaseSchemaInfo,
    DatabaseTableSummary,
    DriverStatusSchema,
    ExecuteSqlQueryRequest,
    ExecuteSqlQueryResponse,
    FormatSqlRequest,
    FormatSqlResponse,
    SavedQueryCreateRequest,
    SavedQuerySchema,
    SavedQueryUpdateRequest,
    TableColumnSchema,
    TableDetailSchema,
    TableIndexSchema,
)
from src.services import (
    database_connection_service,
    database_explorer_service,
    database_history_service,
    database_query_service,
    saved_query_service,
)

router = APIRouter(prefix="/databases", tags=["databases"])


# ---------------------------------------------------------------------------
# Drivers & Connections
# ---------------------------------------------------------------------------


@router.get("/drivers", response_model=List[DriverStatusSchema], summary="Check database driver availability")
def list_database_drivers() -> List[DriverStatusSchema]:
    return database_connection_service.get_driver_statuses()


@router.get(
    "/connections",
    response_model=List[DatabaseConnectionSchema],
    summary="List saved database connections",
)
def list_connections(
    database_type: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[DatabaseConnectionSchema]:
    return database_connection_service.list_connections(
        db, database_type=database_type, search=search
    )


@router.post(
    "/connections",
    response_model=DatabaseConnectionSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Save a new database connection",
)
def create_connection(
    payload: DatabaseConnectionCreateRequest, db: Session = Depends(get_db)
) -> DatabaseConnectionSchema:
    return database_connection_service.create_connection(db, payload)


@router.post(
    "/connections/test",
    response_model=DatabaseConnectionTestResponse,
    summary="Test a database connection configuration",
)
def test_connection(
    payload: DatabaseConnectionTestRequest, db: Session = Depends(get_db)
) -> DatabaseConnectionTestResponse:
    return database_connection_service.test_connection_payload(db, payload)


@router.get(
    "/connections/{connection_id}",
    response_model=DatabaseConnectionSchema,
    summary="Get saved database connection details",
)
def get_connection(
    connection_id: int, db: Session = Depends(get_db)
) -> DatabaseConnectionSchema:
    return database_connection_service.get_connection(db, connection_id)


@router.patch(
    "/connections/{connection_id}",
    response_model=DatabaseConnectionSchema,
    summary="Update saved database connection",
)
def update_connection(
    connection_id: int,
    payload: DatabaseConnectionUpdateRequest,
    db: Session = Depends(get_db),
) -> DatabaseConnectionSchema:
    return database_connection_service.update_connection(db, connection_id, payload)


@router.delete("/connections/{connection_id}", summary="Delete saved database connection")
def delete_connection(connection_id: int, db: Session = Depends(get_db)) -> dict:
    return database_connection_service.delete_connection(db, connection_id)


@router.post(
    "/connections/{connection_id}/connect",
    response_model=DatabaseConnectionSchema,
    summary="Connect / reconnect to database",
)
def connect_database(
    connection_id: int, db: Session = Depends(get_db)
) -> DatabaseConnectionSchema:
    return database_connection_service.connect_connection(db, connection_id)


@router.post(
    "/connections/{connection_id}/disconnect",
    response_model=DatabaseConnectionSchema,
    summary="Mark database connection disconnected",
)
def disconnect_database(
    connection_id: int, db: Session = Depends(get_db)
) -> DatabaseConnectionSchema:
    return database_connection_service.disconnect_connection(db, connection_id)


# ---------------------------------------------------------------------------
# Metadata Explorer
# ---------------------------------------------------------------------------


@router.get(
    "/connections/{connection_id}/schemas",
    response_model=List[DatabaseSchemaInfo],
    summary="List schemas in database",
)
def list_schemas(
    connection_id: int, db: Session = Depends(get_db)
) -> List[DatabaseSchemaInfo]:
    return database_explorer_service.list_schemas(db, connection_id)


@router.get(
    "/connections/{connection_id}/tables",
    response_model=List[DatabaseTableSummary],
    summary="List tables and views in database",
)
def list_tables(
    connection_id: int,
    schema_name: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[DatabaseTableSummary]:
    return database_explorer_service.list_tables(
        db, connection_id, schema_name=schema_name, search=search
    )


@router.get(
    "/connections/{connection_id}/tables/{table_name}",
    response_model=TableDetailSchema,
    summary="Inspect table columns, keys, indexes, constraints, and DDL",
)
def inspect_table(
    connection_id: int,
    table_name: str,
    schema_name: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> TableDetailSchema:
    return database_explorer_service.inspect_table(
        db, connection_id, table_name, schema_name=schema_name
    )


@router.get(
    "/connections/{connection_id}/tables/{table_name}/columns",
    response_model=List[TableColumnSchema],
    summary="List table columns",
)
def list_table_columns(
    connection_id: int,
    table_name: str,
    schema_name: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[TableColumnSchema]:
    return database_explorer_service.get_table_columns(
        db, connection_id, table_name, schema_name=schema_name
    )


@router.get(
    "/connections/{connection_id}/tables/{table_name}/indexes",
    response_model=List[TableIndexSchema],
    summary="List table indexes",
)
def list_table_indexes(
    connection_id: int,
    table_name: str,
    schema_name: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[TableIndexSchema]:
    return database_explorer_service.get_table_indexes(
        db, connection_id, table_name, schema_name=schema_name
    )


# ---------------------------------------------------------------------------
# Query Execution, Formatting & History
# ---------------------------------------------------------------------------


@router.post(
    "/connections/{connection_id}/query",
    response_model=ExecuteSqlQueryResponse,
    summary="Execute single SQL statement with bounded rows and pagination",
)
def execute_query(
    connection_id: int,
    payload: ExecuteSqlQueryRequest,
    db: Session = Depends(get_db),
) -> ExecuteSqlQueryResponse:
    return database_query_service.execute_sql_query(db, connection_id, payload)


@router.post(
    "/connections/{connection_id}/query/cancel",
    summary="Cancel currently running query on connection",
)
def cancel_query(connection_id: int) -> dict:
    return database_query_service.cancel_query_for_connection(connection_id)


@router.post("/format-sql", response_model=FormatSqlResponse, summary="Format SQL text")
def format_sql(payload: FormatSqlRequest) -> FormatSqlResponse:
    return FormatSqlResponse(formatted_sql=database_query_service.format_sql(payload.query_text))


@router.get(
    "/history",
    response_model=List[DatabaseHistorySchema],
    summary="List SQL query history across connections",
)
def list_all_history(
    connection_id: Optional[int] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> List[DatabaseHistorySchema]:
    return database_history_service.list_history(
        db, connection_id=connection_id, search=search, limit=limit
    )


@router.get(
    "/connections/{connection_id}/history",
    response_model=List[DatabaseHistorySchema],
    summary="List SQL query history for a connection",
)
def list_connection_history(
    connection_id: int,
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> List[DatabaseHistorySchema]:
    return database_history_service.list_history(
        db, connection_id=connection_id, search=search, limit=limit
    )


@router.delete("/history/{history_id}", summary="Delete query history entry")
def delete_history(history_id: int, db: Session = Depends(get_db)) -> dict:
    return database_history_service.delete_history_entry(db, history_id)


@router.delete("/history", summary="Clear query history")
def clear_history(
    connection_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    return database_history_service.clear_history(db, connection_id=connection_id)


# ---------------------------------------------------------------------------
# Saved Queries
# ---------------------------------------------------------------------------


@router.get(
    "/saved-queries",
    response_model=List[SavedQuerySchema],
    summary="List saved SQL queries",
)
def list_saved_queries(
    connection_id: Optional[int] = Query(default=None),
    folder_name: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[SavedQuerySchema]:
    return saved_query_service.list_saved_queries(
        db, connection_id=connection_id, folder_name=folder_name, search=search
    )


@router.post(
    "/saved-queries",
    response_model=SavedQuerySchema,
    status_code=status.HTTP_201_CREATED,
    summary="Save SQL query",
)
def create_saved_query(
    payload: SavedQueryCreateRequest, db: Session = Depends(get_db)
) -> SavedQuerySchema:
    return saved_query_service.create_saved_query(db, payload)


@router.patch(
    "/saved-queries/{query_id}",
    response_model=SavedQuerySchema,
    summary="Update saved SQL query",
)
def update_saved_query(
    query_id: int,
    payload: SavedQueryUpdateRequest,
    db: Session = Depends(get_db),
) -> SavedQuerySchema:
    return saved_query_service.update_saved_query(db, query_id, payload)


@router.delete("/saved-queries/{query_id}", summary="Delete saved SQL query")
def delete_saved_query(query_id: int, db: Session = Depends(get_db)) -> dict:
    return saved_query_service.delete_saved_query(db, query_id)
