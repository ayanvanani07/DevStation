"""DevStation local FastAPI agent entrypoint."""

import asyncio
import logging
import os
import uuid
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from database.connection import get_session_factory, init_database
from src.core.exceptions import register_exception_handlers
from src.core.logging import configure_logging
from src.core.ws_events import ws_event_hub
from src.automation.scheduler import workflow_scheduler
from src.models.system import AgentSession
from src.monitoring import monitoring_collector
from src.routes import api_router

logger = logging.getLogger("devstation.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize logging, runtime data directory, SQLite schema, and session record."""
    settings.ensure_directories()
    configure_logging(settings.log_dir, settings.log_level)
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
        "DevStation Agent v%s started on http://%s:%s (db=%s)",
        settings.app_version,
        settings.host,
        settings.port,
        settings.resolved_db_path,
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
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Requested-With"],
    )

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_prefix)

    @app.get("/", summary="Root service probe")
    async def root() -> dict:
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "api_prefix": settings.api_prefix,
            "ws_events": f"{settings.ws_prefix}/events",
        }

    @app.websocket(f"{settings.ws_prefix}/events")
    async def events_websocket(websocket: WebSocket) -> None:
        """Authenticated/local WebSocket event stream for live agent status and quality events."""
        await websocket.accept()
        loop = asyncio.get_running_loop()
        queue = ws_event_hub.subscribe(loop)
        await websocket.send_json(
            {
                "type": "agent.connected",
                "version": settings.app_version,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

        async def _forward_events() -> None:
            while True:
                event = await queue.get()
                await websocket.send_json(event)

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


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=False,
        log_level=settings.log_level.lower(),
    )
