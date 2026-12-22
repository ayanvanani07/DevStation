"""Terminal Workspace business service: sessions, profiles, redacted history, and presets."""

from __future__ import annotations

import logging
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import psutil
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from database.connection import get_session_factory
from src.core.ws_events import ws_event_hub
from src.models.project import Project
from src.models.terminal_server import (
    CommandPreset,
    TerminalCommandHistory,
    TerminalProfile,
    TerminalSession,
)
from src.monitoring.event_registry import record_activity_event
from src.terminal.pty_session import HAS_WINPTY, LiveTerminalSession, pty_session_registry
from src.terminal.schemas import (
    CommandPresetCreate,
    CommandPresetSchema,
    CommandPresetUpdate,
    TerminalCommandHistorySchema,
    TerminalLayoutReorderRequest,
    TerminalProfileCreate,
    TerminalProfileSchema,
    TerminalProfileUpdate,
    TerminalSessionCreate,
    TerminalSessionSchema,
    TerminalSessionUpdate,
    TerminalWorkspaceSnapshot,
)
from src.terminal.shell_detector import build_shell_command, detect_available_shells, get_shell_map
from src.utils.path_security import PathValidationError, validate_project_directory

logger = logging.getLogger("devstation.terminal.service")

_SECRET_FLAG_PATTERNS = [
    re.compile(
        r"(--?(?:password|pass|pwd|token|secret|api[-_]?key|auth|bearer)\s*[=\s]+)(\"[^\"]*\"|'[^']*'|\S+)",
        re.IGNORECASE,
    ),
    re.compile(r"((?:PASSWORD|SECRET|TOKEN|API_KEY|ACCESS_KEY|AUTH_TOKEN)\s*=\s*)(\"[^\"]*\"|'[^']*'|\S+)", re.IGNORECASE),
    re.compile(r"(Bearer\s+)([A-Za-z0-9\-._~+/]+=*)", re.IGNORECASE),
    re.compile(r"(https?://[^:\s/@]+:)([^@\s/]+)(@)", re.IGNORECASE),
]

BUILTIN_PRESETS = [
    {
        "name": "Vite Frontend Dev Server",
        "category": "server",
        "technology": "nodejs",
        "command": "npm run dev",
        "description": "Start a Vite or modern Node.js frontend development server.",
    },
    {
        "name": "Install Node Dependencies",
        "category": "dependencies",
        "technology": "nodejs",
        "command": "npm install",
        "description": "Install dependencies defined in package.json.",
    },
    {
        "name": "Vitest Suite",
        "category": "testing",
        "technology": "nodejs",
        "command": "npm run test",
        "description": "Execute frontend unit and component tests.",
    },
    {
        "name": "ESLint Check",
        "category": "quality",
        "technology": "nodejs",
        "command": "npm run lint",
        "description": "Run static lint checks on frontend files.",
    },
    {
        "name": "Production Frontend Build",
        "category": "build",
        "technology": "nodejs",
        "command": "npm run build",
        "description": "Compile production static bundle.",
    },
    {
        "name": "FastAPI Uvicorn Reload",
        "category": "server",
        "technology": "python",
        "command": "python -m uvicorn main:app --reload",
        "description": "Launch FastAPI backend with auto-reload.",
    },
    {
        "name": "Pytest Suite",
        "category": "testing",
        "technology": "python",
        "command": "pytest -q",
        "description": "Execute Python backend test suite.",
    },
    {
        "name": "Git Status",
        "category": "git",
        "technology": "any",
        "command": "git status",
        "description": "Inspect modified, staged, and untracked files.",
    },
    {
        "name": "Docker Compose Up",
        "category": "containers",
        "technology": "docker",
        "command": "docker compose up -d",
        "description": "Start configured Docker Compose services in detached mode.",
    },
]


