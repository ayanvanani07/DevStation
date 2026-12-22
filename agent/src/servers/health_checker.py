"""Periodic and on-demand HTTP/HTTPS/TCP health checks for running local servers."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import logging
import socket
import time
from typing import Optional

import httpx
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from database.connection import get_session_factory
from src.core.ws_events import ws_event_hub
from src.models.terminal_server import LocalServer
from src.monitoring.alert_service import auto_resolve_by_dedupe_key, upsert_alert
from src.servers.schemas import ServerHealthCheckResult

logger = logging.getLogger("devstation.servers.health")


def check_server_health(db: Session, server_id: int) -> ServerHealthCheckResult:
    row = db.get(LocalServer, server_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Local server not found.")

    now_dt = datetime.now(timezone.utc)
    if row.status != "running":
        row.health_status = "unknown"
        row.last_health_check_at = now_dt
        db.commit()
        return ServerHealthCheckResult(
            server_id=row.id,
            server_name=row.name,
            health_status="unknown",
            checked_at=now_dt,
            message=f"Server is '{row.status}', health check skipped.",
        )

    check_type = (row.health_check_type or "http").lower()
    if check_type == "none":
        row.health_status = "healthy"
        row.last_health_check_at = now_dt
        row.last_healthy_at = now_dt
        db.commit()
        return ServerHealthCheckResult(
            server_id=row.id,
            server_name=row.name,
            health_status="healthy",
            checked_at=now_dt,
            message="Health checks disabled; running process verified.",
        )

    start_ts = time.perf_counter()
    ok = False
    status_code: Optional[int] = None
    msg = ""

    if check_type == "tcp" or (not row.health_check_url and row.expected_port):
        port = row.expected_port
        host = row.host if row.host not in {"0.0.0.0", "::"} else "127.0.0.1"
        if not port:
            row.health_status = "unknown"
            row.last_health_check_at = now_dt
            db.commit()
            return ServerHealthCheckResult(
                server_id=row.id,
                server_name=row.name,
                health_status="unknown",
                checked_at=now_dt,
                message="No expected_port or health_check_url configured.",
            )
        try:
            with socket.create_connection((host, port), timeout=float(row.health_timeout_seconds)):
                ok = True
                msg = f"TCP port {host}:{port} reachable."
        except OSError as exc:
            msg = f"TCP connection failed on {host}:{port}: {exc}"
    else:
        url = row.health_check_url or f"http://127.0.0.1:{row.expected_port}/"
        try:
            with httpx.Client(timeout=float(row.health_timeout_seconds), follow_redirects=True) as client:
                resp = client.get(url)
                status_code = resp.status_code
                if resp.status_code == row.expected_status_code or (row.expected_status_code == 200 and 200 <= resp.status_code < 400):
                    ok = True
                    msg = f"HTTP {resp.status_code} from {url}"
                else:
                    msg = f"Unexpected HTTP status {resp.status_code} (expected {row.expected_status_code})."
        except httpx.HTTPError as exc:
            msg = f"HTTP check failed for {url}: {exc}"

    elapsed_ms = round((time.perf_counter() - start_ts) * 1000.0, 1)
    previous_health = row.health_status
    row.last_health_check_at = now_dt
    row.last_response_time_ms = elapsed_ms

    if ok:
        row.consecutive_failures = 0
        row.health_status = "healthy"
        row.last_healthy_at = now_dt
        db.commit()
        if previous_health in {"degraded", "unhealthy"}:
            auto_resolve_by_dedupe_key(db, f"server:health:{row.id}")
            ws_event_hub.publish(
                "server.health.recovered",
                {"server_id": row.id, "name": row.name, "response_time_ms": elapsed_ms},
            )
    else:
        row.consecutive_failures += 1
        row.health_status = "unhealthy" if row.consecutive_failures >= row.failure_threshold else "degraded"
        db.commit()
        if row.health_status == "unhealthy":
            upsert_alert(
                db,
                dedupe_key=f"server:health:{row.id}",
                source_module="servers",
                category="server",
                severity="warning",
                title=f"Server health check failing: {row.name}",
                message=msg,
                project_id=row.project_id,
                entity_type="local_server",
                entity_id=str(row.id),
                details={"server_id": row.id, "consecutive_failures": row.consecutive_failures},
            )
            ws_event_hub.publish(
                "server.health.unhealthy",
                {"server_id": row.id, "name": row.name, "message": msg, "failures": row.consecutive_failures},
            )

    return ServerHealthCheckResult(
        server_id=row.id,
        server_name=row.name,
        health_status=row.health_status,
        checked_at=now_dt,
        response_time_ms=elapsed_ms,
        status_code=status_code,
        message=msg,
    )


class ServerHealthMonitor:
    """Lightweight periodic checker for running servers due for health polling."""

    def __init__(self) -> None:
        self._task: Optional[asyncio.Task[None]] = None
        self._stop_event: Optional[asyncio.Event] = None

    def start(self) -> None:
        if self._task is not None and not self._task.done():
            return
        self._stop_event = asyncio.Event()
        self._task = asyncio.create_task(self._loop(), name="devstation-server-health-monitor")

    def stop(self) -> None:
        if self._stop_event is not None:
            self._stop_event.set()
        if self._task is not None and not self._task.done():
            self._task.cancel()
        self._task = None

    async def _loop(self) -> None:
        assert self._stop_event is not None
        while not self._stop_event.is_set():
            try:
                await asyncio.to_thread(self._poll_due_servers)
            except asyncio.CancelledError:
                break
            except Exception as exc:  # pragma: no cover - defensive background guard
                logger.debug("Server health monitor iteration error: %s", exc)
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=5.0)
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break

    @staticmethod
    def _poll_due_servers() -> None:
        SessionLocal = get_session_factory()
        with SessionLocal() as db:
            running = (
                db.execute(select(LocalServer).where(LocalServer.status == "running"))
                .scalars()
                .all()
            )
            now_ts = datetime.now(timezone.utc)
            due_ids: list[int] = []
            for srv in running:
                if (srv.health_check_type or "http") == "none":
                    continue
                if srv.last_health_check_at is None:
                    due_ids.append(srv.id)
                else:
                    last_dt = (
                        srv.last_health_check_at
                        if srv.last_health_check_at.tzinfo
                        else srv.last_health_check_at.replace(tzinfo=timezone.utc)
                    )
                    if (now_ts - last_dt).total_seconds() >= max(5, srv.health_interval_seconds):
                        due_ids.append(srv.id)
            for sid in due_ids:
                check_server_health(db, sid)


server_health_monitor = ServerHealthMonitor()
