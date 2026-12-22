"""Managed Local Server registry & verified OS process lifecycle service."""

from __future__ import annotations

import logging
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from typing import Dict, List, Optional

import psutil
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from database.connection import get_session_factory
from src.core.ws_events import ws_event_hub
from src.models.project import Project
from src.models.terminal_server import LocalServer, ServerLogMetadata
from src.monitoring.alert_service import auto_resolve_by_dedupe_key, upsert_alert
from src.monitoring.event_registry import record_activity_event
from src.monitoring.process_monitor import register_owned_process, unregister_owned_process
from src.servers.log_service import server_log_manager
from src.servers.port_service import diagnose_port_conflict
from src.servers.schemas import (
    LocalServerCreate,
    LocalServerSchema,
    LocalServerUpdate,
    ServerStartRequest,
    ServerStopRequest,
)
from src.terminal.pty_session import build_safe_terminal_env
from src.utils.path_security import PathValidationError, validate_project_directory

logger = logging.getLogger("devstation.servers.lifecycle")


class LiveManagedServer:
    """Tracks a subprocess spawned and owned by DevStation Local Server Manager."""

    def __init__(self, server_id: int, proc: subprocess.Popen[bytes]) -> None:
        self.server_id = server_id
        self.proc = proc
        self.pid = proc.pid
        self.stop_requested = False


class ManagedServerRegistry:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._servers: Dict[int, LiveManagedServer] = {}

    def add(self, live: LiveManagedServer) -> None:
        with self._lock:
            self._servers[live.server_id] = live

    def get(self, server_id: int) -> Optional[LiveManagedServer]:
        with self._lock:
            return self._servers.get(server_id)

    def remove(self, server_id: int) -> Optional[LiveManagedServer]:
        with self._lock:
            return self._servers.pop(server_id, None)

    def mark_stopping(self, server_id: int) -> Optional[LiveManagedServer]:
        with self._lock:
            live = self._servers.get(server_id)
            if live is not None:
                live.stop_requested = True
            return live

    def shutdown_all(self) -> None:
        with self._lock:
            items = list(self._servers.values())
            self._servers.clear()
        for live in items:
            live.stop_requested = True
            _terminate_process_tree(live.pid, force=False)
            unregister_owned_process(live.pid)
            server_log_manager.close_handler(live.server_id)


managed_server_registry = ManagedServerRegistry()


def _parse_command_argv(command: str) -> List[str]:
    try:
        parts = shlex.split(command.strip(), posix=False)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid startup command syntax: {exc}") from exc
    if not parts:
        raise HTTPException(status_code=400, detail="Startup command cannot be empty.")

    cleaned: List[str] = []
    for part in parts:
        if len(part) >= 2 and ((part[0] == '"' and part[-1] == '"') or (part[0] == "'" and part[-1] == "'")):
            cleaned.append(part[1:-1])
        else:
            cleaned.append(part)

    exe = cleaned[0]
    if exe.lower() in {"python", "python.exe", "python3"} and Path(sys.executable).is_file():
        cleaned[0] = sys.executable
    elif not Path(exe).is_file():
        resolved = shutil.which(exe)
        if not resolved:
            raise HTTPException(
                status_code=400,
                detail=f"Executable '{exe}' was not found on PATH or at a valid path.",
            )
        cleaned[0] = resolved
    return cleaned


def _validate_server_dir(raw_dir: str) -> str:
    cleaned = (raw_dir or "").strip()
    if Path(cleaned).expanduser().resolve() == Path.home().resolve():
        return str(Path.home().resolve())
    try:
        resolved, _ = validate_project_directory(cleaned)
        return str(resolved)
    except PathValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _terminate_process_tree(pid: Optional[int], force: bool = False) -> None:
    if not pid or pid <= 0:
        return
    try:
        parent = psutil.Process(pid)
        children = parent.children(recursive=True)
        for child in children:
            try:
                child.kill() if force else child.terminate()
            except psutil.Error:
                pass
        try:
            parent.kill() if force else parent.terminate()
        except psutil.Error:
            pass
        if not force:
            _, alive = psutil.wait_procs([parent, *children], timeout=3.0)
            for leftover in alive:
                try:
                    leftover.kill()
                except psutil.Error:
                    pass
    except psutil.NoSuchProcess:
        pass


def reconcile_server_states(db: Session) -> int:
    """Sync stale 'running'/'starting'/'stopping' DB servers on startup against real OS PIDs."""
    rows = (
        db.execute(select(LocalServer).where(LocalServer.status.in_(["running", "starting", "stopping"])))
        .scalars()
        .all()
    )
    changed = 0
    now_dt = datetime.now(timezone.utc)
    for row in rows:
        live = managed_server_registry.get(row.id)
        if live is not None and live.proc.poll() is None:
            continue
        if row.pid and psutil.pid_exists(row.pid):
            continue
        row.status = "stopped"
        row.pid = None
        row.health_status = "unknown"
        row.stopped_at = row.stopped_at or now_dt
        changed += 1
    if changed:
        db.commit()
    return changed


