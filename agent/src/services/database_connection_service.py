"""Service layer for Phase 7 database connection lifecycle, validation, DPAPI credentials, and testing."""

from __future__ import annotations

import logging
import threading
from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy import asc, desc, select
from sqlalchemy.orm import Session

from src.integrations.databases.base import (
    SUPPORTED_DB_TYPES,
    ConnectionConfig,
    DatabaseIntegrationError,
    redact_database_error,
    validate_sqlite_path,
)
from src.integrations.databases.registry import get_database_adapter, list_driver_statuses
from src.models.database_manager import DatabaseConnection
from src.schema.database_schema import (
    DatabaseConnectionCreateRequest,
    DatabaseConnectionSchema,
    DatabaseConnectionTestRequest,
    DatabaseConnectionTestResponse,
    DatabaseConnectionUpdateRequest,
    DriverStatusSchema,
)
from src.utils.secret_vault import delete_secret, resolve_secret, store_secret

logger = logging.getLogger("devstation.databases")

_STATE_LOCK = threading.Lock()
_CONNECTION_STATES: Dict[int, Dict[str, Optional[str]]] = {}


def _get_live_state(connection_id: int) -> Dict[str, Optional[str]]:
    with _STATE_LOCK:
        return dict(
            _CONNECTION_STATES.get(
                connection_id,
                {"status": "disconnected", "server_version": None, "last_error": None},
            )
        )


def _set_live_state(
    connection_id: int,
    *,
    status: str,
    server_version: Optional[str] = None,
    last_error: Optional[str] = None,
) -> None:
    with _STATE_LOCK:
        _CONNECTION_STATES[connection_id] = {
            "status": status,
            "server_version": server_version,
            "last_error": last_error,
        }


def clear_live_state(connection_id: int) -> None:
    with _STATE_LOCK:
        _CONNECTION_STATES.pop(connection_id, None)


