"""FastAPI routes for Phase 4 Terminal Workspace."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from database.connection import get_db
from src.terminal import terminal_service
from src.terminal.schemas import (
    CommandPresetCreate,
    CommandPresetSchema,
    CommandPresetUpdate,
    ShellInfoSchema,
    TerminalCommandHistorySchema,
    TerminalExecuteCommandRequest,
    TerminalInputRequest,
    TerminalLayoutReorderRequest,
    TerminalProfileCreate,
    TerminalProfileSchema,
    TerminalProfileUpdate,
    TerminalResizeRequest,
    TerminalSessionCreate,
    TerminalSessionSchema,
    TerminalSessionUpdate,
    TerminalWorkspaceSnapshot,
)
from src.terminal.shell_detector import detect_available_shells

router = APIRouter(prefix="/terminal", tags=["terminal"])


@router.get("", response_model=TerminalWorkspaceSnapshot)
def get_terminal_workspace(db: Session = Depends(get_db)) -> TerminalWorkspaceSnapshot:
    return terminal_service.get_workspace_snapshot(db)


@router.get("/shells", response_model=List[ShellInfoSchema])
def list_shells() -> List[ShellInfoSchema]:
    return detect_available_shells()


@router.get("/sessions", response_model=List[TerminalSessionSchema])
def list_sessions(
    include_closed: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> List[TerminalSessionSchema]:
    return terminal_service.list_terminal_sessions(db, include_closed=include_closed)


@router.post("/sessions", response_model=TerminalSessionSchema, status_code=201)
def create_session(
    payload: TerminalSessionCreate,
    db: Session = Depends(get_db),
) -> TerminalSessionSchema:
    return terminal_service.create_terminal_session(db, payload)


@router.post("/sessions/reorder", response_model=List[TerminalSessionSchema])
def reorder_sessions(
    payload: TerminalLayoutReorderRequest,
    db: Session = Depends(get_db),
) -> List[TerminalSessionSchema]:
    return terminal_service.reorder_terminal_layout(db, payload)


@router.get("/sessions/{session_uid}", response_model=TerminalSessionSchema)
def get_session(session_uid: str, db: Session = Depends(get_db)) -> TerminalSessionSchema:
    return terminal_service.get_terminal_session(db, session_uid)


@router.patch("/sessions/{session_uid}", response_model=TerminalSessionSchema)
def update_session(
    session_uid: str,
    payload: TerminalSessionUpdate,
    db: Session = Depends(get_db),
) -> TerminalSessionSchema:
    return terminal_service.update_terminal_session(db, session_uid, payload)


@router.post("/sessions/{session_uid}/resize", response_model=TerminalSessionSchema)
def resize_session(
    session_uid: str,
    payload: TerminalResizeRequest,
    db: Session = Depends(get_db),
) -> TerminalSessionSchema:
    return terminal_service.resize_terminal_session(db, session_uid, payload.cols, payload.rows)


@router.post("/sessions/{session_uid}/input")
def send_input(
    session_uid: str,
    payload: TerminalInputRequest,
    db: Session = Depends(get_db),
) -> dict:
    terminal_service.send_terminal_input(db, session_uid, payload.data)
    return {"session_uid": session_uid, "accepted": True}


@router.post("/sessions/{session_uid}/execute", response_model=TerminalCommandHistorySchema)
def execute_command(
    session_uid: str,
    payload: TerminalExecuteCommandRequest,
    db: Session = Depends(get_db),
) -> TerminalCommandHistorySchema:
    return terminal_service.execute_terminal_command(
        db, session_uid, payload.command, append_newline=payload.append_newline
    )


@router.post("/sessions/{session_uid}/interrupt")
def interrupt_session(session_uid: str, db: Session = Depends(get_db)) -> dict:
    return terminal_service.interrupt_terminal_session(db, session_uid)


@router.delete("/sessions/{session_uid}", response_model=TerminalSessionSchema)
def close_session(session_uid: str, db: Session = Depends(get_db)) -> TerminalSessionSchema:
    return terminal_service.close_terminal_session(db, session_uid)


@router.get("/history", response_model=List[TerminalCommandHistorySchema])
def list_history(
    search: Optional[str] = Query(default=None),
    project_id: Optional[int] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> List[TerminalCommandHistorySchema]:
    return terminal_service.list_command_history(db, search=search, project_id=project_id, limit=limit)


@router.delete("/history")
def clear_history(
    project_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    return terminal_service.clear_command_history(db, project_id=project_id)


@router.get("/profiles", response_model=List[TerminalProfileSchema])
def list_profiles(db: Session = Depends(get_db)) -> List[TerminalProfileSchema]:
    return terminal_service.list_terminal_profiles(db)


@router.post("/profiles", response_model=TerminalProfileSchema, status_code=201)
def create_profile(
    payload: TerminalProfileCreate,
    db: Session = Depends(get_db),
) -> TerminalProfileSchema:
    return terminal_service.create_terminal_profile(db, payload)


@router.patch("/profiles/{profile_id}", response_model=TerminalProfileSchema)
def update_profile(
    profile_id: int,
    payload: TerminalProfileUpdate,
    db: Session = Depends(get_db),
) -> TerminalProfileSchema:
    return terminal_service.update_terminal_profile(db, profile_id, payload)


@router.delete("/profiles/{profile_id}")
def delete_profile(profile_id: int, db: Session = Depends(get_db)) -> dict:
    return terminal_service.delete_terminal_profile(db, profile_id)


@router.get("/presets", response_model=List[CommandPresetSchema])
def list_presets(
    technology: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[CommandPresetSchema]:
    return terminal_service.list_command_presets(db, technology=technology)


@router.post("/presets", response_model=CommandPresetSchema, status_code=201)
def create_preset(
    payload: CommandPresetCreate,
    db: Session = Depends(get_db),
) -> CommandPresetSchema:
    return terminal_service.create_command_preset(db, payload)


@router.patch("/presets/{preset_id}", response_model=CommandPresetSchema)
def update_preset(
    preset_id: int,
    payload: CommandPresetUpdate,
    db: Session = Depends(get_db),
) -> CommandPresetSchema:
    return terminal_service.update_command_preset(db, preset_id, payload)


@router.delete("/presets/{preset_id}")
def delete_preset(preset_id: int, db: Session = Depends(get_db)) -> dict:
    return terminal_service.delete_command_preset(db, preset_id)