def redact_terminal_command(command: str) -> str:
    """Redact credentials, flags, env secrets, and embedded URL passwords."""
    cleaned = str(command or "").strip()
    for idx, pattern in enumerate(_SECRET_FLAG_PATTERNS):
        if idx == 3:
            cleaned = pattern.sub(r"\1[REDACTED]\3", cleaned)
        else:
            cleaned = pattern.sub(r"\1[REDACTED]", cleaned)
    return cleaned[:4000]


def ensure_builtin_presets(db: Session) -> None:
    existing = {
        row.name: row
        for row in db.execute(select(CommandPreset)).scalars().all()
    }
    added = False
    for preset in BUILTIN_PRESETS:
        if preset["name"] not in existing:
            db.add(CommandPreset(**preset, is_builtin=True))
            added = True
    if added:
        db.commit()


def _resolve_safe_working_dir(db: Session, requested_dir: Optional[str], project_id: Optional[int]) -> str:
    candidate = (requested_dir or "").strip()
    if project_id is not None and not candidate:
        project = db.get(Project, project_id)
        if project is None:
            raise HTTPException(status_code=404, detail="Referenced project was not found.")
        candidate = project.path
    if not candidate:
        candidate = str(Path.home())
    if Path(candidate).resolve() == Path.home().resolve():
        return str(Path.home().resolve())
    try:
        resolved, _ = validate_project_directory(candidate)
        return str(resolved)
    except PathValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _session_to_schema(row: TerminalSession, include_output: bool = False) -> TerminalSessionSchema:
    live = pty_session_registry.get(row.session_uid)
    live_running = bool(live and live.is_alive())
    output_text = live.recent_output() if (include_output and live is not None) else None
    return TerminalSessionSchema(
        id=row.id,
        session_uid=row.session_uid,
        name=row.name,
        shell_type=row.shell_type,
        shell_path=row.shell_path,
        working_directory=row.working_directory,
        project_id=row.project_id,
        profile_id=row.profile_id,
        pty_backend=row.pty_backend,
        conpty_supported=row.pty_backend == "conpty",
        pid=row.pid,
        status=row.status,
        exit_code=row.exit_code,
        cols=row.cols,
        rows=row.rows,
        split_group=row.split_group,
        sort_order=row.sort_order,
        started_at=row.started_at,
        ended_at=row.ended_at,
        live=live_running,
        recent_output=output_text,
    )


