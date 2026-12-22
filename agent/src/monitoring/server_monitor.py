"""Development server monitoring adapter with honest Phase 4 awareness."""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Dict

from src.monitoring.schemas import ManagedServerSchema, ServerListResponse

_SERVER_LOCK = threading.Lock()
_REGISTERED_SERVERS: Dict[str, ManagedServerSchema] = {}


def list_managed_servers() -> ServerListResponse:
    """Return currently registered managed development servers without fabricating Phase 4 entries."""
    with _SERVER_LOCK:
        servers = list(_REGISTERED_SERVERS.values())

    running = sum(1 for item in servers if item.status == "running")
    if servers:
        return ServerListResponse(
            phase4_implemented=True,
            status="available",
            message=f"{len(servers)} managed development server(s) registered.",
            total=len(servers),
            running_count=running,
            servers=servers,
        )

    return ServerListResponse(
        phase4_implemented=False,
        status="not_implemented",
        message=(
            "Phase 4 (Local Server Management & Integrated Terminal) is still Planned. "
            "No managed development servers are running or registered."
        ),
        total=0,
        running_count=0,
        servers=[],
    )


def register_server_entry(server: ManagedServerSchema) -> None:
    """Hook reserved for Phase 4 local server lifecycle integration."""
    with _SERVER_LOCK:
        _REGISTERED_SERVERS[server.id] = server


def unregister_server_entry(server_id: str) -> None:
    with _SERVER_LOCK:
        _REGISTERED_SERVERS.pop(server_id, None)
