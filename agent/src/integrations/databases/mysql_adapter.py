"""MySQL database adapter via PyMySQL with SSL support, read-only session enforcement, and KILL QUERY."""

from __future__ import annotations

import importlib
import importlib.util
import time
from typing import Any, Dict, List, Optional, Tuple

from src.integrations.databases.base import (
    ConnectionConfig,
    DatabaseAdapter,
    DatabaseIntegrationError,
    DEFAULT_QUERY_TIMEOUT,
    MAX_QUERY_ROWS,
    QueryExecutionOutput,
    clamp_query_timeout,
    redact_database_error,
    register_active_query,
    serialize_cell_value,
    unregister_active_query,
)


def _detect_mysql_driver() -> Tuple[Optional[str], Optional[str]]:
    if importlib.util.find_spec("pymysql") is not None:
        mod = importlib.import_module("pymysql")
        return "pymysql", getattr(mod, "__version__", "installed")
    return None, None


class MySQLAdapter(DatabaseAdapter):
    """Adapter for MySQL / MariaDB servers via PyMySQL."""

    database_type = "mysql"

    def check_driver(self) -> Tuple[bool, Optional[str], Optional[str]]:
        pkg, ver = _detect_mysql_driver()
        if pkg:
            return True, f"{pkg} ({ver})", None
        return (
            False,
            None,
            "MySQL driver not installed. Install with: pip install pymysql",
        )

    def _connect_raw(self, config: ConnectionConfig, *, timeout_seconds: float = 10.0):
        pkg, _ = _detect_mysql_driver()
        if not pkg:
            raise DatabaseIntegrationError(
                "MySQL driver is missing. Install in agent/venv: pip install pymysql",
                status_code=400,
                driver_install_hint="pip install pymysql",
            )

        pymysql = importlib.import_module(pkg)
        ssl_cfg = config.ssl_configuration or {}
        ssl_mode = str(ssl_cfg.get("mode") or "prefer").lower()
        ssl_kwargs: Optional[Dict[str, Any]] = None
        if ssl_mode in {"require", "verify-ca", "verify-full"}:
            ssl_kwargs = {}
            if ssl_cfg.get("sslrootcert"):
                ssl_kwargs["ca"] = str(ssl_cfg["sslrootcert"])

        try:
            kwargs: Dict[str, Any] = {
                "host": config.host or "127.0.0.1",
                "port": int(config.port or 3306),
                "database": config.database_name or "",
                "user": config.username or "root",
                "password": config.password or "",
                "connect_timeout": max(2, int(timeout_seconds)),
                "read_timeout": int(timeout_seconds),
                "charset": "utf8mb4",
            }
            if ssl_kwargs is not None:
                kwargs["ssl"] = ssl_kwargs
            return pymysql.connect(**kwargs)
        except Exception as exc:
            raise DatabaseIntegrationError(
                redact_database_error(f"MySQL connection failed: {exc}", config.password),
                status_code=400,
            ) from exc

    def test_connection(
        self, config: ConnectionConfig, timeout_seconds: float = 10.0
    ) -> Dict[str, Any]:
        start = time.perf_counter()
        conn = self._connect_raw(config, timeout_seconds=timeout_seconds)
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT VERSION()")
                row = cur.fetchone()
                ver = f"MySQL {row[0]}" if row else "MySQL"
            elapsed = (time.perf_counter() - start) * 1000.0
            return {
                "success": True,
                "server_version": ver,
                "latency_ms": round(elapsed, 2),
                "read_only": config.is_read_only,
            }
        finally:
            conn.close()

    def list_schemas(self, config: ConnectionConfig) -> List[Dict[str, Any]]:
        conn = self._connect_raw(config)
        default_db = config.database_name or ""
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        s.SCHEMA_NAME,
                        COALESCE(SUM(CASE WHEN t.TABLE_TYPE = 'BASE TABLE' THEN 1 ELSE 0 END), 0),
                        COALESCE(SUM(CASE WHEN t.TABLE_TYPE = 'VIEW' THEN 1 ELSE 0 END), 0)
                    FROM information_schema.SCHEMATA s
                    LEFT JOIN information_schema.TABLES t
                      ON t.TABLE_SCHEMA = s.SCHEMA_NAME
                    WHERE s.SCHEMA_NAME NOT IN ('information_schema', 'mysql', 'performance_schema', 'sys')
                    GROUP BY s.SCHEMA_NAME
                    ORDER BY s.SCHEMA_NAME ASC
                    """
                )
                return [
                    {
                        "name": str(r[0]),
                        "table_count": int(r[1] or 0),
                        "view_count": int(r[2] or 0),
                        "is_default": str(r[0]) == default_db,
                    }
                    for r in cur.fetchall()
                ]
        finally:
            conn.close()

    def list_tables(
        self,
        config: ConnectionConfig,
        schema_name: Optional[str] = None,
        search: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        target_schema = schema_name or config.database_name or ""
        conn = self._connect_raw(config)
        try:
            sql = """
                SELECT
                    TABLE_SCHEMA,
                    TABLE_NAME,
                    CASE WHEN TABLE_TYPE = 'VIEW' THEN 'view' ELSE 'table' END AS obj_type,
                    TABLE_ROWS
                FROM information_schema.TABLES
                WHERE TABLE_SCHEMA = %s
            """
            params: List[Any] = [target_schema]
            if search and search.strip():
                sql += " AND LOWER(TABLE_NAME) LIKE %s"
                params.append(f"%{search.strip().lower()}%")
            sql += " ORDER BY obj_type ASC, TABLE_NAME ASC"

            with conn.cursor() as cur:
                cur.execute(sql, params)
                return [
                    {
                        "schema": str(r[0]),
                        "name": str(r[1]),
                        "table_type": str(r[2]),
                        "row_count": int(r[3]) if r[3] is not None else None,
                    }
                    for r in cur.fetchall()
                ]
        finally:
            conn.close()

    def inspect_table(
        self,
        config: ConnectionConfig,
        table_name: str,
        schema_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        target_schema = schema_name or config.database_name or ""
        conn = self._connect_raw(config)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT TABLE_TYPE, TABLE_ROWS
                    FROM information_schema.TABLES
                    WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
                    """,
                    (target_schema, table_name),
                )
                tbl = cur.fetchone()
                if not tbl:
                    raise DatabaseIntegrationError(
                        f"Table or view '{target_schema}.{table_name}' not found.",
                        status_code=404,
                    )
                obj_type = "view" if tbl[0] == "VIEW" else "table"
                est_rows = int(tbl[1]) if tbl[1] is not None else None

                cur.execute(
                    """
                    SELECT COLUMN_NAME, REFERENCED_TABLE_SCHEMA, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME
                    FROM information_schema.KEY_COLUMN_USAGE
                    WHERE TABLE_SCHEMA = %s
                      AND TABLE_NAME = %s
                      AND REFERENCED_TABLE_NAME IS NOT NULL
                    """,
                    (target_schema, table_name),
                )
                foreign_keys = [
                    {
                        "column": str(r[0]),
                        "referenced_schema": str(r[1]),
                        "referenced_table": str(r[2]),
                        "referenced_column": str(r[3]),
                    }
                    for r in cur.fetchall()
                ]
                fk_map = {fk["column"]: fk for fk in foreign_keys}

                cur.execute(
                    """
                    SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT, COLUMN_KEY
                    FROM information_schema.COLUMNS
                    WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
                    ORDER BY ORDINAL_POSITION
                    """,
                    (target_schema, table_name),
                )
                columns = []
                primary_keys: List[str] = []
                for r in cur.fetchall():
                    col_name = str(r[0])
                    is_pk = str(r[4] or "").upper() == "PRI"
                    if is_pk:
                        primary_keys.append(col_name)
                    fk_ref = fk_map.get(col_name)
                    columns.append(
                        {
                            "name": col_name,
                            "data_type": str(r[1]),
                            "nullable": str(r[2]).upper() == "YES",
                            "default_value": str(r[3]) if r[3] is not None else None,
                            "is_primary_key": is_pk,
                            "is_foreign_key": fk_ref is not None,
                            "references": (
                                f"{fk_ref['referenced_table']}.{fk_ref['referenced_column']}"
                                if fk_ref
                                else None
                            ),
                        }
                    )

                cur.execute(
                    """
                    SELECT INDEX_NAME, NON_UNIQUE, COLUMN_NAME
                    FROM information_schema.STATISTICS
                    WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
                    ORDER BY INDEX_NAME, SEQ_IN_INDEX
                    """,
                    (target_schema, table_name),
                )
                idx_grouped: Dict[str, Dict[str, Any]] = {}
                for r in cur.fetchall():
                    idx_name = str(r[0])
                    item = idx_grouped.setdefault(
                        idx_name,
                        {
                            "name": idx_name,
                            "unique": int(r[1] or 0) == 0,
                            "origin": "index",
                            "columns": [],
                        },
                    )
                    item["columns"].append(str(r[2]))

                cur.execute(
                    """
                    SELECT CONSTRAINT_NAME, CONSTRAINT_TYPE
                    FROM information_schema.TABLE_CONSTRAINTS
                    WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
                    ORDER BY CONSTRAINT_NAME
                    """,
                    (target_schema, table_name),
                )
                constraints = [
                    {"name": str(r[0]), "type": str(r[1]), "columns": []}
                    for r in cur.fetchall()
                ]

                return {
                    "schema": target_schema,
                    "name": table_name,
                    "table_type": obj_type,
                    "row_count": est_rows,
                    "columns": columns,
                    "primary_keys": primary_keys,
                    "foreign_keys": foreign_keys,
                    "indexes": list(idx_grouped.values()),
                    "constraints": constraints,
                    "ddl": None,
                }
        finally:
            conn.close()

    def execute_query(
        self,
        config: ConnectionConfig,
        sql: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        max_rows: int = 1000,
        timeout_seconds: float = DEFAULT_QUERY_TIMEOUT,
    ) -> QueryExecutionOutput:
        timeout = clamp_query_timeout(timeout_seconds)
        row_cap = max(1, min(MAX_QUERY_ROWS, int(max_rows)))
        conn = self._connect_raw(config, timeout_seconds=timeout)
        thread_id: Optional[int] = getattr(conn, "thread_id", lambda: None)()

        try:
            with conn.cursor() as cur:
                if config.is_read_only:
                    cur.execute("SET SESSION TRANSACTION READ ONLY")

            def _do_cancel() -> None:
                if thread_id is None:
                    return
                try:
                    c2 = self._connect_raw(config, timeout_seconds=5.0)
                    try:
                        with c2.cursor() as ccur:
                            ccur.execute(f"KILL QUERY {int(thread_id)}")
                    finally:
                        c2.close()
                except Exception:
                    pass

            register_active_query(config.connection_id, _do_cancel)
            start = time.perf_counter()

            with conn.cursor() as cur:
                if params:
                    cur.execute(sql, params)
                else:
                    cur.execute(sql)

                has_result_set = cur.description is not None
                columns: List[Dict[str, Optional[str]]] = []
                rows: List[List[Any]] = []
                truncated = False
                affected_rows: Optional[int] = None

                if has_result_set:
                    columns = [
                        {"name": str(d[0]), "data_type": None} for d in (cur.description or [])
                    ]
                    fetched = cur.fetchmany(row_cap + 1)
                    if len(fetched) > row_cap:
                        truncated = True
                        fetched = fetched[:row_cap]
                    for r in fetched:
                        rows.append([serialize_cell_value(v) for v in r])
                else:
                    affected_rows = cur.rowcount if cur.rowcount >= 0 else 0
                conn.commit()

            duration_ms = (time.perf_counter() - start) * 1000.0
            return QueryExecutionOutput(
                columns=columns,
                rows=rows,
                row_count=len(rows),
                total_rows_fetched=len(rows),
                affected_rows=affected_rows,
                has_result_set=has_result_set,
                truncated=truncated,
                duration_ms=round(duration_ms, 2),
            )
        except Exception as exc:
            try:
                conn.rollback()
            except Exception:
                pass
            msg = redact_database_error(str(exc), config.password)
            if "timed out" in msg.lower():
                raise DatabaseIntegrationError(
                    f"Query exceeded timeout ({timeout:.1f}s).", status_code=504
                ) from exc
            raise DatabaseIntegrationError(msg, status_code=400) from exc
        finally:
            unregister_active_query(config.connection_id)
            conn.close()
