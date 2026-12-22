"""Safe Windows process monitor and DevStation-owned subprocess termination."""

from __future__ import annotations

import os
import re
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import psutil
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.integrations.quality import process_manager as quality_process_manager
from src.models.monitoring import ActivityEvent
from src.models.project import Project
from src.monitoring.schemas import ProcessInfoSchema, ProcessListResponse, ProcessStopResponse

_OWNED_LOCK = threading.Lock()
_OWNED_PROCESSES: Dict[int, Dict[str, object]] = {}

_PROTECTED_WINDOWS_PIDS = {0, 4}
_PROTECTED_WINDOWS_NAMES = {
    "system idle process",
    "system",
    "registry",
    "smss.exe",
    "csrss.exe",
    "wininit.exe",
    "services.exe",
    "lsass.exe",
    "lsm.exe",
    "winlogon.exe",
    "svchost.exe",
    "explorer.exe",
    "dwm.exe",
    "fontdrvhost.exe",
    "audiodg.exe",
    "memory compression",
}

_CATEGORY_TOKENS = {
    "node": {"node", "node.exe", "npm", "npx", "pnpm", "yarn", "vite", "electron", "electron.exe", "tsc", "bun", "deno"},
    "python": {"python", "python.exe", "python3", "pythonw.exe", "uvicorn", "pytest", "pip", "uv", "poetry", "ruff", "mypy"},
    "java": {"java", "java.exe", "javaw.exe", "javac.exe", "gradle", "mvn", "mvnw"},
    "docker": {"docker", "docker.exe", "dockerd", "dockerd.exe", "com.docker.backend.exe", "com.docker.build.exe", "docker-compose", "vmmem", "vmmemwsl"},
    "database": {"postgres", "postgres.exe", "mysqld", "mysqld.exe", "mariadbd", "mongod", "redis-server", "sqlite3", "pg_ctl"},
    "development": {"code.exe", "cursor.exe", "devenv.exe", "git.exe", "git", "pwsh.exe", "powershell.exe", "windowsterminal.exe", "go.exe", "cargo.exe", "rustc.exe"},
}

_SECRET_FLAG_PATTERN = re.compile(
    r"(--?(?:token|password|passwd|secret|api[-_]?key|auth)\s*[=\s]\s*)([^\s]+)",
    re.IGNORECASE,
)
_URL_CRED_PATTERN = re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://[^:/@\s]+:)([^@\s]+)(@)")
_ENV_KV_PATTERN = re.compile(
    r"\b([A-Z0-9_]*(?:TOKEN|SECRET|PASSWORD|PASS|KEY|AUTH)[A-Z0-9_]*)=([^\s]+)",
    re.IGNORECASE,
)


def register_owned_process(
    pid: int,
    label: str,
    project_id: Optional[int] = None,
    source_module: str = "devstation",
) -> None:
    """Register a child process owned by DevStation so monitoring can safely track/stop it."""
    if pid <= 0 or pid == os.getpid():
        return
    with _OWNED_LOCK:
        _OWNED_PROCESSES[int(pid)] = {
            "label": label,
            "project_id": project_id,
            "source_module": source_module,
        }


def unregister_owned_process(pid: int) -> None:
    with _OWNED_LOCK:
        _OWNED_PROCESSES.pop(int(pid), None)


def list_owned_pids() -> Dict[int, Dict[str, object]]:
    """Return a snapshot map of currently active DevStation-owned PIDs."""
    return _collect_owned_pid_map()


def sanitize_command_line(cmdline: Optional[List[str]]) -> Optional[str]:
    """Return a bounded, secret-redacted command summary suitable for UI display."""
    if not cmdline:
        return None
    cleaned_parts: List[str] = []
    skip_next = False
    for idx, raw in enumerate(cmdline[:10]):
        if skip_next:
            cleaned_parts.append("[REDACTED]")
            skip_next = False
            continue
        lower = raw.lower()
        if lower in {"--token", "--password", "--passwd", "--secret", "--api-key", "-p"}:
            cleaned_parts.append(raw)
            skip_next = True
            continue
        token = raw
        if idx == 0:
            token = Path(raw).name or raw
        token = _URL_CRED_PATTERN.sub(r"\1[REDACTED]\3", token)
        token = _ENV_KV_PATTERN.sub(r"\1=[REDACTED]", token)
        cleaned_parts.append(token)
    joined = " ".join(cleaned_parts)
    joined = _SECRET_FLAG_PATTERN.sub(r"\1[REDACTED]", joined)
    if len(cmdline) > 10:
        joined += " ..."
    return joined[:260]


def classify_process(name: str, cmd_summary: Optional[str]) -> str:
    lower_name = (name or "").lower()
    stem = Path(lower_name).stem
    for cat in ("node", "python", "java", "docker", "database", "development"):
        tokens = _CATEGORY_TOKENS[cat]
        if lower_name in tokens or stem in tokens:
            return cat
    if cmd_summary:
        cmd_lower = cmd_summary.lower()
        if "uvicorn" in cmd_lower or "pytest" in cmd_lower:
            return "python"
        if "vite" in cmd_lower or "react" in cmd_lower or "electron" in cmd_lower:
            return "node"
        if "docker" in cmd_lower:
            return "docker"
    return "other"