def _to_schema(row: DatabaseConnection) -> DatabaseConnectionSchema:
    live = _get_live_state(row.id)
    return DatabaseConnectionSchema(
        id=row.id,
        name=row.name,
        database_type=row.database_type,
        host=row.host,
        port=row.port,
        database_name=row.database_name,
        username=row.username,
        sqlite_file_path=row.sqlite_file_path,
        has_password=bool(row.credential_reference),
        ssl_configuration=row.ssl_configuration or {},
        is_read_only=bool(row.is_read_only),
        status=live["status"] or "disconnected",
        server_version=live["server_version"],
        last_error=live["last_error"],
        last_connected_at=row.last_connected_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def get_connection_row_or_404(db: Session, connection_id: int) -> DatabaseConnection:
    row = db.get(DatabaseConnection, connection_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Database connection {connection_id} not found.")
    return row


def build_connection_config(db: Session, row: DatabaseConnection) -> ConnectionConfig:
    """Resolve encrypted DPAPI password only when establishing an adapter connection."""
    password: Optional[str] = None
    if row.credential_reference:
        password = resolve_secret(db, row.credential_reference)

    return ConnectionConfig(
        connection_id=row.id,
        name=row.name,
        database_type=row.database_type,
        host=row.host,
        port=row.port,
        database_name=row.database_name,
        username=row.username,
        password=password,
        sqlite_file_path=row.sqlite_file_path,
        ssl_configuration=row.ssl_configuration or {},
        is_read_only=bool(row.is_read_only),
    )


def _validate_connection_fields(
    *,
    database_type: str,
    host: Optional[str],
    port: Optional[int],
    database_name: Optional[str],
    sqlite_file_path: Optional[str],
) -> tuple[str, Optional[int]]:
    db_type = (database_type or "").strip().lower()
    if db_type not in SUPPORTED_DB_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported database type '{database_type}'. Supported types: sqlite, postgresql, mysql.",
        )

    if db_type == "sqlite":
        try:
            resolved = validate_sqlite_path(sqlite_file_path or "", require_existing=True)
        except DatabaseIntegrationError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
        return db_type, None if port is None else port  # resolved verified

    if not (host or "").strip():
        raise HTTPException(status_code=400, detail=f"Host is required for {db_type} connections.")
    if not (database_name or "").strip():
        raise HTTPException(
            status_code=400, detail=f"Database name is required for {db_type} connections."
        )

    default_port = 5432 if db_type == "postgresql" else 3306
    return db_type, (port or default_port)


def get_driver_statuses() -> List[DriverStatusSchema]:
    return [DriverStatusSchema(**item) for item in list_driver_statuses()]


def list_connections(
    db: Session,
    *,
    database_type: Optional[str] = None,
    search: Optional[str] = None,
) -> List[DatabaseConnectionSchema]:
    stmt = select(DatabaseConnection).order_by(
        desc(DatabaseConnection.last_connected_at),
        asc(DatabaseConnection.name),
    )
    if database_type and database_type.strip().lower() in SUPPORTED_DB_TYPES:
        stmt = stmt.where(DatabaseConnection.database_type == database_type.strip().lower())

    rows = db.scalars(stmt).all()
    if search and search.strip():
        q = search.strip().lower()
        rows = [
            r
            for r in rows
            if q in (r.name or "").lower()
            or q in (r.database_name or "").lower()
            or q in (r.host or "").lower()
            or q in (r.sqlite_file_path or "").lower()
        ]
    return [_to_schema(r) for r in rows]


def get_connection(db: Session, connection_id: int) -> DatabaseConnectionSchema:
    return _to_schema(get_connection_row_or_404(db, connection_id))


def create_connection(
    db: Session, payload: DatabaseConnectionCreateRequest
) -> DatabaseConnectionSchema:
    existing = db.scalar(
        select(DatabaseConnection).where(DatabaseConnection.name == payload.name.strip())
    )
    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail=f"A connection named '{payload.name.strip()}' already exists.",
        )

    db_type, resolved_port = _validate_connection_fields(
        database_type=payload.database_type,
        host=payload.host,
        port=payload.port,
        database_name=payload.database_name,
        sqlite_file_path=payload.sqlite_file_path,
    )

    sqlite_path_str: Optional[str] = None
    db_name = (payload.database_name or "").strip() or None
    if db_type == "sqlite":
        resolved = validate_sqlite_path(payload.sqlite_file_path or "", require_existing=True)
        sqlite_path_str = str(resolved)
        db_name = resolved.name

    cred_ref: Optional[str] = None
    if payload.password:
        cred_ref = store_secret(db, payload.password)

    row = DatabaseConnection(
        name=payload.name.strip(),
        database_type=db_type,
        host=(payload.host or "").strip() or None if db_type != "sqlite" else None,
        port=resolved_port if db_type != "sqlite" else None,
        database_name=db_name,
        username=(payload.username or "").strip() or None if db_type != "sqlite" else None,
        sqlite_file_path=sqlite_path_str,
        credential_reference=cred_ref,
        ssl_configuration=payload.ssl_configuration.model_dump() if db_type != "sqlite" else {},
        is_read_only=bool(payload.is_read_only),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    logger.info("Created %s database connection id=%s name=%s", db_type, row.id, row.name)
    return _to_schema(row)


def update_connection(
    db: Session, connection_id: int, payload: DatabaseConnectionUpdateRequest
) -> DatabaseConnectionSchema:
    row = get_connection_row_or_404(db, connection_id)

    if payload.name is not None and payload.name.strip() != row.name:
        dup = db.scalar(
            select(DatabaseConnection).where(
                DatabaseConnection.name == payload.name.strip(),
                DatabaseConnection.id != connection_id,
            )
        )
        if dup is not None:
            raise HTTPException(
                status_code=409,
                detail=f"A connection named '{payload.name.strip()}' already exists.",
            )
        row.name = payload.name.strip()

    target_type = (payload.database_type or row.database_type).strip().lower()
    target_host = payload.host if payload.host is not None else row.host
    target_port = payload.port if payload.port is not None else row.port
    target_db_name = payload.database_name if payload.database_name is not None else row.database_name
    target_sqlite = (
        payload.sqlite_file_path if payload.sqlite_file_path is not None else row.sqlite_file_path
    )

    db_type, resolved_port = _validate_connection_fields(
        database_type=target_type,
        host=target_host,
        port=target_port,
        database_name=target_db_name,
        sqlite_file_path=target_sqlite,
    )

    row.database_type = db_type
    if db_type == "sqlite":
        resolved = validate_sqlite_path(target_sqlite or "", require_existing=True)
        row.sqlite_file_path = str(resolved)
        row.database_name = resolved.name
        row.host = None
        row.port = None
        row.username = None
        row.ssl_configuration = {}
    else:
        row.host = (target_host or "").strip() or None
        row.port = resolved_port
        row.database_name = (target_db_name or "").strip() or None
        if payload.username is not None:
            row.username = payload.username.strip() or None
        row.sqlite_file_path = None
        if payload.ssl_configuration is not None:
            row.ssl_configuration = payload.ssl_configuration.model_dump()

    if payload.is_read_only is not None:
        row.is_read_only = bool(payload.is_read_only)

    # Preserve stored credential unless explicitly cleared or replaced.
    if payload.clear_password:
        if row.credential_reference:
            delete_secret(db, row.credential_reference)
        row.credential_reference = None
    elif payload.password:
        row.credential_reference = store_secret(
            db, payload.password, existing_ref=row.credential_reference
        )

    db.commit()
    db.refresh(row)
    clear_live_state(row.id)
    logger.info("Updated database connection id=%s", row.id)
    return _to_schema(row)


def delete_connection(db: Session, connection_id: int) -> dict:
    row = get_connection_row_or_404(db, connection_id)
    if row.credential_reference:
        delete_secret(db, row.credential_reference)
    name = row.name
    db.delete(row)
    db.commit()
    clear_live_state(connection_id)
    logger.info("Deleted database connection id=%s name=%s", connection_id, name)
    return {"deleted": True, "id": connection_id, "name": name}


def test_connection_payload(
    db: Session, payload: DatabaseConnectionTestRequest
) -> DatabaseConnectionTestResponse:
    db_type, resolved_port = _validate_connection_fields(
        database_type=payload.database_type,
        host=payload.host,
        port=payload.port,
        database_name=payload.database_name,
        sqlite_file_path=payload.sqlite_file_path,
    )

    password = payload.password
    if not password and payload.connection_id is not None:
        existing = get_connection_row_or_404(db, payload.connection_id)
        if existing.credential_reference:
            password = resolve_secret(db, existing.credential_reference)

    cfg = ConnectionConfig(
        connection_id=payload.connection_id,
        name="Connection Test",
        database_type=db_type,
        host=(payload.host or "").strip() or None if db_type != "sqlite" else None,
        port=resolved_port if db_type != "sqlite" else None,
        database_name=(payload.database_name or "").strip() or None,
        username=(payload.username or "").strip() or None,
        password=password,
        sqlite_file_path=(
            str(validate_sqlite_path(payload.sqlite_file_path or "", require_existing=True))
            if db_type == "sqlite"
            else None
        ),
        ssl_configuration=payload.ssl_configuration.model_dump() if db_type != "sqlite" else {},
        is_read_only=bool(payload.is_read_only),
    )
    adapter = get_database_adapter(db_type)
    try:
        res = adapter.test_connection(cfg, timeout_seconds=10.0)
        return DatabaseConnectionTestResponse(
            success=True,
            database_type=db_type,
            server_version=res.get("server_version"),
            latency_ms=res.get("latency_ms"),
            read_only=bool(res.get("read_only")),
            message="Connection verified successfully.",
        )
    except DatabaseIntegrationError as exc:
        return DatabaseConnectionTestResponse(
            success=False,
            database_type=db_type,
            read_only=bool(cfg.is_read_only),
            message=redact_database_error(exc.message, password),
            driver_install_hint=exc.driver_install_hint,
        )


def connect_connection(db: Session, connection_id: int) -> DatabaseConnectionSchema:
    row = get_connection_row_or_404(db, connection_id)
    cfg = build_connection_config(db, row)
    adapter = get_database_adapter(row.database_type)
    try:
        res = adapter.test_connection(cfg, timeout_seconds=10.0)
    except DatabaseIntegrationError as exc:
        safe_err = redact_database_error(exc.message, cfg.password)
        _set_live_state(row.id, status="error", server_version=None, last_error=safe_err)
        raise HTTPException(status_code=exc.status_code, detail=safe_err) from exc

    row.last_connected_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)
    _set_live_state(
        row.id,
        status="connected",
        server_version=res.get("server_version"),
        last_error=None,
    )
    logger.info("Connected to database id=%s type=%s", row.id, row.database_type)
    return _to_schema(row)


def disconnect_connection(db: Session, connection_id: int) -> DatabaseConnectionSchema:
    row = get_connection_row_or_404(db, connection_id)
    _set_live_state(row.id, status="disconnected", server_version=None, last_error=None)
    logger.info("Disconnected database id=%s", row.id)
    return _to_schema(row)
