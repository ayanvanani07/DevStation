"""Development server monitoring adapter backed by real Phase 4 LocalServer state."""

from __future__ import annotations

import logging
import threading
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from database.connection import get_session_factory
from src.models.project import Project
from src.models.terminal_server import LocalServer
from src.monitoring.schemas import ManagedServerSchema, ServerListResponse
from src.servers.server_lifecycle import reconcile_server_states

logger = logging.getLogger("devstation.monitoring.servers")

_SERVER_LOCK = threading.Lock()
_REGISTERED_SERVERS: Dict[str, ManagedServerSchema] = {}


def list_managed_servers(db: Optional[Session] = None) -> ServerListResponse:
    """Return actual managed local servers from SQLite plus any runtime entries."""
    servers_by_id: Dict[str, ManagedServerSchema] = {}

    def _collect(session: Session) -> None:
        reconcile_server_states(session)
        proj_names = {
            p.id: p.name for p in session.execute(select(Project)).scalars().all()
        }
        rows = session.execute(select(LocalServer).order_by(LocalServer.name.asc())).scalars().all()
        for row in rows:
            url = (
                f"http://{row.host}:{row.expected_port}"
                if row.expected_port
                else row.health_check_url
            )
            servers_by_id[str(row.id)] = ManagedServerSchema(
                id=str(row.id),
                name=row.name,
                project_id=row.project_id,
                project_name=proj_names.get(row.project_id) if row.project_id else None,
                host=row.host,
                port=row.expected_port,
                pid=row.pid,
                status=row.status,
                started_at=row.started_at,
                last_health_check_at=row.last_health_check_at,
                health_check_status=row.health_status,
                url=url,
                can_control=True,
            )

    try:
        if db is not None:
            _collect(db)
        else:
            SessionLocal = get_session_factory()
            with SessionLocal() as session:
                _collect(session)
    except Exception as exc:
        logger.debug("Falling back to in-memory server list: %s", exc)

    with _SERVER_LOCK:
        for key, item in _REGISTERED_SERVERS.items():
            servers_by_id.setdefault(key, item)

    servers: List[ManagedServerSchema] = list(servers_by_id.values())
    running = sum(1 for item in servers if item.status == "running")
    message = (
        f"{len(servers)} managed local server(s) registered ({running} running)."
        if servers
        else "Local Server Manager is active. No local servers are registered yet."
    )
    return ServerListResponse(
        phase4_implemented=True,
        status="available",
        message=message,
        total=len(servers),
        running_count=running,
        servers=servers,
    )


def register_server_entry(server: ManagedServerSchema) -> None:
    """Register runtime server status entry."""
    with _SERVER_LOCK:
        _REGISTERED_SERVERS[server.id] = server


def unregister_server_entry(server_id: str) -> None:
    with _SERVER_LOCK:
        _REGISTERED_SERVERS.pop(server_id, None)
