"""Database engine integration adapters (SQLite, PostgreSQL, MySQL)."""

from src.integrations.databases.base import (
    ConnectionConfig,
    DatabaseAdapter,
    DatabaseIntegrationError,
    QueryExecutionOutput,
    SqlAnalysisResult,
    analyze_sql_statement,
    format_sql_text,
    redact_database_error,
    validate_sqlite_path,
)
from src.integrations.databases.registry import get_database_adapter, list_driver_statuses

__all__ = [
    "ConnectionConfig",
    "DatabaseAdapter",
    "DatabaseIntegrationError",
    "QueryExecutionOutput",
    "SqlAnalysisResult",
    "analyze_sql_statement",
    "format_sql_text",
    "get_database_adapter",
    "list_driver_statuses",
    "redact_database_error",
    "validate_sqlite_path",
]
