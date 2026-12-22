"""Real OS listening port discovery & conflict diagnostics without auto-killing external processes."""

from __future__ import annotations

import socket
from typing import Dict, List, Optional

import psutil
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.project import Project
from src.models.terminal_server import LocalServer
from src.monitoring.process_monitor import list_owned_pids
from src.servers.schemas import ListeningPortSchema, PortConflictDiagnostic

_SYSTEM_NAMES = {
    "system",
    "idle",
    "svchost.exe",
    "services.exe",
    "lsass.exe",
    "csrss.exe",
    "wininit.exe",
    "smss.exe",
}


def _safe_proc_info(pid: Optional[int]) -> tuple[Optional[str], Optional[str]]:
    if not pid or pid <= 0:
        return None, None
    try:
        proc = psutil.Process(pid)
        name = proc.name()
        exe = None
        try:
            exe = proc.exe()
        except (psutil.AccessDenied, psutil.NoSuchProcess):
            exe = None
        return name, exe
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return None, None


def list_listening_ports(db: Optional[Session] = None) -> List[ListeningPortSchema]:
    """Enumerate actual listening TCP/UDP sockets mapped to processes and registered DevStation servers."""
    owned_pids = set(list_owned_pids().keys())
    servers_by_pid: Dict[int, LocalServer] = {}
    servers_by_port: Dict[int, LocalServer] = {}
    project_names: Dict[int, str] = {}

    if db is not None:
        for srv in db.execute(select(LocalServer)).scalars().all():
            if srv.pid and srv.status in {"running", "starting"}:
                servers_by_pid[srv.pid] = srv
            if srv.expected_port and srv.status in {"running", "starting"}:
                servers_by_port[srv.expected_port] = srv
        for proj in db.execute(select(Project)).scalars().all():
            project_names[proj.id] = proj.name

    seen: set[tuple[str, str, int, Optional[int]]] = set()
    results: List[ListeningPortSchema] = []

    try:
        conns = psutil.net_connections(kind="inet")
    except (psutil.AccessDenied, OSError, RuntimeError):
        conns = []

    for conn in conns:
        if not conn.laddr:
            continue
        proto = "TCP" if conn.type == socket.SOCK_STREAM else "UDP"
        # TCP: only include LISTEN sockets; UDP: bound listening sockets without remote address
        if proto == "TCP" and conn.status != psutil.CONN_LISTEN:
            continue
        if proto == "UDP" and conn.raddr:
            continue

        ip = getattr(conn.laddr, "ip", None) or conn.laddr[0]
        port = int(getattr(conn.laddr, "port", None) or conn.laddr[1])
        pid = conn.pid
        key = (proto, str(ip), port, pid)
        if key in seen:
            continue
        seen.add(key)

        proc_name, exe_path = _safe_proc_info(pid)
        srv = servers_by_pid.get(pid) if pid else None
        if srv is None:
            srv = servers_by_port.get(port)
        proj_id = srv.project_id if srv else None
        owned = bool((pid and pid in owned_pids) or (srv and srv.pid and pid == srv.pid))
        is_sys = bool((pid in {0, 4}) or (proc_name and proc_name.lower() in _SYSTEM_NAMES))

        results.append(
            ListeningPortSchema(
                port=port,
                protocol=proto,
                local_address=str(ip),
                pid=pid,
                process_name=proc_name,
                executable_path=exe_path,
                owned_by_devstation=owned,
                associated_server_id=srv.id if srv else None,
                associated_server_name=srv.name if srv else None,
                associated_project_id=proj_id,
                associated_project_name=project_names.get(proj_id) if proj_id else None,
                is_system_process=is_sys,
            )
        )

    results.sort(key=lambda item: (item.port, item.protocol, item.local_address))
    return results


def is_tcp_port_bound(port: int, host: str = "127.0.0.1") -> bool:
    """Return True if binding/connecting shows the TCP port is currently occupied."""
    if not port:
        return False
    for target in (host, "127.0.0.1", "0.0.0.0"):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.settimeout(0.25)
                if sock.connect_ex(("127.0.0.1" if target == "0.0.0.0" else target, port)) == 0:
                    return True
        except OSError:
            pass
    return False


def suggest_available_port(preferred_port: int, host: str = "127.0.0.1") -> int:
    """Probe upwards from preferred_port + 1 for a clean unbound TCP port."""
    start = max(1024, min(preferred_port + 1, 65000))
    for candidate in range(start, min(start + 150, 65535)):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind((host if host not in {"0.0.0.0", "::"} else "127.0.0.1", candidate))
                return candidate
        except OSError:
            continue
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def diagnose_port_conflict(
    db: Optional[Session],
    port: int,
    host: str = "127.0.0.1",
) -> PortConflictDiagnostic:
    """Inspect whether a port is free or occupied and return non-destructive remediation info."""
    listening = [item for item in list_listening_ports(db) if item.port == port and item.protocol == "TCP"]
    in_use = bool(listening) or is_tcp_port_bound(port, host=host)
    if not in_use:
        return PortConflictDiagnostic(
            port=port,
            in_use=False,
            available=True,
            alternative_port=port,
            message=f"Port {port} is available.",
        )

    first = listening[0] if listening else None
    alt = suggest_available_port(port, host=host)
    proc_label = (
        f"{first.process_name} (PID {first.pid})"
        if first and first.process_name and first.pid
        else (f"PID {first.pid}" if first and first.pid else "an active process")
    )
    msg = (
        f"Port {port} is already in use by {proc_label}. "
        f"Use alternative port {alt} or stop the conflicting service manually."
    )
    return PortConflictDiagnostic(
        port=port,
        in_use=True,
        available=False,
        occupying_pid=first.pid if first else None,
        occupying_process=first.process_name if first else None,
        owned_by_devstation=first.owned_by_devstation if first else False,
        associated_server_id=first.associated_server_id if first else None,
        associated_server_name=first.associated_server_name if first else None,
        alternative_port=alt,
        message=msg,
    )