def _collect_owned_pid_map() -> Dict[int, Dict[str, object]]:
    owned: Dict[int, Dict[str, object]] = {
        os.getpid(): {
            "label": "DevStation Agent",
            "project_id": None,
            "source_module": "agent",
            "self_agent": True,
        }
    }
    with _OWNED_LOCK:
        for pid, meta in _OWNED_PROCESSES.items():
            owned[pid] = dict(meta)

    # Also inspect active Phase 10 managed test subprocesses without importing private internals unsafely
    active_map = getattr(quality_process_manager, "_ACTIVE_PROCESSES", None)
    if isinstance(active_map, dict):
        for run_id, proc in list(active_map.items()):
            proc_pid = getattr(proc, "pid", None)
            poll_fn = getattr(proc, "poll", None)
            if proc_pid and (poll_fn is None or poll_fn() is None):
                owned[int(proc_pid)] = {
                    "label": f"Quality Test Run #{run_id}",
                    "project_id": None,
                    "source_module": "quality",
                }
    return owned


def _is_protected_process(pid: int, name: str) -> bool:
    if pid in _PROTECTED_WINDOWS_PIDS:
        return True
    return (name or "").strip().lower() in _PROTECTED_WINDOWS_NAMES


def _match_project_for_path(
    projects: List[Tuple[int, str, str]], exe_path: Optional[str], cmdline: Optional[List[str]]
) -> Tuple[Optional[int], Optional[str]]:
    if not projects:
        return None, None
    haystacks: List[str] = []
    if exe_path:
        haystacks.append(exe_path.lower())
    if cmdline:
        haystacks.append(" ".join(cmdline).lower())
    joined = " ".join(haystacks)
    for proj_id, proj_name, proj_path in projects:
        if proj_path and proj_path in joined:
            return proj_id, proj_name
    return None, None


def list_processes(
    db: Session,
    category: Optional[str] = None,
    search: Optional[str] = None,
    sort_by: str = "cpu",
    limit: int = 80,
    include_details: bool = True,
) -> ProcessListResponse:
    """List live OS processes with safe classification, project matching, and DevStation ownership flags."""
    now_dt = datetime.now(timezone.utc)
    owned_map = _collect_owned_pid_map()

    projects_raw = db.execute(select(Project.id, Project.name, Project.path)).all()
    project_matchers = [
        (int(pid), str(name), str(Path(path).resolve()).lower())
        for pid, name, path in projects_raw
        if path
    ]

    candidates: List[tuple[psutil.Process, ProcessInfoSchema, Optional[Dict[str, object]]]] = []
    devstation_count = 0
    development_count = 0
    cat_filter = (category or "all").strip().lower()
    search_needle = search.strip().lower() if search and search.strip() else ""

    # Collect lightweight metrics first across OS processes; resolve slow exe/cmdline only on bounded top slice
    attrs = ["pid", "ppid", "name", "status", "cpu_percent", "memory_info", "memory_percent", "create_time"]
    for proc in psutil.process_iter(attrs=attrs):
        try:
            info = proc.info
            pid = int(info.get("pid") or 0)
            name = str(info.get("name") or f"pid-{pid}")
            proc_cat = classify_process(name, None)
            owned_meta = owned_map.get(pid)
            owned_by_devstation = owned_meta is not None
            protected = _is_protected_process(pid, name)

            if owned_by_devstation:
                proc_cat_effective = "devstation" if owned_meta.get("self_agent") else proc_cat
                devstation_count += 1
            else:
                proc_cat_effective = proc_cat

            if proc_cat in {"node", "python", "java", "docker", "database", "development"}:
                development_count += 1

            if cat_filter and cat_filter != "all":
                if cat_filter == "devstation" and not owned_by_devstation:
                    continue
                elif cat_filter == "development" and proc_cat_effective not in {
                    "node",
                    "python",
                    "java",
                    "docker",
                    "database",
                    "development",
                    "devstation",
                }:
                    continue
                elif cat_filter not in {"devstation", "development"} and proc_cat_effective != cat_filter:
                    continue

            proj_id: Optional[int] = owned_meta.get("project_id") if owned_meta else None
            proj_name: Optional[str] = None
            if proj_id is not None:
                for p_id, p_name, _ in project_matchers:
                    if p_id == proj_id:
                        proj_name = p_name
                        break

            if search_needle and not (
                search_needle in name.lower()
                or search_needle in str(pid)
                or (proj_name and search_needle in proj_name.lower())
            ):
                continue

            mem_info = info.get("memory_info")
            mem_mb = round((mem_info.rss / (1024 * 1024)), 2) if mem_info else 0.0
            mem_pct = round(float(info.get("memory_percent") or 0.0), 2)
            cpu_pct = round(float(info.get("cpu_percent") or 0.0), 1)
            ctime = info.get("create_time")
            started_at = datetime.fromtimestamp(ctime, tz=timezone.utc) if ctime else None

            can_stop = bool(owned_by_devstation and not owned_meta.get("self_agent") and not protected)
            ownership_reason = str(owned_meta.get("label")) if owned_meta else None

            schema = ProcessInfoSchema(
                pid=pid,
                ppid=info.get("ppid"),
                name=name,
                category=proc_cat_effective,
                status=str(info.get("status") or "unknown"),
                cpu_percent=cpu_pct,
                memory_mb=mem_mb,
                memory_percent=mem_pct,
                exe_path=None,
                command_summary=None,
                started_at=started_at,
                owned_by_devstation=owned_by_devstation,
                ownership_reason=ownership_reason,
                project_id=proj_id,
                project_name=proj_name,
                is_protected=protected,
                can_stop=can_stop,
            )
            candidates.append((proc, schema, owned_meta))
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
        except Exception:
            continue

    if sort_by == "memory":
        candidates.sort(key=lambda pair: (-pair[1].memory_mb, -pair[1].cpu_percent, pair[1].name.lower()))
    elif sort_by == "name":
        candidates.sort(key=lambda pair: (pair[1].name.lower(), pair[1].pid))
    else:
        candidates.sort(key=lambda pair: (-pair[1].cpu_percent, -pair[1].memory_mb, pair[1].name.lower()))

    bounded_pairs = candidates[: max(1, min(limit, 250))]
    items: List[ProcessInfoSchema] = []
    detail_probes = 0
    for proc, schema, _ in bounded_pairs:
        should_probe = (
            include_details
            and not schema.is_protected
            and (schema.owned_by_devstation or schema.category in {"node", "python", "java", "docker", "database", "development", "devstation"})
            and detail_probes < 30
        )
        if should_probe:
            detail_probes += 1
            try:
                schema.exe_path = proc.exe()
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                schema.exe_path = None
            try:
                cmdline = proc.cmdline()
                schema.command_summary = sanitize_command_line(cmdline)
                if schema.project_id is None:
                    p_id, p_name = _match_project_for_path(project_matchers, schema.exe_path, cmdline)
                    schema.project_id = p_id
                    schema.project_name = p_name
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                pass
        items.append(schema)

    return ProcessListResponse(
        total=len(candidates),
        devstation_owned_count=devstation_count,
        development_count=development_count,
        captured_at=now_dt,
        items=items,
    )