def _profile_to_schema(row: TerminalProfile) -> TerminalProfileSchema:
    return TerminalProfileSchema(
        id=row.id,
        name=row.name,
        shell_type=row.shell_type,
        starting_directory=row.starting_directory,
        env_vars=dict(row.env_vars or {}),
        startup_command=row.startup_command,
        startup_approved=row.startup_approved,
        font_size=row.font_size,
        font_family=row.font_family,
        theme_mode=row.theme_mode,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _preset_to_schema(row: CommandPreset) -> CommandPresetSchema:
    return CommandPresetSchema(
        id=row.id,
        name=row.name,
        category=row.category,
        technology=row.technology,
        command=row.command,
        description=row.description,
        is_builtin=row.is_builtin,
        created_at=row.created_at,
    )


def reconcile_terminal_sessions(db: Session) -> int:
    """Mark leftover DB running terminal sessions as exited if OS process is gone."""
    rows = (
        db.execute(select(TerminalSession).where(TerminalSession.status.in_(["starting", "running"])))
        .scalars()
        .all()
    )
    updated = 0
    now_dt = datetime.now(timezone.utc)
    for row in rows:
        live = pty_session_registry.get(row.session_uid)
        if live and live.is_alive():
            continue
        if row.pid and psutil.pid_exists(row.pid):
            continue
        row.status = "exited"
        row.ended_at = row.ended_at or now_dt
        updated += 1
    if updated:
        db.commit()
    return updated


def _persist_session_exit(session_uid: str, exit_code: int) -> None:
    try:
        SessionLocal = get_session_factory()
        with SessionLocal() as db:
            row = db.execute(
                select(TerminalSession).where(TerminalSession.session_uid == session_uid)
            ).scalar_one_or_none()
            if row is not None and row.status != "closed":
                row.status = "exited"
                row.exit_code = exit_code
                row.ended_at = datetime.now(timezone.utc)
                db.commit()
        ws_event_hub.publish(
            "terminal.session.exited",
            {"session_uid": session_uid, "exit_code": exit_code},
        )
    except Exception as exc:  # pragma: no cover - background cleanup
        logger.debug("Could not persist terminal exit for %s: %s", session_uid, exc)


def get_workspace_snapshot(db: Session) -> TerminalWorkspaceSnapshot:
    ensure_builtin_presets(db)
    reconcile_terminal_sessions(db)
    shells = detect_available_shells()
    default_shell = next((s.shell_type for s in shells if s.available), None)
    sessions = (
        db.execute(
            select(TerminalSession)
            .where(TerminalSession.status != "closed")
            .order_by(TerminalSession.sort_order.asc(), TerminalSession.started_at.desc())
            .limit(40)
        )
        .scalars()
        .all()
    )
    profiles = db.execute(select(TerminalProfile).order_by(TerminalProfile.name.asc())).scalars().all()
    presets = db.execute(select(CommandPreset).order_by(CommandPreset.is_builtin.desc(), CommandPreset.name.asc())).scalars().all()

    limitations: List[str] = []
    if not HAS_WINPTY:
        limitations.append("pywinpty is not available; terminal sessions fall back to non-PTY piped streams.")
    for shell in shells:
        if not shell.available and shell.notes:
            limitations.append(f"{shell.display_name}: {shell.notes}")

    return TerminalWorkspaceSnapshot(
        shells=shells,
        sessions=[_session_to_schema(s, include_output=False) for s in sessions],
        profiles=[_profile_to_schema(p) for p in profiles],
        presets=[_preset_to_schema(p) for p in presets],
        default_shell=default_shell,
        conpty_available=HAS_WINPTY,
        limitations=limitations,
        meta={"live_session_count": sum(1 for s in sessions if pty_session_registry.get(s.session_uid))},
    )


def create_terminal_session(db: Session, payload: TerminalSessionCreate) -> TerminalSessionSchema:
    shells = get_shell_map()
    profile: Optional[TerminalProfile] = None
    if payload.profile_id is not None:
        profile = db.get(TerminalProfile, payload.profile_id)
        if profile is None:
            raise HTTPException(status_code=404, detail="Terminal profile not found.")

    chosen_shell = payload.shell_type or (profile.shell_type if profile else None)
    if not chosen_shell:
        chosen_shell = next((k for k, v in shells.items() if v.available), "powershell")

    shell_info = shells.get(chosen_shell)
    if shell_info is None or not shell_info.available:
        detail = shell_info.notes if shell_info and shell_info.notes else f"Shell '{chosen_shell}' is not installed."
        raise HTTPException(status_code=400, detail=detail)

    try:
        argv = build_shell_command(shell_info, wsl_distribution=payload.wsl_distribution)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    working_dir = _resolve_safe_working_dir(
        db,
        payload.working_directory or (profile.starting_directory if profile else None),
        payload.project_id,
    )

    session_uid = str(uuid.uuid4())
    session_name = (payload.name or "").strip() or f"{shell_info.display_name.split('(')[0].strip()}"
    extra_env = dict(profile.env_vars or {}) if profile else {}

    live = LiveTerminalSession(
        session_uid=session_uid,
        name=session_name,
        shell_type=chosen_shell,
        command_argv=argv,
        working_directory=working_dir,
        cols=payload.cols,
        rows=payload.rows,
        project_id=payload.project_id,
        extra_env=extra_env,
        on_exit_callback=_persist_session_exit,
    )
    try:
        live.start()
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"Failed to start terminal shell process: {exc}") from exc

    pty_session_registry.add(live)

    row = TerminalSession(
        session_uid=session_uid,
        name=session_name,
        shell_type=chosen_shell,
        shell_path=shell_info.executable_path,
        working_directory=working_dir,
        project_id=payload.project_id,
        profile_id=profile.id if profile else None,
        pty_backend=live.pty_backend,
        pid=live.pid,
        status=live.status,
        cols=payload.cols,
        rows=payload.rows,
        split_group=payload.split_group,
        sort_order=payload.sort_order,
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    # Profile startup script executes ONLY if profile explicitly marked startup_approved AND caller requested it.
    if (
        profile is not None
        and profile.startup_command
        and profile.startup_approved
        and payload.execute_profile_startup
    ):
        execute_terminal_command(db, session_uid, profile.startup_command, append_newline=True)

    record_activity_event(
        db,
        source_module="terminal",
        event_type="terminal.session.started",
        title=f"Terminal started: {session_name}",
        message=f"Opened {chosen_shell} ({live.pty_backend}) in {working_dir}.",
        project_id=payload.project_id,
        entity_type="terminal_session",
        entity_id=session_uid,
        status="running",
        details={"shell_type": chosen_shell, "pty_backend": live.pty_backend, "pid": live.pid},
    )
    ws_event_hub.publish(
        "terminal.session.started",
        {"session_uid": session_uid, "name": session_name, "shell_type": chosen_shell, "pid": live.pid},
    )
    return _session_to_schema(row, include_output=True)


def get_terminal_session(db: Session, session_uid: str) -> TerminalSessionSchema:
    row = db.execute(
        select(TerminalSession).where(TerminalSession.session_uid == session_uid)
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Terminal session not found.")
    return _session_to_schema(row, include_output=True)


def list_terminal_sessions(db: Session, include_closed: bool = False) -> List[TerminalSessionSchema]:
    reconcile_terminal_sessions(db)
    stmt = select(TerminalSession)
    if not include_closed:
        stmt = stmt.where(TerminalSession.status != "closed")
    stmt = stmt.order_by(TerminalSession.sort_order.asc(), TerminalSession.started_at.desc()).limit(50)
    rows = db.execute(stmt).scalars().all()
    return [_session_to_schema(r, include_output=False) for r in rows]


def update_terminal_session(
    db: Session, session_uid: str, payload: TerminalSessionUpdate
) -> TerminalSessionSchema:
    row = db.execute(
        select(TerminalSession).where(TerminalSession.session_uid == session_uid)
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Terminal session not found.")
    if payload.name is not None:
        row.name = payload.name.strip()
        live = pty_session_registry.get(session_uid)
        if live:
            live.name = row.name
    if payload.split_group is not None:
        row.split_group = payload.split_group
    if payload.sort_order is not None:
        row.sort_order = payload.sort_order
    db.commit()
    db.refresh(row)
    return _session_to_schema(row, include_output=False)


def reorder_terminal_layout(db: Session, payload: TerminalLayoutReorderRequest) -> List[TerminalSessionSchema]:
    updated: List[TerminalSession] = []
    for item in payload.items:
        row = db.execute(
            select(TerminalSession).where(TerminalSession.session_uid == item.session_uid)
        ).scalar_one_or_none()
        if row is not None:
            row.sort_order = item.sort_order
            row.split_group = item.split_group
            updated.append(row)
    db.commit()
    for row in updated:
        db.refresh(row)
    return [_session_to_schema(row, include_output=False) for row in updated]


def resize_terminal_session(db: Session, session_uid: str, cols: int, rows: int) -> TerminalSessionSchema:
    row = db.execute(
        select(TerminalSession).where(TerminalSession.session_uid == session_uid)
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Terminal session not found.")
    row.cols = cols
    row.rows = rows
    db.commit()
    db.refresh(row)
    live = pty_session_registry.get(session_uid)
    if live:
        live.resize(cols, rows)
    return _session_to_schema(row, include_output=False)


def send_terminal_input(db: Session, session_uid: str, data: str) -> None:
    live = pty_session_registry.get(session_uid)
    if live is None or not live.is_alive():
        raise HTTPException(status_code=409, detail="Terminal session is not active.")
    live.write_input(data)


def execute_terminal_command(
    db: Session, session_uid: str, command: str, append_newline: bool = True
) -> TerminalCommandHistorySchema:
    row = db.execute(
        select(TerminalSession).where(TerminalSession.session_uid == session_uid)
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Terminal session not found.")
    live = pty_session_registry.get(session_uid)
    if live is None or not live.is_alive():
        raise HTTPException(status_code=409, detail="Terminal session is no longer running.")

    redacted = redact_terminal_command(command)
    payload_text = command if not append_newline else (command.rstrip("\r\n") + "\r\n")
    live.write_input(payload_text)

    entry = TerminalCommandHistory(
        session_uid=session_uid,
        project_id=row.project_id,
        shell_type=row.shell_type,
        working_directory=row.working_directory,
        command_redacted=redacted,
        status="submitted",
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return TerminalCommandHistorySchema.model_validate(entry, from_attributes=True)


def interrupt_terminal_session(db: Session, session_uid: str) -> Dict[str, object]:
    row = db.execute(
        select(TerminalSession).where(TerminalSession.session_uid == session_uid)
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Terminal session not found.")
    live = pty_session_registry.get(session_uid)
    if live is None or not live.is_alive():
        raise HTTPException(status_code=409, detail="Terminal session is not active.")
    live.send_interrupt()
    return {"session_uid": session_uid, "interrupted": True}


def close_terminal_session(db: Session, session_uid: str) -> TerminalSessionSchema:
    row = db.execute(
        select(TerminalSession).where(TerminalSession.session_uid == session_uid)
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Terminal session not found.")
    live = pty_session_registry.remove(session_uid)
    if live is not None:
        live.terminate(force=True)
        row.exit_code = live.exit_code
    row.status = "closed"
    row.ended_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)

    ws_event_hub.publish("terminal.session.closed", {"session_uid": session_uid, "name": row.name})
    return _session_to_schema(row, include_output=False)


# --- History ---

def list_command_history(
    db: Session,
    search: Optional[str] = None,
    project_id: Optional[int] = None,
    limit: int = 100,
) -> List[TerminalCommandHistorySchema]:
    stmt = select(TerminalCommandHistory)
    if project_id is not None:
        stmt = stmt.where(TerminalCommandHistory.project_id == project_id)
    if search:
        like = f"%{search.strip()}%"
        stmt = stmt.where(TerminalCommandHistory.command_redacted.ilike(like))
    stmt = stmt.order_by(TerminalCommandHistory.executed_at.desc()).limit(min(max(limit, 1), 500))
    rows = db.execute(stmt).scalars().all()
    return [TerminalCommandHistorySchema.model_validate(r, from_attributes=True) for r in rows]


def clear_command_history(db: Session, project_id: Optional[int] = None) -> Dict[str, int]:
    stmt = select(TerminalCommandHistory)
    if project_id is not None:
        stmt = stmt.where(TerminalCommandHistory.project_id == project_id)
    rows = db.execute(stmt).scalars().all()
    count = len(rows)
    for row in rows:
        db.delete(row)
    db.commit()
    return {"deleted": count}


# --- Profiles ---

def list_terminal_profiles(db: Session) -> List[TerminalProfileSchema]:
    rows = db.execute(select(TerminalProfile).order_by(TerminalProfile.name.asc())).scalars().all()
    return [_profile_to_schema(r) for r in rows]


def create_terminal_profile(db: Session, payload: TerminalProfileCreate) -> TerminalProfileSchema:
    existing = db.execute(
        select(TerminalProfile).where(TerminalProfile.name == payload.name.strip())
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=409, detail="A terminal profile with this name already exists.")
    if payload.startup_command and payload.startup_command.strip() and not payload.startup_approved:
        raise HTTPException(
            status_code=400,
            detail="Startup scripts in terminal profiles require explicit startup_approved confirmation.",
        )
    starting_dir = (
        _resolve_safe_working_dir(db, payload.starting_directory, None)
        if payload.starting_directory
        else None
    )
    row = TerminalProfile(
        name=payload.name.strip(),
        shell_type=payload.shell_type,
        starting_directory=starting_dir,
        env_vars=dict(payload.env_vars or {}),
        startup_command=payload.startup_command.strip() if payload.startup_command else None,
        startup_approved=bool(payload.startup_approved and payload.startup_command),
        font_size=payload.font_size,
        font_family=payload.font_family,
        theme_mode=payload.theme_mode,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _profile_to_schema(row)


def update_terminal_profile(db: Session, profile_id: int, payload: TerminalProfileUpdate) -> TerminalProfileSchema:
    row = db.get(TerminalProfile, profile_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Terminal profile not found.")
    if payload.name is not None:
        row.name = payload.name.strip()
    if payload.shell_type is not None:
        row.shell_type = payload.shell_type
    if payload.starting_directory is not None:
        row.starting_directory = (
            _resolve_safe_working_dir(db, payload.starting_directory, None)
            if payload.starting_directory.strip()
            else None
        )
    if payload.env_vars is not None:
        row.env_vars = dict(payload.env_vars)
    if payload.startup_command is not None:
        cleaned_cmd = payload.startup_command.strip() or None
        approved = payload.startup_approved if payload.startup_approved is not None else row.startup_approved
        if cleaned_cmd and not approved:
            raise HTTPException(
                status_code=400,
                detail="Startup scripts in terminal profiles require explicit startup_approved confirmation.",
            )
        row.startup_command = cleaned_cmd
        row.startup_approved = bool(cleaned_cmd and approved)
    elif payload.startup_approved is not None:
        row.startup_approved = payload.startup_approved
    if payload.font_size is not None:
        row.font_size = payload.font_size
    if payload.font_family is not None:
        row.font_family = payload.font_family
    if payload.theme_mode is not None:
        row.theme_mode = payload.theme_mode
    db.commit()
    db.refresh(row)
    return _profile_to_schema(row)


def delete_terminal_profile(db: Session, profile_id: int) -> Dict[str, object]:
    row = db.get(TerminalProfile, profile_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Terminal profile not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": profile_id}


# --- Presets ---

def list_command_presets(db: Session, technology: Optional[str] = None) -> List[CommandPresetSchema]:
    ensure_builtin_presets(db)
    stmt = select(CommandPreset)
    if technology and technology.lower() != "all":
        tech = technology.lower().strip()
        stmt = stmt.where(CommandPreset.technology.in_([tech, "any"]))
    stmt = stmt.order_by(CommandPreset.is_builtin.desc(), CommandPreset.name.asc())
    rows = db.execute(stmt).scalars().all()
    return [_preset_to_schema(r) for r in rows]


def create_command_preset(db: Session, payload: CommandPresetCreate) -> CommandPresetSchema:
    existing = db.execute(
        select(CommandPreset).where(CommandPreset.name == payload.name.strip())
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=409, detail="A command preset with this name already exists.")
    row = CommandPreset(
        name=payload.name.strip(),
        category=payload.category.strip().lower(),
        technology=payload.technology.strip().lower(),
        command=payload.command.strip(),
        description=payload.description.strip() if payload.description else None,
        is_builtin=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _preset_to_schema(row)


def update_command_preset(db: Session, preset_id: int, payload: CommandPresetUpdate) -> CommandPresetSchema:
    row = db.get(CommandPreset, preset_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Command preset not found.")
    if payload.name is not None:
        row.name = payload.name.strip()
    if payload.category is not None:
        row.category = payload.category.strip().lower()
    if payload.technology is not None:
        row.technology = payload.technology.strip().lower()
    if payload.command is not None:
        row.command = payload.command.strip()
    if payload.description is not None:
        row.description = payload.description.strip() or None
    db.commit()
    db.refresh(row)
    return _preset_to_schema(row)


def delete_command_preset(db: Session, preset_id: int) -> Dict[str, object]:
    row = db.get(CommandPreset, preset_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Command preset not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": preset_id}
