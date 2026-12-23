"""SQLite database integrity verification, online backups, and safe confirmed recovery."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy import desc, select, text
from sqlalchemy.orm import Session

from config import settings
from database.connection import get_engine, init_database
from src.models.monitoring import ActivityEvent
from src.models.security import SystemBackupRecord
from src.security.schemas import (
    BackupCreateRequest,
    BackupRestoreRequest,
    BackupRestoreResponse,
    BackupVerifyResponse,
    DatabaseIntegrityResponse,
    SystemBackupSchema,
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _sqlite_integrity_check(path: Path) -> str:
    conn = sqlite3.connect(str(path))
    try:
        rows = conn.execute("PRAGMA integrity_check;").fetchall()
        result = "; ".join(str(r[0]) for r in rows) if rows else "unknown"
        return result
    finally:
        conn.close()


def _get_alembic_version(db: Session) -> str:
    try:
        row = db.execute(text("SELECT version_num FROM alembic_version LIMIT 1")).fetchone()
        if row and row[0]:
            return str(row[0])
    except Exception:
        pass
    return settings.schema_version


def _record_to_schema(row: SystemBackupRecord) -> SystemBackupSchema:
    return SystemBackupSchema(
        id=row.id,
        filename=row.filename,
        file_path=row.file_path,
        sha256=row.sha256,
        size_bytes=row.size_bytes,
        schema_version=row.schema_version,
        app_version=row.app_version,
        integrity_status=row.integrity_status,
        notes=row.notes,
        created_at=row.created_at,
    )


def get_database_integrity(db: Session) -> DatabaseIntegrityResponse:
    db_path = settings.resolved_db_path
    if not db_path.exists():
        raise HTTPException(status_code=404, detail="Database file not found on disk.")
    integrity = _sqlite_integrity_check(db_path)
    return DatabaseIntegrityResponse(
        ok=(integrity.lower() == "ok"),
        integrity_check=integrity,
        database_path=str(db_path),
        schema_version=_get_alembic_version(db),
        size_bytes=db_path.stat().st_size,
    )


def create_backup(db: Session, payload: BackupCreateRequest, *, prefix: str = "devstation-backup") -> SystemBackupSchema:
    """Create an online WAL-safe SQLite snapshot with SHA-256 verification and metadata sidecar."""
    settings.ensure_directories()
    db_path = settings.resolved_db_path
    if not db_path.exists():
        raise HTTPException(status_code=404, detail="Active database file does not exist.")

    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y%m%d-%H%M%S-%f")[:22]
    filename = f"{prefix}-{stamp}.db"
    dest_path = (settings.resolved_backups_dir / filename).resolve()

    src_conn = sqlite3.connect(str(db_path))
    dst_conn = sqlite3.connect(str(dest_path))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    integrity = _sqlite_integrity_check(dest_path)
    digest = _sha256_file(dest_path)
    size_bytes = dest_path.stat().st_size
    schema_ver = _get_alembic_version(db)

    sidecar = {
        "filename": filename,
        "sha256": digest,
        "size_bytes": size_bytes,
        "schema_version": schema_ver,
        "app_version": settings.app_version,
        "integrity_status": integrity,
        "created_at": now.isoformat(),
        "notes": payload.notes,
    }
    dest_path.with_suffix(".meta.json").write_text(json.dumps(sidecar, indent=2), encoding="utf-8")

    row = SystemBackupRecord(
        filename=filename,
        file_path=str(dest_path),
        sha256=digest,
        size_bytes=size_bytes,
        schema_version=schema_ver,
        app_version=settings.app_version,
        integrity_status=integrity,
        notes=payload.notes,
        created_at=now,
    )
    db.add(row)
    db.add(
        ActivityEvent(
            source_module="system",
            event_type="system.backup.created",
            severity="info",
            title=f"Created database backup: {filename}",
            message=f"Verified backup ({size_bytes} bytes, schema {schema_ver}, integrity: {integrity}).",
            entity_type="backup",
            entity_id=filename,
            status="verified" if integrity.lower() == "ok" else "warning",
        )
    )
    db.commit()
    db.refresh(row)

    if prefix in {"pre-restore-safety", "pre-migration"}:
        _prune_auto_safety_backups(db, prefix=prefix)

    return _record_to_schema(row)


def _prune_auto_safety_backups(db: Session, *, prefix: str) -> None:
    """Keep bounded history of automatic safety/migration snapshots."""
    max_keep = max(3, int(settings.backup_retention_count))
    rows = (
        db.execute(
            select(SystemBackupRecord)
            .where(SystemBackupRecord.filename.like(f"{prefix}-%"))
            .order_by(desc(SystemBackupRecord.created_at), desc(SystemBackupRecord.id))
        )
        .scalars()
        .all()
    )
    for stale in rows[max_keep:]:
        path = Path(stale.file_path)
        path.unlink(missing_ok=True)
        path.with_suffix(".meta.json").unlink(missing_ok=True)
        db.delete(stale)
    if len(rows) > max_keep:
        db.commit()


def list_backups(db: Session) -> List[SystemBackupSchema]:
    rows = db.execute(select(SystemBackupRecord).order_by(desc(SystemBackupRecord.created_at))).scalars().all()
    return [_record_to_schema(r) for r in rows]


def verify_backup(db: Session, backup_id: int) -> BackupVerifyResponse:
    row = db.get(SystemBackupRecord, backup_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Backup record not found.")

    backup_path = Path(row.file_path).resolve()
    if backup_path.parent != settings.resolved_backups_dir.resolve() or not backup_path.exists():
        raise HTTPException(status_code=404, detail=f"Backup file '{row.filename}' missing from backups directory.")

    live_hash = _sha256_file(backup_path)
    sha_match = (live_hash == row.sha256)
    integrity = _sqlite_integrity_check(backup_path)
    ok = sha_match and integrity.lower() == "ok"

    msg = (
        "Backup SHA-256 and SQLite integrity_check both passed."
        if ok
        else f"Verification failed (sha256_match={sha_match}, integrity={integrity})."
    )
    return BackupVerifyResponse(
        filename=row.filename,
        valid=ok,
        sha256_match=sha_match,
        integrity_check=integrity,
        message=msg,
    )


def restore_backup(
    db: Session, backup_id: int, payload: BackupRestoreRequest
) -> BackupRestoreResponse:
    """Safely verify target backup, create automatic safety recovery backup, and restore SQLite DB."""
    if not payload.confirm_restore:
        raise HTTPException(
            status_code=409,
            detail="Explicit confirmation (confirm_restore=true) is required before replacing active database state.",
        )

    verification = verify_backup(db, backup_id)
    if not verification.valid:
        raise HTTPException(status_code=422, detail=f"Cannot restore corrupted/tampered backup: {verification.message}")

    target_row = db.get(SystemBackupRecord, backup_id)
    assert target_row is not None
    backup_path = Path(target_row.file_path).resolve()
    target_filename = target_row.filename
    target_schema = target_row.schema_version

    # Create pre-restore safety backup before touching active DB
    safety = create_backup(
        db,
        BackupCreateRequest(notes=f"Automatic pre-restore safety snapshot before restoring {target_filename}"),
        prefix="pre-restore-safety",
    )

    db.close()
    get_engine().dispose()

    active_path = settings.resolved_db_path
    src_conn = sqlite3.connect(str(backup_path))
    dst_conn = sqlite3.connect(str(active_path))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    # Re-run safe forward migrations in case restored backup came from an earlier schema revision
    init_database(settings.database_url)

    return BackupRestoreResponse(
        restored_from=target_filename,
        recovery_backup_filename=safety.filename,
        schema_version=target_schema,
        message=f"Restored database cleanly from '{target_filename}'. Pre-restore snapshot saved as '{safety.filename}'.",
    )