def stop_managed_process(db: Session, pid: int, payload: ProcessStopRequest) -> ProcessStopResponse:
    """Safely terminate a process ONLY if owned by DevStation and confirmed."""
    if not payload.confirm:
        raise HTTPException(
            status_code=409,
            detail="Explicit confirmation is required before terminating a DevStation-managed process.",
        )

    owned_map = _collect_owned_pid_map()
    if pid in _PROTECTED_WINDOWS_PIDS:
        raise HTTPException(status_code=403, detail=f"PID {pid} is a protected operating system process.")

    if pid == os.getpid():
        raise HTTPException(
            status_code=409,
            detail="The DevStation Agent cannot self-terminate via process monitor. Stop DevStation via the desktop shell.",
        )

    owned_meta = owned_map.get(pid)
    if owned_meta is None:
        raise HTTPException(
            status_code=403,
            detail=f"Process PID {pid} is not owned by DevStation. Arbitrary OS process termination is blocked.",
        )

    try:
        proc = psutil.Process(pid)
        proc_name = proc.name()
    except psutil.NoSuchProcess as exc:
        unregister_owned_process(pid)
        raise HTTPException(status_code=404, detail=f"Process PID {pid} is no longer running.") from exc
    except psutil.AccessDenied as exc:
        raise HTTPException(status_code=403, detail=f"Access denied inspecting PID {pid}.") from exc

    if _is_protected_process(pid, proc_name):
        raise HTTPException(status_code=403, detail=f"Process '{proc_name}' is a protected Windows process.")

    try:
        proc.terminate()
        try:
            proc.wait(timeout=3.0)
        except psutil.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=2.0)
    except psutil.NoSuchProcess:
        pass
    except psutil.AccessDenied as exc:
        raise HTTPException(status_code=403, detail=f"Permission denied stopping PID {pid}.") from exc

    unregister_owned_process(pid)

    db.add(
        ActivityEvent(
            source_module="monitoring",
            event_type="monitoring.process.stopped",
            severity="warning",
            title=f"Stopped managed process {proc_name} (PID {pid})",
            message=payload.reason or f"User stopped DevStation-owned process '{proc_name}' (PID {pid}).",
            project_id=owned_meta.get("project_id") if isinstance(owned_meta.get("project_id"), int) else None,
            entity_type="process",
            entity_id=str(pid),
            status="stopped",
            details={"pid": pid, "name": proc_name, "label": str(owned_meta.get("label") or "")},
        )
    )
    db.commit()

    return ProcessStopResponse(
        pid=pid,
        name=proc_name,
        stopped=True,
        message=f"Managed process '{proc_name}' (PID {pid}) stopped.",
    )
