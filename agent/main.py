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
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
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
from src.security.auth_service import authenticate_websocket, enforce_http_policy

logger = logging.getLogger("devstation.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize logging, runtime data directory, SQLite schema, and session record."""
    settings.ensure_directories()
    configure_logging(settings.resolved_log_dir, settings.log_level)
    init_database()

    session_id = str(uuid.uuid4())
    app.state.session_id = session_id

    SessionLocal = get_session_factory()
    with SessionLocal() as db:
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
    try:
        yield
    finally:
        monitoring_collector.stop()
        workflow_scheduler.stop()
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

    @app.middleware("http")
    async def security_policy_middleware(request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > MAX_REQUEST_BODY_BYTES:
                    return JSONResponse(
                        status_code=413,
                        content={
                            "error": {
                                "code": "payload_too_large",
                                "message": "Request payload exceeds the 10 MB safety limit.",
                            }
                        },
                    )
            except ValueError:
                pass
        try:
            enforce_http_policy(request)
        except HTTPException as exc:
            return JSONResponse(
                status_code=exc.status_code,
                content={
                    "error": {
                        "code": "http_error",
                        "message": str(exc.detail),
                    }
                },
            )
        return await call_next(request)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.effective_cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Content-Type",
            "Authorization",
            "X-Requested-With",
            "X-DevStation-Desktop-Token",
            "X-DevStation-Client",
            "X-CSRF-Token",
            "X-Pairing-Claim-Secret",
        ],
    )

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
