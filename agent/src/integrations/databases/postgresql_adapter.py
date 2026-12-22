"""PostgreSQL database adapter with SSL options, read-only transaction guard, and pg_cancel_backend."""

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

_ALLOWED_SSL_MODES = {"disable", "allow", "prefer", "require", "verify-ca", "verify-full"}


def _detect_pg_driver() -> Tuple[Optional[str], Optional[str]]:
    for pkg in ("psycopg", "psycopg2"):
        if importlib.util.find_spec(pkg) is not None:
            mod = importlib.import_module(pkg)
            return pkg, getattr(mod, "__version__", "installed")
    return None, None


class PostgreSQLAdapter(DatabaseAdapter):
    """Adapter for PostgreSQL servers via psycopg (v3) or psycopg2."""

    database_type = "postgresql"

    def check_driver(self) -> Tuple[bool, Optional[str], Optional[str]]:
        pkg, ver = _detect_pg_driver()
        if pkg:
            return True, f"{pkg} ({ver})", None
        return (
            False,
            None,
            'PostgreSQL driver not installed. Install with: pip install "psycopg[binary]"',
        )

    def _connect_raw(self, config: ConnectionConfig, *, timeout_seconds: float = 10.0):
        pkg, _ = _detect_pg_driver()
        if not pkg:
            raise DatabaseIntegrationError(
                'PostgreSQL driver is missing. Install in agent/venv: pip install "psycopg[binary]"',
                status_code=400,
                driver_install_hint='pip install "psycopg[binary]"',
            )

        mod = importlib.import_module(pkg)
        ssl_cfg = config.ssl_configuration or {}
        ssl_mode = str(ssl_cfg.get("mode") or "prefer").lower()
        if ssl_mode not in _ALLOWED_SSL_MODES:
            raise DatabaseIntegrationError(f"Unsupported PostgreSQL sslmode '{ssl_mode}'.")

        kwargs: Dict[str, Any] = {
            "host": config.host or "127.0.0.1",
            "port": int(config.port or 5432),
            "dbname": config.database_name or "postgres",
            "user": config.username or "postgres",
            "password": config.password or "",
            "connect_timeout": max(2, int(timeout_seconds)),
            "sslmode": ssl_mode,
        }
        if ssl_cfg.get("sslrootcert"):
            kwargs["sslrootcert"] = str(ssl_cfg["sslrootcert"])

        try:
            conn = mod.connect(**kwargs)
            return conn
        except Exception as exc:
            raise DatabaseIntegrationError(
                redact_database_error(f"PostgreSQL connection failed: {exc}", config.password),
                status_code=400,
            ) from exc

    def test_connection(
        self, config: ConnectionConfig, timeout_seconds: float = 10.0
    ) -> Dict[str, Any]:
        start = time.perf_counter()
        conn = self._connect_raw(config, timeout_seconds=timeout_seconds)
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT version()")
                row = cur.fetchone()
                ver = str(row[0]).split(",")[0] if row else "PostgreSQL"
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
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        s.schema_name,
                        COALESCE(SUM(CASE WHEN t.table_type = 'BASE TABLE' THEN 1 ELSE 0 END), 0) AS table_count,
                        COALESCE(SUM(CASE WHEN t.table_type = 'VIEW' THEN 1 ELSE 0 END), 0) AS view_count
                    FROM information_schema.schemata s
                    LEFT JOIN information_schema.tables t
                      ON t.table_schema = s.schema_name
                    WHERE s.schema_name NOT LIKE 'pg_%'
                      AND s.schema_name <> 'information_schema'
                    GROUP BY s.schema_name
                    ORDER BY s.schema_name ASC
                    """
                )
                return [
                    {
                        "name": str(r[0]),
                        "table_count": int(r[1] or 0),
                        "view_count": int(r[2] or 0),
                        "is_default": str(r[0]) == "public",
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
        target_schema = schema_name or "public"
        conn = self._connect_raw(config)
        try:
            sql = """
                SELECT
                    t.table_schema,
                    t.table_name,
                    CASE WHEN t.table_type = 'VIEW' THEN 'view' ELSE 'table' END AS obj_type,
                    st.n_live_tup
                FROM information_schema.tables t
                LEFT JOIN pg_stat_user_tables st
                  ON st.schemaname = t.table_schema AND st.relname = t.table_name
                WHERE t.table_schema = %s
            """
            params: List[Any] = [target_schema]
            if search and search.strip():
                sql += " AND LOWER(t.table_name) LIKE %s"
                params.append(f"%{search.strip().lower()}%")
            sql += " ORDER BY obj_type ASC, t.table_name ASC"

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
        target_schema = schema_name or "public"
        conn = self._connect_raw(config)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT table_type
                    FROM information_schema.tables
                    WHERE table_schema = %s AND table_name = %s
                    """,
                    (target_schema, table_name),
                )
                tbl_row = cur.fetchone()
                if not tbl_row:
                    raise DatabaseIntegrationError(
                        f"Table or view '{target_schema}.{table_name}' not found.",
                        status_code=404,
                    )
                obj_type = "view" if tbl_row[0] == "VIEW" else "table"

                cur.execute(
                    """
                    SELECT kcu.column_name
                    FROM information_schema.table_constraints tc
                    JOIN information_schema.key_column_usage kcu
                      ON tc.constraint_name = kcu.constraint_name
                     AND tc.table_schema = kcu.table_schema
                    WHERE tc.table_schema = %s
                      AND tc.table_name = %s
                      AND tc.constraint_type = 'PRIMARY KEY'
                    ORDER BY kcu.ordinal_position
                    """,
                    (target_schema, table_name),
                )
                primary_keys = [str(r[0]) for r in cur.fetchall()]
                pk_set = set(primary_keys)

                cur.execute(
                    """
                    SELECT
                        kcu.column_name,
                        ccu.table_schema AS foreign_table_schema,
                        ccu.table_name AS foreign_table_name,
                        ccu.column_name AS foreign_column_name
                    FROM information_schema.table_constraints tc
                    JOIN information_schema.key_column_usage kcu
                      ON tc.constraint_name = kcu.constraint_name
                     AND tc.table_schema = kcu.table_schema
                    JOIN information_schema.constraint_column_usage ccu
                      ON ccu.constraint_name = tc.constraint_name
                     AND ccu.table_schema = tc.table_schema
                    WHERE tc.constraint_type = 'FOREIGN KEY'
                      AND tc.table_schema = %s
                      AND tc.table_name = %s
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
                    SELECT column_name, data_type, is_nullable, column_default
                    FROM information_schema.columns
                    WHERE table_schema = %s AND table_name = %s
                    ORDER BY ordinal_position
                    """,
                    (target_schema, table_name),
                )
                columns = []
                for r in cur.fetchall():
                    col_name = str(r[0])
                    fk_ref = fk_map.get(col_name)
                    columns.append(
                        {
                            "name": col_name,
                            "data_type": str(r[1]),
                            "nullable": str(r[2]).upper() == "YES",
                            "default_value": str(r[3]) if r[3] is not None else None,
                            "is_primary_key": col_name in pk_set,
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
                    SELECT indexname, indexdef
                    FROM pg_indexes
                    WHERE schemaname = %s AND tablename = %s
                    ORDER BY indexname
                    """,
                    (target_schema, table_name),
                )
                indexes = [
                    {
                        "name": str(r[0]),
                        "unique": "UNIQUE INDEX" in str(r[1]).upper(),
                        "origin": str(r[1]),
                        "columns": [],
                    }
                    for r in cur.fetchall()
                ]

                cur.execute(
                    """
                    SELECT constraint_name, constraint_type
                    FROM information_schema.table_constraints
                    WHERE table_schema = %s AND table_name = %s
                    ORDER BY constraint_name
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
                    "row_count": None,
                    "columns": columns,
                    "primary_keys": primary_keys,
                    "foreign_keys": foreign_keys,
                    "indexes": indexes,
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
        backend_pid: Optional[int] = None

        try:
            with conn.cursor() as cur:
                cur.execute("SELECT pg_backend_pid()")
                pid_row = cur.fetchone()
                backend_pid = int(pid_row[0]) if pid_row else None
                cur.execute(f"SET statement_timeout = {int(timeout * 1000)}")
                if config.is_read_only:
                    cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")

            def _do_cancel() -> None:
                if backend_pid is None:
                    return
                try:
                    c2 = self._connect_raw(config, timeout_seconds=5.0)
                    try:
                        with c2.cursor() as ccur:
                            ccur.execute("SELECT pg_cancel_backend(%s)", (backend_pid,))
                        c2.commit()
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
            if "statement timeout" in msg.lower():
                raise DatabaseIntegrationError(
                    f"Query exceeded timeout ({timeout:.1f}s).", status_code=504
                ) from exc
            if "canceling statement" in msg.lower():
                raise DatabaseIntegrationError("Query execution cancelled by user.", status_code=499) from exc
            raise DatabaseIntegrationError(msg, status_code=400) from exc
        finally:
            unregister_active_query(config.connection_id)
            conn.close()
