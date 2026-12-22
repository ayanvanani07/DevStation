"""Adapter registry and runtime driver inspection for supported database engines."""

from __future__ import annotations

from typing import Dict, List

from src.integrations.databases.base import (
    SUPPORTED_DB_TYPES,
    DatabaseAdapter,
    DatabaseIntegrationError,
)
from src.integrations.databases.mysql_adapter import MySQLAdapter
from src.integrations.databases.postgresql_adapter import PostgreSQLAdapter
from src.integrations.databases.sqlite_adapter import SQLiteAdapter

_ADAPTERS: Dict[str, DatabaseAdapter] = {
    "sqlite": SQLiteAdapter(),
    "postgresql": PostgreSQLAdapter(),
    "mysql": MySQLAdapter(),
}


def get_database_adapter(database_type: str) -> DatabaseAdapter:
    db_type = (database_type or "").strip().lower()
    if db_type not in SUPPORTED_DB_TYPES or db_type not in _ADAPTERS:
        raise DatabaseIntegrationError(
            f"Unsupported database type '{database_type}'. Supported types: sqlite, postgresql, mysql.",
            status_code=400,
        )
    return _ADAPTERS[db_type]


def list_driver_statuses() -> List[Dict[str, object]]:
    statuses: List[Dict[str, object]] = []
    for db_type in ("sqlite", "postgresql", "mysql"):
        adapter = _ADAPTERS[db_type]
        available, version, hint = adapter.check_driver()
        statuses.append(
            {
                "database_type": db_type,
                "available": available,
                "driver_version": version,
                "install_hint": hint,
            }
        )
    return statuses