def _server_to_schema(db: Session, row: LocalServer) -> LocalServerSchema:
    project_name = None
    if row.project_id is not None:
        proj = db.get(Project, row.project_id)
        if proj is not None:
            project_name = proj.name

    log_meta = db.execute(
        select(ServerLogMetadata).where(ServerLogMetadata.server_id == row.id)
    ).scalar_one_or_none()

    port_diag = None
    if row.expected_port:
        port_diag = diagnose_port_conflict(db, row.expected_port, host=row.host)

    uptime_sec = None
    if row.status == "running" and row.started_at is not None:
        started = row.started_at if row.started_at.tzinfo else row.started_at.replace(tzinfo=timezone.utc)
        uptime_sec = max(0.0, round((datetime.now(timezone.utc) - started).total_seconds(), 1))

    return LocalServerSchema(
        id=row.id,
        name=row.name,
        project_id=row.project_id,
        project_name=project_name,
        workspace_id=row.workspace_id,
        server_type=row.server_type,
        working_directory=row.working_directory,
        startup_command=row.startup_command,
        stop_signal=row.stop_signal,
        env_vars=dict(row.env_vars or {}),
        expected_port=row.expected_port,
        host=row.host,
        health_check_url=row.health_check_url,
        health_check_type=row.health_check_type,
        expected_status_code=row.expected_status_code,
        health_interval_seconds=row.health_interval_seconds,
        health_timeout_seconds=row.health_timeout_seconds,
        failure_threshold=row.failure_threshold,
        status=row.status,
        pid=row.pid,
        exit_code=row.exit_code,
        last_error=row.last_error,
        health_status=row.health_status,
        consecutive_failures=row.consecutive_failures,
        last_health_check_at=row.last_health_check_at,
        last_healthy_at=row.last_healthy_at,
        last_response_time_ms=row.last_response_time_ms,
        started_at=row.started_at,
        stopped_at=row.stopped_at,
        uptime_seconds=uptime_sec,
        port_in_use=bool(port_diag and port_diag.in_use),
        port_conflict_pid=port_diag.occupying_pid if (port_diag and port_diag.in_use and port_diag.occupying_pid != row.pid) else None,
        port_conflict_process=port_diag.occupying_process if (port_diag and port_diag.in_use and port_diag.occupying_pid != row.pid) else None,
        log_file_path=log_meta.log_file_path if log_meta else str(server_log_manager.log_path_for(row.id)),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def list_servers(db: Session, project_id: Optional[int] = None, workspace_id: Optional[int] = None) -> List[LocalServerSchema]:
    reconcile_server_states(db)
    stmt = select(LocalServer)
    if project_id is not None:
        stmt = stmt.where(LocalServer.project_id == project_id)
    if workspace_id is not None:
        stmt = stmt.where(LocalServer.workspace_id == workspace_id)
    rows = db.execute(stmt.order_by(LocalServer.name.asc())).scalars().all()
    return [_server_to_schema(db, row) for row in rows]


def get_server(db: Session, server_id: int) -> LocalServerSchema:
    reconcile_server_states(db)
    row = db.get(LocalServer, server_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Local server not found.")
    return _server_to_schema(db, row)


def create_server(db: Session, payload: LocalServerCreate) -> LocalServerSchema:
    existing = db.execute(
        select(LocalServer).where(LocalServer.name == payload.name.strip())
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=409, detail="A local server with this name already exists.")
    if payload.project_id is not None and db.get(Project, payload.project_id) is None:
        raise HTTPException(status_code=404, detail="Associated project not found.")

    working_dir = _validate_server_dir(payload.working_directory)
    row = LocalServer(
        name=payload.name.strip(),
        project_id=payload.project_id,
        workspace_id=payload.workspace_id,
        server_type=payload.server_type.strip().lower(),
        working_directory=working_dir,
        startup_command=payload.startup_command.strip(),
        stop_signal=payload.stop_signal,
        env_vars=dict(payload.env_vars or {}),
        expected_port=payload.expected_port,
        host=payload.host.strip(),
        health_check_url=payload.health_check_url.strip() if payload.health_check_url else None,
        health_check_type=payload.health_check_type,
        expected_status_code=payload.expected_status_code,
        health_interval_seconds=payload.health_interval_seconds,
        health_timeout_seconds=payload.health_timeout_seconds,
        failure_threshold=payload.failure_threshold,
        status="stopped",
        health_status="unknown",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    server_log_manager.ensure_metadata(db, row.id)
    return _server_to_schema(db, row)


def update_server(db: Session, server_id: int, payload: LocalServerUpdate) -> LocalServerSchema:
    row = db.get(LocalServer, server_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Local server not found.")
    if payload.name is not None:
        row.name = payload.name.strip()
    if payload.project_id is not None:
        if db.get(Project, payload.project_id) is None:
            raise HTTPException(status_code=404, detail="Associated project not found.")
        row.project_id = payload.project_id
    if payload.workspace_id is not None:
        row.workspace_id = payload.workspace_id
    if payload.server_type is not None:
        row.server_type = payload.server_type.strip().lower()
    if payload.working_directory is not None:
        row.working_directory = _validate_server_dir(payload.working_directory)
    if payload.startup_command is not None:
        row.startup_command = payload.startup_command.strip()
    if payload.stop_signal is not None:
        row.stop_signal = payload.stop_signal
    if payload.env_vars is not None:
        row.env_vars = dict(payload.env_vars)
    if payload.expected_port is not None:
        row.expected_port = payload.expected_port
    if payload.host is not None:
        row.host = payload.host.strip()
    if payload.health_check_url is not None:
        row.health_check_url = payload.health_check_url.strip() or None
    if payload.health_check_type is not None:
        row.health_check_type = payload.health_check_type
    if payload.expected_status_code is not None:
        row.expected_status_code = payload.expected_status_code
    if payload.health_interval_seconds is not None:
        row.health_interval_seconds = payload.health_interval_seconds
    if payload.health_timeout_seconds is not None:
        row.health_timeout_seconds = payload.health_timeout_seconds
    if payload.failure_threshold is not None:
        row.failure_threshold = payload.failure_threshold
    db.commit()
    db.refresh(row)
    return _server_to_schema(db, row)


def delete_server(db: Session, server_id: int) -> Dict[str, object]:
    row = db.get(LocalServer, server_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Local server not found.")
    if row.status in {"running", "starting"}:
        stop_server(db, server_id, ServerStopRequest(force=False))
        row = db.get(LocalServer, server_id)
        if row is None:
            return {"deleted": True, "id": server_id}
    db.delete(row)
    db.commit()
    server_log_manager.close_handler(server_id)
    return {"deleted": True, "id": server_id}


def _pump_stream(server_id: int, stream, stream_name: str) -> None:
    try:
        if stream is None:
            return
        for raw_line in iter(stream.readline, b""):
            text = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
            server_log_manager.append_line(server_id, text, stream_name=stream_name)
    except Exception as exc:
        logger.debug("Log stream ended for server %s (%s): %s", server_id, stream_name, exc)


def _watch_server_exit(live: LiveManagedServer) -> None:
    code = live.proc.wait()
    managed_server_registry.remove(live.server_id)
    unregister_owned_process(live.pid)

    SessionLocal = get_session_factory()
    with SessionLocal() as db:
        row = db.get(LocalServer, live.server_id)
        if row is None:
            return
        row.exit_code = int(code)
        row.pid = None
        row.stopped_at = datetime.now(timezone.utc)
        if live.stop_requested or code == 0:
            row.status = "stopped"
            row.health_status = "unknown"
            row.last_error = None
            auto_resolve_by_dedupe_key(db, f"server:crash:{row.id}")
            db.commit()
            ws_event_hub.publish(
                "server.stopped",
                {"server_id": row.id, "name": row.name, "exit_code": int(code)},
            )
            record_activity_event(
                db,
                source_module="servers",
                event_type="server.stopped",
                title=f"Server stopped: {row.name}",
                message=f"Server exited with code {code}.",
                project_id=row.project_id,
                entity_type="local_server",
                entity_id=str(row.id),
                status="stopped",
            )
        else:
            row.status = "failed"
            row.health_status = "unhealthy"
            row.last_error = f"Server terminated unexpectedly with exit code {code}."
            db.commit()
            server_log_manager.append_line(
                row.id,
                f"[DevStation] Process exited unexpectedly with code {code}.",
                stream_name="stderr",
            )
            upsert_alert(
                db,
                dedupe_key=f"server:crash:{row.id}",
                source_module="servers",
                category="server",
                severity="error",
                title=f"Local server crashed: {row.name}",
                message=row.last_error,
                project_id=row.project_id,
                entity_type="local_server",
                entity_id=str(row.id),
                details={"server_id": row.id, "exit_code": int(code)},
            )
            ws_event_hub.publish(
                "server.crashed",
                {"server_id": row.id, "name": row.name, "exit_code": int(code), "error": row.last_error},
            )


def start_server(
    db: Session,
    server_id: int,
    payload: Optional[ServerStartRequest] = None,
) -> LocalServerSchema:
    reconcile_server_states(db)
    row = db.get(LocalServer, server_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Local server not found.")
    if row.status == "running" and row.pid and psutil.pid_exists(row.pid):
        raise HTTPException(status_code=409, detail=f"Server '{row.name}' is already running (PID {row.pid}).")

    target_port = payload.override_port if (payload and payload.override_port) else row.expected_port
    if target_port:
        diag = diagnose_port_conflict(db, target_port, host=row.host)
        if diag.in_use:
            raise HTTPException(
                status_code=409,
                detail=diag.message,
            )
        if payload and payload.override_port and row.expected_port != target_port:
            row.expected_port = target_port

    argv = _parse_command_argv(row.startup_command)
    working_dir = _validate_server_dir(row.working_directory)
    env = build_safe_terminal_env(dict(row.env_vars or {}))
    if target_port:
        env["PORT"] = str(target_port)

    row.status = "starting"
    row.last_error = None
    row.exit_code = None
    row.consecutive_failures = 0
    db.commit()

    try:
        proc = subprocess.Popen(
            argv,
            cwd=working_dir,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
            shell=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except OSError as exc:
        row.status = "failed"
        row.last_error = f"Failed to start server process: {exc}"
        db.commit()
        raise HTTPException(status_code=500, detail=row.last_error) from exc

    # Brief verification window (250 ms) to catch immediate startup failures cleanly
    time.sleep(0.25)
    immediate_code = proc.poll()
    if immediate_code is not None and immediate_code != 0:
        err_tail = ""
        try:
            err_bytes = (proc.stderr.read() if proc.stderr else b"")[:2048]
            err_tail = err_bytes.decode("utf-8", errors="replace").strip()
        except Exception:
            pass
        row.status = "failed"
        row.exit_code = immediate_code
        row.pid = None
        row.last_error = err_tail or f"Server exited immediately with code {immediate_code}."
        db.commit()
        server_log_manager.append_line(row.id, f"[DevStation] Immediate exit ({immediate_code}): {row.last_error}", "stderr")
        raise HTTPException(status_code=500, detail=row.last_error)

    live = LiveManagedServer(row.id, proc)
    managed_server_registry.add(live)
    register_owned_process(proc.pid, f"Server: {row.name}", project_id=row.project_id, source_module="servers")

    row.status = "running"
    row.pid = proc.pid
    row.started_at = datetime.now(timezone.utc)
    row.stopped_at = None
    row.health_status = "unknown"
    db.commit()
    db.refresh(row)

    server_log_manager.append_line(row.id, f"[DevStation] Started '{row.name}' (PID {proc.pid}): {row.startup_command}", "system")
    server_log_manager.ensure_metadata(db, row.id)
    auto_resolve_by_dedupe_key(db, f"server:crash:{row.id}")

    threading.Thread(target=_pump_stream, args=(row.id, proc.stdout, "stdout"), daemon=True).start()
    threading.Thread(target=_pump_stream, args=(row.id, proc.stderr, "stderr"), daemon=True).start()
    threading.Thread(target=_watch_server_exit, args=(live,), daemon=True).start()

    record_activity_event(
        db,
        source_module="servers",
        event_type="server.started",
        title=f"Server started: {row.name}",
        message=f"Launched on port {row.expected_port or 'auto'} (PID {proc.pid}).",
        project_id=row.project_id,
        entity_type="local_server",
        entity_id=str(row.id),
        status="running",
        details={"pid": proc.pid, "port": row.expected_port},
    )
    ws_event_hub.publish(
        "server.started",
        {"server_id": row.id, "name": row.name, "pid": proc.pid, "port": row.expected_port},
    )
    return _server_to_schema(db, row)


def stop_server(
    db: Session,
    server_id: int,
    payload: Optional[ServerStopRequest] = None,
) -> LocalServerSchema:
    row = db.get(LocalServer, server_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Local server not found.")

    force = bool(payload.force) if payload else False
    live = managed_server_registry.mark_stopping(server_id)
    pid = live.pid if live else row.pid

    if row.status in {"stopped"} and (not pid or not psutil.pid_exists(pid)):
        return _server_to_schema(db, row)

    row.status = "stopping"
    db.commit()

    server_log_manager.append_line(row.id, f"[DevStation] Stopping '{row.name}' (force={force})...", "system")
    _terminate_process_tree(pid, force=force)
    if pid:
        unregister_owned_process(pid)
    managed_server_registry.remove(server_id)

    row.status = "stopped"
    row.pid = None
    row.health_status = "unknown"
    row.stopped_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)

    ws_event_hub.publish("server.stopped", {"server_id": row.id, "name": row.name})
    return _server_to_schema(db, row)


def restart_server(
    db: Session,
    server_id: int,
    payload: Optional[ServerStartRequest] = None,
) -> LocalServerSchema:
    row = db.get(LocalServer, server_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Local server not found.")
    if row.status in {"running", "starting"}:
        stop_server(db, server_id, ServerStopRequest(force=False))
    return start_server(db, server_id, payload=payload)
