"""FastAPI routes for Phase 14 database backups, integrity checks, diagnostics, and release updates."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database.connection import get_db
from src.security.schemas import (
    BackupCreateRequest,
    BackupRestoreRequest,
    BackupRestoreResponse,
    BackupVerifyResponse,
    DatabaseIntegrityResponse,
    DiagnosticsResponse,
    SystemBackupSchema,
    UpdateStatusResponse,
)
from src.services import backup_service, diagnostics_service, update_service

router = APIRouter(prefix="/system", tags=["system-ops"])


@router.get("/backups", response_model=List[SystemBackupSchema])
def list_backups(db: Session = Depends(get_db)) -> List[SystemBackupSchema]:
    return backup_service.list_backups(db)


@router.post("/backups", response_model=SystemBackupSchema, status_code=201)
def create_backup(
    payload: BackupCreateRequest = BackupCreateRequest(),
    db: Session = Depends(get_db),
) -> SystemBackupSchema:
    return backup_service.create_backup(db, payload)


@router.get("/backups/{backup_id}/verify", response_model=BackupVerifyResponse)
def verify_backup(backup_id: int, db: Session = Depends(get_db)) -> BackupVerifyResponse:
    return backup_service.verify_backup(db, backup_id)


@router.post("/backups/{backup_id}/restore", response_model=BackupRestoreResponse)
def restore_backup(
    backup_id: int,
    payload: BackupRestoreRequest,
    db: Session = Depends(get_db),
) -> BackupRestoreResponse:
    return backup_service.restore_backup(db, backup_id, payload)


@router.get("/integrity", response_model=DatabaseIntegrityResponse)
def check_integrity(db: Session = Depends(get_db)) -> DatabaseIntegrityResponse:
    return backup_service.get_database_integrity(db)


@router.get("/diagnostics", response_model=DiagnosticsResponse)
def get_diagnostics(db: Session = Depends(get_db)) -> DiagnosticsResponse:
    return diagnostics_service.collect_diagnostics(db)


@router.get("/updates", response_model=UpdateStatusResponse)
def check_updates() -> UpdateStatusResponse:
    return update_service.check_for_updates()
