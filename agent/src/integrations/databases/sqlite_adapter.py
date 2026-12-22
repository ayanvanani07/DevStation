"""SQLite database adapter with read-only URI protection, interruptible queries, and rich PRAGMA metadata."""

from __future__ import annotations

import sqlite3
import threading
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
    quote_identifier,
    redact_database_error,
    register_active_query,
    serialize_cell_value,
    unregister_active_query,
    validate_sqlite_path,
)


class SQLiteAdapter(DatabaseAdapter):
    """Adapter for local SQLite databases using Python stdlib sqlite3."""

    database_type = "sqlite"

    def check_driver(self) -> Tuple[bool, Optional[str], Optional[str]]:
        return True, f"sqlite3 ({sqlite3.sqlite_version})", None

    def _open_connection(
        self, config: ConnectionConfig, *, timeout_seconds: float = 10.0
    ) -> sqlite3.Connection:
        resolved = validate_sqlite_path(config.sqlite_file_path or "", require_existing=True)
        try:
            if config.is_read_only:
                uri = f"file:{resolved.as_posix()}?mode=ro"
                conn = sqlite3.connect(
                    uri,
                    uri=True,
                    timeout=timeout_seconds,
                    check_same_thread=False,
                )
                conn.execute("PRAGMA query_only = ON")
            else:
                conn = sqlite3.connect(
                    str(resolved),
                    timeout=timeout_seconds,
                    check_same_thread=False,
                )
                conn.execute("PRAGMA foreign_keys = ON")
            conn.row_factory = sqlite3.Row
            return conn
        except sqlite3.Error as exc:
            raise DatabaseIntegrationError(
                redact_database_error(f"SQLite connection failed: {exc}"),
                status_code=400,
            ) from exc

    def test_connection(
        self, config: ConnectionConfig, timeout_seconds: float = 10.0
    ) -> Dict[str, Any]:
        start = time.perf_counter()
        conn = self._open_connection(config, timeout_seconds=timeout_seconds)
        try:
            row = conn.execute("SELECT sqlite_version() AS ver").fetchone()
            ver = row["ver"] if row else sqlite3.sqlite_version
            elapsed = (time.perf_counter() - start) * 1000.0
            return {
                "success": True,
                "server_version": f"SQLite {ver}",
                "latency_ms": round(elapsed, 2),
                "read_only": config.is_read_only,
            }
        finally:
            conn.close()

    def list_schemas(self, config: ConnectionConfig) -> List[Dict[str, Any]]:
        conn = self._open_connection(config)
        try:
            db_rows = conn.execute("PRAGMA database_list").fetchall()
            schemas: List[Dict[str, Any]] = []
            for db_row in db_rows:
                schema_name = str(db_row["name"])
                if schema_name == "temp":
                    continue
                master_tbl = (
                    "sqlite_master"
                    if schema_name == "main"
                    else f"{quote_identifier(schema_name, 'sqlite')}.sqlite_master"
                )
                counts = conn.execute(
                    f"""
                    SELECT
                        SUM(CASE WHEN type = 'table' AND name NOT LIKE 'sqlite_%' THEN 1 ELSE 0 END) AS table_count,
                        SUM(CASE WHEN type = 'view' THEN 1 ELSE 0 END) AS view_count
                    FROM {master_tbl}
                    """
                ).fetchone()
                schemas.append(
                    {
                        "name": schema_name,
                        "table_count": int(counts["table_count"] or 0) if counts else 0,
                        "view_count": int(counts["view_count"] or 0) if counts else 0,
                        "is_default": schema_name == "main",
                    }
                )
            return schemas
        finally:
            conn.close()

    def list_tables(
        self,
        config: ConnectionConfig,
        schema_name: Optional[str] = None,
        search: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        target_schema = schema_name or "main"
        master_tbl = (
            "sqlite_master"
            if target_schema == "main"
            else f"{quote_identifier(target_schema, 'sqlite')}.sqlite_master"
        )
        conn = self._open_connection(config)
        try:
            sql = f"""
                SELECT name, type
                FROM {master_tbl}
                WHERE type IN ('table', 'view')
                  AND name NOT LIKE 'sqlite_%'
            """
            params: List[Any] = []
            if search and search.strip():
                sql += " AND LOWER(name) LIKE ?"
                params.append(f"%{search.strip().lower()}%")
            sql += " ORDER BY type ASC, name ASC"

            entries = conn.execute(sql, params).fetchall()
            # Avoid expensive full COUNT(*) if a database has a huge number of tables (> 150)
            include_exact_count = len(entries) <= 150
            result: List[Dict[str, Any]] = []
            for entry in entries:
                tbl_name = str(entry["name"])
                obj_type = str(entry["type"])
                row_count: Optional[int] = None
                if include_exact_count and obj_type == "table":
                    try:
                        q_schema = quote_identifier(target_schema, "sqlite")
                        q_tbl = quote_identifier(tbl_name, "sqlite")
                        cnt_row = conn.execute(
                            f"SELECT COUNT(*) AS c FROM (SELECT 1 FROM {q_schema}.{q_tbl} LIMIT 100001)"
                        ).fetchone()
                        row_count = int(cnt_row["c"]) if cnt_row else None
                    except sqlite3.Error:
                        row_count = None
                result.append(
                    {
                        "schema": target_schema,
                        "name": tbl_name,
                        "table_type": obj_type,
                        "row_count": row_count,
                    }
                )
            return result
        finally:
            conn.close()

    def inspect_table(
        self,
        config: ConnectionConfig,
        table_name: str,
        schema_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        target_schema = schema_name or "main"
        q_schema = quote_identifier(target_schema, "sqlite")
        q_tbl = quote_identifier(table_name, "sqlite")
        conn = self._open_connection(config)
        try:
            master_tbl = "sqlite_master" if target_schema == "main" else f"{q_schema}.sqlite_master"
            obj_row = conn.execute(
                f"SELECT name, type, sql FROM {master_tbl} WHERE name = ? AND type IN ('table', 'view')",
                (table_name,),
            ).fetchone()
            if obj_row is None:
                raise DatabaseIntegrationError(
                    f"Table or view '{table_name}' not found in schema '{target_schema}'.",
                    status_code=404,
                )

            # Foreign keys
            fk_rows = conn.execute(f"PRAGMA {q_schema}.foreign_key_list({q_tbl})").fetchall()
            foreign_keys = [
                {
                    "column": str(fk["from"]),
                    "referenced_schema": target_schema,
                    "referenced_table": str(fk["table"]),
                    "referenced_column": str(fk["to"]),
                    "on_update": str(fk["on_update"]),
                    "on_delete": str(fk["on_delete"]),
                }
                for fk in fk_rows
            ]
            fk_map = {fk["column"]: fk for fk in foreign_keys}

            # Columns
            col_rows = conn.execute(f"PRAGMA {q_schema}.table_xinfo({q_tbl})").fetchall()
            columns: List[Dict[str, Any]] = []
            primary_keys: List[str] = []
            for col in col_rows:
                # hidden == 1 indicates SQLite internal virtual column
                if int(col["hidden"] or 0) == 1:
                    continue
                col_name = str(col["name"])
                is_pk = int(col["pk"] or 0) > 0
                if is_pk:
                    primary_keys.append(col_name)
                fk_ref = fk_map.get(col_name)
                columns.append(
                    {
                        "name": col_name,
                        "data_type": str(col["type"] or "ANY"),
                        "nullable": not bool(col["notnull"]) and not is_pk,
                        "default_value": str(col["dflt_value"]) if col["dflt_value"] is not None else None,
                        "is_primary_key": is_pk,
                        "is_foreign_key": fk_ref is not None,
                        "references": (
                            f"{fk_ref['referenced_table']}.{fk_ref['referenced_column']}"
                            if fk_ref
                            else None
                        ),
                    }
                )

            # Indexes
            idx_list = conn.execute(f"PRAGMA {q_schema}.index_list({q_tbl})").fetchall()
            indexes: List[Dict[str, Any]] = []
            for idx in idx_list:
                idx_name = str(idx["name"])
                q_idx = quote_identifier(idx_name, "sqlite")
                idx_cols = conn.execute(f"PRAGMA {q_schema}.index_info({q_idx})").fetchall()
                indexes.append(
                    {
                        "name": idx_name,
                        "unique": bool(idx["unique"]),
                        "origin": str(idx["origin"]),
                        "columns": [str(ic["name"]) for ic in idx_cols if ic["name"] is not None],
                    }
                )

            # Constraints summary
            constraints: List[Dict[str, Any]] = []
            if primary_keys:
                constraints.append(
                    {"name": f"pk_{table_name}", "type": "PRIMARY KEY", "columns": primary_keys}
                )
            for fk in foreign_keys:
                constraints.append(
                    {
                        "name": f"fk_{table_name}_{fk['column']}",
                        "type": "FOREIGN KEY",
                        "columns": [fk["column"]],
                        "detail": f"REFERENCES {fk['referenced_table']}({fk['referenced_column']})",
                    }
                )
            for idx in indexes:
                if idx["unique"] and idx["origin"] != "pk":
                    constraints.append(
                        {"name": idx["name"], "type": "UNIQUE", "columns": idx["columns"]}
                    )

            row_count: Optional[int] = None
            if obj_row["type"] == "table":
                try:
                    cnt = conn.execute(
                        f"SELECT COUNT(*) AS c FROM (SELECT 1 FROM {q_schema}.{q_tbl} LIMIT 100001)"
                    ).fetchone()
                    row_count = int(cnt["c"]) if cnt else None
                except sqlite3.Error:
                    row_count = None

            return {
                "schema": target_schema,
                "name": str(obj_row["name"]),
                "table_type": str(obj_row["type"]),
                "row_count": row_count,
                "columns": columns,
                "primary_keys": primary_keys,
                "foreign_keys": foreign_keys,
                "indexes": indexes,
                "constraints": constraints,
                "ddl": obj_row["sql"],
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
        cancel_event = threading.Event()
        timed_out = False
        conn = self._open_connection(config, timeout_seconds=timeout)
        deadline = time.monotonic() + timeout

        def _progress() -> int:
            nonlocal timed_out
            if cancel_event.is_set():
                return 1
            if time.monotonic() > deadline:
                timed_out = True
                return 1
            return 0

        def _do_cancel() -> None:
            cancel_event.set()
            try:
                conn.interrupt()
            except Exception:
                pass

        conn.set_progress_handler(_progress, 2000)
        register_active_query(config.connection_id, _do_cancel)
        start = time.perf_counter()

        try:
            cursor = conn.cursor()
            if params:
                cursor.execute(sql, params)
            else:
                cursor.execute(sql)

            has_result_set = cursor.description is not None
            columns: List[Dict[str, Optional[str]]] = []
            serialized_rows: List[List[Any]] = []
            truncated = False

            if has_result_set:
                columns = [
                    {"name": str(desc[0]), "data_type": None} for desc in (cursor.description or [])
                ]
                fetched = cursor.fetchmany(row_cap + 1)
                if len(fetched) > row_cap:
                    truncated = True
                    fetched = fetched[:row_cap]
                for row in fetched:
                    serialized_rows.append([serialize_cell_value(v) for v in tuple(row)])
                affected_rows = None
            else:
                conn.commit()
                affected_rows = cursor.rowcount if cursor.rowcount >= 0 else 0

            duration_ms = (time.perf_counter() - start) * 1000.0
            return QueryExecutionOutput(
                columns=columns,
                rows=serialized_rows,
                row_count=len(serialized_rows),
                total_rows_fetched=len(serialized_rows),
                affected_rows=affected_rows,
                has_result_set=has_result_set,
                truncated=truncated,
                duration_ms=round(duration_ms, 2),
            )
        except sqlite3.OperationalError as exc:
            msg = str(exc)
            if timed_out:
                raise DatabaseIntegrationError(
                    f"Query exceeded timeout ({timeout:.1f}s) and was terminated.",
                    status_code=504,
                ) from exc
            if cancel_event.is_set() or "interrupted" in msg.lower():
                raise DatabaseIntegrationError("Query execution cancelled by user.", status_code=499) from exc
            raise DatabaseIntegrationError(redact_database_error(msg), status_code=400) from exc
        except sqlite3.Error as exc:
            raise DatabaseIntegrationError(
                redact_database_error(str(exc)),
                status_code=400,
            ) from exc
        finally:
            unregister_active_query(config.connection_id)
            try:
                conn.set_progress_handler(None, 0)
            except sqlite3.Error:
                pass
            conn.close()
