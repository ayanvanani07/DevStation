"""DevStation local FastAPI agent entrypoint."""

import asyncio
import json
import logging
import os
import sys
import uuid
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone

import uvicorn
from fastapi import FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse

from config import settings
from database.connection import get_session_factory, init_database
from src.automation.scheduler import workflow_scheduler
from src.core.exceptions import register_exception_handlers
from src.core.logging import configure_logging
from src.core.ws_events import ws_event_hub
from src.models.system import AgentSession
from src.monitoring import monitoring_collector
from src.routes import api_router
from src.security.auth_service import (
    authenticate_websocket,
    enforce_http_policy,
    is_origin_allowed,
    load_persisted_network_settings,
)
from src.servers.health_checker import server_health_monitor
from src.servers.server_lifecycle import managed_server_registry, reconcile_server_states
from src.terminal.pty_session import pty_session_registry
from src.terminal.terminal_service import reconcile_terminal_sessions

logger = logging.getLogger("devstation.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize logging, config validation, SQLite schema, and session record."""
    settings.validate_startup_config()
    settings.ensure_directories()
    configure_logging(settings.resolved_log_dir, settings.log_level)
    init_database()

    session_id = str(uuid.uuid4())
    app.state.session_id = session_id

    SessionLocal = get_session_factory()
    with SessionLocal() as db:
        load_persisted_network_settings(db)
        reconcile_terminal_sessions(db)
        reconcile_server_states(db)
        db.add(
            AgentSession(
                session_id=session_id,
                host=settings.host,
                port=settings.port,
                pid=os.getpid(),
                status="running",
            )
        )
        db.commit()

    logger.info(
        "DevStation Agent v%s started on http://%s:%s (db=%s, auth=%s)",
        settings.app_version,
        settings.host,
        settings.port,
        settings.resolved_db_path,
        settings.require_auth,
    )

    workflow_scheduler.start()
    monitoring_collector.start()
    server_health_monitor.start()
    try:
        yield
    finally:
        server_health_monitor.stop()
        monitoring_collector.stop()
        workflow_scheduler.stop()
        pty_session_registry.shutdown_all()
        managed_server_registry.shutdown_all()
        try:
            with SessionLocal() as db:
                record = (
                    db.query(AgentSession)
                    .filter(AgentSession.session_id == session_id)
                    .first()
                )
                if record is not None:
                    record.status = "stopped"
                    record.ended_at = datetime.now(timezone.utc)
                    db.commit()
        except Exception as exc:  # pragma: no cover - defensive shutdown
            logger.warning("Failed to finalize agent session record: %s", exc)
        logger.info("DevStation Agent stopped.")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        docs_url="/docs" if settings.env != "production" else None,
        redoc_url="/redoc" if settings.env != "production" else None,
        lifespan=lifespan,
    )

    MAX_REQUEST_BODY_BYTES = 10 * 1024 * 1024  # 10 MB ingress limit
    ALLOWED_METHODS_STR = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
    ALLOWED_HEADERS_STR = (
        "Content-Type, Authorization, X-Requested-With, "
        "X-DevStation-Desktop-Token, X-DevStation-Client, "
        "X-CSRF-Token, X-Pairing-Claim-Secret"
    )

    def _attach_cors_headers(resp: Response, origin: str | None) -> Response:
        if origin and is_origin_allowed(origin):
            resp.headers["Access-Control-Allow-Origin"] = origin.strip().rstrip("/")
            resp.headers["Access-Control-Allow-Credentials"] = "true"
            resp.headers["Access-Control-Expose-Headers"] = "Content-Disposition"
            vary = resp.headers.get("Vary", "")
            if "Origin" not in vary:
                resp.headers["Vary"] = f"{vary}, Origin".strip(", ")
        return resp

    @app.middleware("http")
    async def security_policy_middleware(request: Request, call_next):
        origin = request.headers.get("Origin")

        if request.method.upper() == "OPTIONS":
            if not is_origin_allowed(origin):
                return JSONResponse(
                    status_code=403,
                    content={
                        "error": {
                            "code": "http_error",
                            "message": f"Origin '{origin}' rejected.",
                        }
                    },
                )
            preflight = Response(status_code=204)
            preflight.headers["Access-Control-Allow-Methods"] = ALLOWED_METHODS_STR
            preflight.headers["Access-Control-Allow-Headers"] = ALLOWED_HEADERS_STR
            preflight.headers["Access-Control-Max-Age"] = "600"
            return _attach_cors_headers(preflight, origin)

        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > MAX_REQUEST_BODY_BYTES:
                    err_resp = JSONResponse(
                        status_code=413,
                        content={
                            "error": {
                                "code": "payload_too_large",
                                "message": "Request payload exceeds the 10 MB safety limit.",
                            }
                        },
                    )
                    return _attach_cors_headers(err_resp, origin)
            except ValueError:
                pass
        try:
            enforce_http_policy(request)
        except HTTPException as exc:
            err_resp = JSONResponse(
                status_code=exc.status_code,
                content={
                    "error": {
                        "code": "http_error",
                        "message": str(exc.detail),
                    }
                },
            )
            return _attach_cors_headers(err_resp, origin)

        response = await call_next(request)
        return _attach_cors_headers(response, origin)

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_prefix)

    @app.get("/", summary="Root service probe")
    async def root() -> dict:
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "api_version": settings.api_version,
            "schema_version": settings.schema_version,
            "api_prefix": settings.api_prefix,
            "ws_events": f"{settings.ws_prefix}/events",
        }

    @app.websocket(f"{settings.ws_prefix}/events")
    async def events_websocket(websocket: WebSocket) -> None:
        """Authenticated WebSocket event stream for live agent status and operational telemetry."""
        try:
            principal = authenticate_websocket(websocket)
            await websocket.accept()
        except HTTPException as exc:
            if exc.status_code == 401:
                await websocket.accept()
                await websocket.send_json({"type": "auth.required"})
                try:
                    raw = await asyncio.wait_for(websocket.receive_text(), timeout=5.0)
                    data = json.loads(raw)
                    if not isinstance(data, dict) or data.get("type") != "auth" or not data.get("token"):
                        raise ValueError("Missing auth frame")
                    principal = authenticate_websocket(websocket, initial_auth_token=str(data["token"]))
                except Exception:
                    await websocket.close(code=4001, reason="Authentication failed")
                    return
            else:
                await websocket.close(code=4003, reason=str(exc.detail))
                return

        loop = asyncio.get_running_loop()
        queue = ws_event_hub.subscribe(
            loop,
            device_id=principal.device_id,
            session_jti=principal.session_jti,
            websocket=websocket,
        )
        await websocket.send_json(
            {
                "type": "agent.connected",
                "version": settings.app_version,
                "device_id": principal.device_id,
                "client_context": principal.client_context,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

        async def _forward_events() -> None:
            try:
                while True:
                    event = await queue.get()
                    await websocket.send_json(event)
            except (WebSocketDisconnect, RuntimeError):
                return

        forward_task = asyncio.create_task(_forward_events())
        try:
            while True:
                message = await websocket.receive_text()
                if message == "ping":
                    await websocket.send_json(
                        {
                            "type": "pong",
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                    )
        except WebSocketDisconnect:
            logger.debug("WebSocket client disconnected from %s/events", settings.ws_prefix)
        finally:
            forward_task.cancel()
            with suppress(asyncio.CancelledError):
                await forward_task
            ws_event_hub.unsubscribe(queue)

    @app.websocket(f"{settings.ws_prefix}/terminal/{{session_uid}}")
    async def terminal_websocket(websocket: WebSocket, session_uid: str) -> None:
        """Interactive PTY WebSocket stream for a single live DevStation terminal session."""
        try:
            principal = authenticate_websocket(websocket)
            await websocket.accept()
        except HTTPException as exc:
            if exc.status_code == 401:
                await websocket.accept()
                await websocket.send_json({"type": "auth.required"})
                try:
                    raw = await asyncio.wait_for(websocket.receive_text(), timeout=5.0)
                    data = json.loads(raw)
                    if not isinstance(data, dict) or data.get("type") != "auth" or not data.get("token"):
                        raise ValueError("Missing auth frame")
                    principal = authenticate_websocket(websocket, initial_auth_token=str(data["token"]))
                except Exception:
                    await websocket.close(code=4001, reason="Authentication failed")
                    return
            else:
                await websocket.close(code=4003, reason=str(exc.detail))
                return

        if not (
            principal.is_desktop
            or "terminal.read" in principal.scopes
            or "terminal.execute" in principal.scopes
        ):
            await websocket.send_json({"type": "error", "message": "Missing terminal.read or terminal.execute scope."})
            await websocket.close(code=4003, reason="Forbidden")
            return

        live = pty_session_registry.get(session_uid)
        if live is None:
            await websocket.send_json({"type": "error", "message": "Terminal session is not active."})
            await websocket.close(code=4404, reason="Terminal session not found")
            return

        loop = asyncio.get_running_loop()
        queue = live.subscribe(loop)
        await websocket.send_json(
            {
                "type": "terminal.ready",
                "session_uid": session_uid,
                "pty_backend": live.pty_backend,
                "pid": live.pid,
                "cols": live.cols,
                "rows": live.rows,
            }
        )
        history_buf = live.recent_output()
        if history_buf:
            await websocket.send_json({"type": "output", "data": history_buf})

        async def _forward_pty() -> None:
            try:
                while True:
                    evt = await queue.get()
                    await websocket.send_json(evt)
            except (WebSocketDisconnect, RuntimeError):
                return

        forward_task = asyncio.create_task(_forward_pty())
        try:
            while True:
                raw_msg = await websocket.receive_text()
                if raw_msg == "ping":
                    await websocket.send_json({"type": "pong"})
                    continue
                try:
                    msg = json.loads(raw_msg)
                except ValueError:
                    continue
                if not isinstance(msg, dict):
                    continue
                mtype = msg.get("type")
                if not (principal.is_desktop or "terminal.execute" in principal.scopes):
                    await websocket.send_json({"type": "error", "message": "Read-only client cannot write terminal input."})
                    continue
                if mtype == "input" and isinstance(msg.get("data"), str):
                    if live.is_alive():
                        live.write_input(msg["data"])
                elif mtype == "resize":
                    cols = int(msg.get("cols") or live.cols)
                    rows = int(msg.get("rows") or live.rows)
                    live.resize(max(20, min(cols, 400)), max(5, min(rows, 160)))
                elif mtype == "signal" and msg.get("signal") == "SIGINT":
                    live.send_interrupt()
        except WebSocketDisconnect:
            logger.debug("Terminal WebSocket client disconnected (%s)", session_uid)
        finally:
            forward_task.cancel()
            with suppress(asyncio.CancelledError):
                await forward_task
            live.unsubscribe(loop, queue)

    return app


app = create_app()


def _ensure_frozen_sys_path() -> None:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        meipass = str(getattr(sys, "_MEIPASS"))
        if meipass not in sys.path:
            sys.path.insert(0, meipass)


if __name__ == "__main__":
    _ensure_frozen_sys_path()
    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        reload=False,
    )
