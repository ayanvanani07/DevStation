"""Tests for Phase 7 Database Management adapters, DPAPI vault, explorer, queries, history, saved queries, and security."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from sqlalchemy import select

from database.connection import get_session_factory
from src.integrations.databases import base as db_base
from src.integrations.databases.mysql_adapter import MySQLAdapter
from src.integrations.databases.postgresql_adapter import PostgreSQLAdapter
from src.models.api_workbench import ApiSecret
from src.models.database_manager import DatabaseConnection


def _create_sample_sqlite(db_path: Path) -> Path:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        conn.executescript(
            """
            PRAGMA foreign_keys = ON;
            CREATE TABLE departments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL
            );
            CREATE TABLE employees (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                department_id INTEGER NOT NULL REFERENCES departments(id) ON DELETE CASCADE,
                full_name TEXT NOT NULL,
                bio TEXT,
                avatar BLOB,
                hired_at TEXT DEFAULT '2026-01-01'
            );
            CREATE INDEX idx_employees_dept ON employees(department_id);
            CREATE VIEW employee_directory AS
                SELECT e.id, e.full_name, d.name AS department_name
                FROM employees e
                JOIN departments d ON d.id = e.department_id;

            INSERT INTO departments (code, name) VALUES ('ENG', 'Engineering'), ('OPS', 'Operations');
            INSERT INTO employees (department_id, full_name, bio, avatar) VALUES
                (1, 'Ada Lovelace', 'Analytical Engine pioneer', X'89504E470D0A1A0A'),
                (1, 'Grace Hopper', NULL, NULL),
                (2, 'Margaret Hamilton', 'Flight software lead', NULL),
                (2, 'Linus Torvalds', 'Kernel maintainer', NULL),
                (1, 'Alan Turing', 'Computability', NULL);
            """
        )
        conn.commit()
    finally:
        conn.close()
    return db_path


def test_drivers_endpoint_and_missing_driver_guidance(client, monkeypatch):
    drv_res = client.get("/api/v1/databases/drivers")
    assert drv_res.status_code == 200
    items = {d["database_type"]: d for d in drv_res.json()}
    assert items["sqlite"]["available"] is True
    assert items["postgresql"]["available"] is True
    assert items["mysql"]["available"] is True

    # Verify adapter reports clear install instructions when driver is absent
    monkeypatch.setattr("src.integrations.databases.postgresql_adapter._detect_pg_driver", lambda: (None, None))
    pg = PostgreSQLAdapter()
    ok, _, hint = pg.check_driver()
    assert ok is False
    assert "psycopg" in (hint or "").lower()

    monkeypatch.setattr("src.integrations.databases.mysql_adapter._detect_mysql_driver", lambda: (None, None))
    my = MySQLAdapter()
    ok_my, _, hint_my = my.check_driver()
    assert ok_my is False
    assert "pymysql" in (hint_my or "").lower()


def test_sqlite_path_validation_and_connection_lifecycle(client, tmp_path: Path):
    sample_db = _create_sample_sqlite(tmp_path / "workspace" / "sample.db")

    # Reject protected system paths, invalid extensions, and missing files
    bad_ext = client.post(
        "/api/v1/databases/connections/test",
        json={"database_type": "sqlite", "sqlite_file_path": str(tmp_path / "notes.txt")},
    )
    assert bad_ext.status_code == 400

    missing_file = client.post(
        "/api/v1/databases/connections/test",
        json={"database_type": "sqlite", "sqlite_file_path": str(tmp_path / "missing.db")},
    )
    assert missing_file.status_code == 400

    win_sys = client.post(
        "/api/v1/databases/connections/test",
        json={"database_type": "sqlite", "sqlite_file_path": "C:\\Windows\\System32\\evil.db"},
    )
    assert win_sys.status_code in {400, 403}

    # Test before save succeeds
    test_ok = client.post(
        "/api/v1/databases/connections/test",
        json={"database_type": "sqlite", "sqlite_file_path": str(sample_db)},
    )
    assert test_ok.status_code == 200
    assert test_ok.json()["success"] is True
    assert "SQLite" in test_ok.json()["server_version"]

    # Create connection
    create_res = client.post(
        "/api/v1/databases/connections",
        json={
            "name": "Local Sample SQLite",
            "database_type": "sqlite",
            "sqlite_file_path": str(sample_db),
        },
    )
    assert create_res.status_code == 201
    conn_id = create_res.json()["id"]

    # Duplicate name rejected
    dup_res = client.post(
        "/api/v1/databases/connections",
        json={
            "name": "Local Sample SQLite",
            "database_type": "sqlite",
            "sqlite_file_path": str(sample_db),
        },
    )
    assert dup_res.status_code == 409

    # Connect and disconnect
    con_res = client.post(f"/api/v1/databases/connections/{conn_id}/connect")
    assert con_res.status_code == 200
    assert con_res.json()["status"] == "connected"

    dis_res = client.post(f"/api/v1/databases/connections/{conn_id}/disconnect")
    assert dis_res.status_code == 200
    assert dis_res.json()["status"] == "disconnected"

    # Delete connection keeps physical SQLite file untouched
    del_res = client.delete(f"/api/v1/databases/connections/{conn_id}")
    assert del_res.status_code == 200
    assert sample_db.exists() is True


def test_credential_dpapi_vault_and_redaction(client):
    # Create PostgreSQL profile with secret password -> never returned in API or DB plaintext
    create_pg = client.post(
        "/api/v1/databases/connections",
        json={
            "name": "Dev Postgres",
            "database_type": "postgresql",
            "host": "127.0.0.1",
            "port": 59999,
            "database_name": "app_dev",
            "username": "dev_user",
            "password": "pg_SuperSecret_Password_42",
            "ssl_configuration": {"mode": "require"},
        },
    )
    assert create_pg.status_code == 201
    pg_data = create_pg.json()
    assert pg_data["has_password"] is True
    assert "pg_SuperSecret_Password_42" not in json.dumps(pg_data)

    # Confirm DB stores vault ref only and DPAPI secret exists
    with get_session_factory()() as db:
        row = db.get(DatabaseConnection, pg_data["id"])
        assert row is not None
        assert (row.credential_reference or "").startswith("vault:")
        assert db.scalar(select(ApiSecret)) is not None

    # Update name without resending password -> credential preserved
    upd_res = client.patch(
        f"/api/v1/databases/connections/{pg_data['id']}",
        json={"name": "Dev Postgres Renamed"},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["has_password"] is True

    # Failed connection error must redact password
    redacted = db_base.redact_database_error(
        "postgresql://dev_user:pg_SuperSecret_Password_42@127.0.0.1:59999/app_dev failed",
        secret="pg_SuperSecret_Password_42",
    )
    assert "pg_SuperSecret_Password_42" not in redacted
    assert "[REDACTED]" in redacted


def test_metadata_explorer_tables_columns_indexes_and_relationships(client, tmp_path: Path):
    sample_db = _create_sample_sqlite(tmp_path / "explorer.db")
    conn_id = client.post(
        "/api/v1/databases/connections",
        json={
            "name": "Explorer DB",
            "database_type": "sqlite",
            "sqlite_file_path": str(sample_db),
        },
    ).json()["id"]

    schemas = client.get(f"/api/v1/databases/connections/{conn_id}/schemas")
    assert schemas.status_code == 200
    main_schema = next(s for s in schemas.json() if s["name"] == "main")
    assert main_schema["table_count"] == 2
    assert main_schema["view_count"] == 1

    # Search tables
    filtered = client.get(
        f"/api/v1/databases/connections/{conn_id}/tables",
        params={"schema_name": "main", "search": "emp"},
    )
    assert filtered.status_code == 200
    names = [t["name"] for t in filtered.json()]
    assert "employees" in names
    assert "employee_directory" in names
    assert "departments" not in names

    # Inspect employees table
    detail = client.get(
        f"/api/v1/databases/connections/{conn_id}/tables/employees",
        params={"schema_name": "main"},
    )
    assert detail.status_code == 200
    body = detail.json()
    assert body["primary_keys"] == ["id"]
    assert body["row_count"] == 5
    assert any(fk["column"] == "department_id" and fk["referenced_table"] == "departments" for fk in body["foreign_keys"])
    assert any(idx["name"] == "idx_employees_dept" for idx in body["indexes"])
    assert any(c["name"] == "avatar" for c in body["columns"])

    cols_res = client.get(f"/api/v1/databases/connections/{conn_id}/tables/employees/columns")
    assert cols_res.status_code == 200
    assert len(cols_res.json()) == 6

    idx_res = client.get(f"/api/v1/databases/connections/{conn_id}/tables/employees/indexes")
    assert idx_res.status_code == 200
    assert len(idx_res.json()) >= 1


def test_query_execution_pagination_readonly_multi_stmt_and_confirmation(client, tmp_path: Path):
    sample_db = _create_sample_sqlite(tmp_path / "query.db")
    conn_id = client.post(
        "/api/v1/databases/connections",
        json={
            "name": "Query RW DB",
            "database_type": "sqlite",
            "sqlite_file_path": str(sample_db),
            "is_read_only": False,
        },
    ).json()["id"]

    # Paginated SELECT (5 rows total, page_size=2 -> 3 pages; checks NULL & binary formatting)
    p1 = client.post(
        f"/api/v1/databases/connections/{conn_id}/query",
        json={"query_text": "SELECT id, full_name, bio, avatar FROM employees ORDER BY id ASC", "page": 1, "page_size": 2},
    )
    assert p1.status_code == 200
    p1_data = p1.json()
    assert p1_data["total_rows"] == 5
    assert p1_data["total_pages"] == 3
    assert len(p1_data["rows"]) == 2
    assert "[BINARY 8 bytes:" in p1_data["rows"][0][3]
    assert p1_data["rows"][1][2] is None

    p3 = client.post(
        f"/api/v1/databases/connections/{conn_id}/query",
        json={"query_text": "SELECT id, full_name FROM employees ORDER BY id ASC", "page": 3, "page_size": 2},
    )
    assert p3.status_code == 200
    assert len(p3.json()["rows"]) == 1

    # Multi-statement query rejected
    multi = client.post(
        f"/api/v1/databases/connections/{conn_id}/query",
        json={"query_text": "SELECT 1; DROP TABLE employees;"},
    )
    assert multi.status_code == 400

    # Destructive statements require explicit confirmation (HTTP 409)
    for bad_sql in (
        "DELETE FROM employees WHERE id = 5",
        "DROP TABLE employees",
        "UPDATE employees SET bio = 'x'",
        "WITH gone AS (DELETE FROM employees WHERE id = 5 RETURNING id) SELECT * FROM gone",
    ):
        guard = client.post(
            f"/api/v1/databases/connections/{conn_id}/query",
            json={"query_text": bad_sql, "confirm_destructive": False},
        )
        assert guard.status_code == 409
        assert guard.json()["error"]["requires_confirmation"] is True

    # Confirm destructive DELETE succeeds
    del_ok = client.post(
        f"/api/v1/databases/connections/{conn_id}/query",
        json={"query_text": "DELETE FROM employees WHERE id = 5", "confirm_destructive": True},
    )
    assert del_ok.status_code == 200
    assert del_ok.json()["affected_rows"] == 1

    # Read-only connection blocks writes even when confirmed
    ro_id = client.post(
        "/api/v1/databases/connections",
        json={
            "name": "Query RO DB",
            "database_type": "sqlite",
            "sqlite_file_path": str(sample_db),
            "is_read_only": True,
        },
    ).json()["id"]
    ro_block = client.post(
        f"/api/v1/databases/connections/{ro_id}/query",
        json={"query_text": "DELETE FROM employees WHERE id = 4", "confirm_destructive": True},
    )
    assert ro_block.status_code == 403

    # History recorded & filterable
    hist_res = client.get(f"/api/v1/databases/connections/{conn_id}/history")
    assert hist_res.status_code == 200
    assert len(hist_res.json()) >= 3
    first_hist_id = hist_res.json()[0]["id"]
    assert client.delete(f"/api/v1/databases/history/{first_hist_id}").status_code == 200
    assert client.delete("/api/v1/databases/history", params={"connection_id": conn_id}).status_code == 200

    # Format SQL endpoint
    fmt_res = client.post(
        "/api/v1/databases/format-sql",
        json={"query_text": "select id, full_name from employees where id > 1 order by id desc limit 10"},
    )
    assert fmt_res.status_code == 200
    assert "\nFROM " in fmt_res.json()["formatted_sql"]


def test_saved_queries_crud(client, tmp_path: Path):
    sample_db = _create_sample_sqlite(tmp_path / "saved.db")
    conn_id = client.post(
        "/api/v1/databases/connections",
        json={
            "name": "Saved Query DB",
            "database_type": "sqlite",
            "sqlite_file_path": str(sample_db),
        },
    ).json()["id"]

    created = client.post(
        "/api/v1/databases/saved-queries",
        json={
            "name": "All Engineers",
            "description": "Fetch engineering team",
            "folder_name": "HR Reports",
            "connection_id": conn_id,
            "query_text": "SELECT * FROM employee_directory WHERE department_name = 'Engineering'",
        },
    )
    assert created.status_code == 201
    sq_id = created.json()["id"]

    listed = client.get("/api/v1/databases/saved-queries", params={"search": "Engineers"})
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.json()[0]["folder_name"] == "HR Reports"

    updated = client.patch(
        f"/api/v1/databases/saved-queries/{sq_id}",
        json={"name": "Engineering Roster", "folder_name": "Teams"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Engineering Roster"

    deleted = client.delete(f"/api/v1/databases/saved-queries/{sq_id}")
    assert deleted.status_code == 200
