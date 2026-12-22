"""FastAPI routes for Local Servers, Auto-Discovery, Health Checks, Logs, and Server Groups."""

from __future__ import annotations

import asyncio
import json
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse, StreamingResponse
from sqlalchemy.orm import Session

from database.connection import get_db
from src.models.terminal_server import LocalServer
from src.servers import server_group_service, server_lifecycle
from src.servers.health_checker import check_server_health
from src.servers.log_service import server_log_manager
from src.servers.schemas import (
    DiscoveredServerCandidate,
    LocalServerCreate,
    LocalServerSchema,
    LocalServerUpdate,
    ServerGroupCreate,
    ServerGroupExecutionResult,
    ServerGroupSchema,
    ServerGroupUpdate,
    ServerHealthCheckResult,
    ServerLogResponse,
    ServerStartRequest,
    ServerStopRequest,
)
from src.servers.server_discovery import discover_servers_for_projects

router = APIRouter(tags=["servers"])


@router.get("/servers", response_model=List[LocalServerSchema])
def list_servers(
    project_id: Optional[int] = Query(default=None),
    workspace_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[LocalServerSchema]:
    return server_lifecycle.list_servers(db, project_id=project_id, workspace_id=workspace_id)


@router.post("/servers", response_model=LocalServerSchema, status_code=201)
def create_server(
    payload: LocalServerCreate,
    db: Session = Depends(get_db),
) -> LocalServerSchema:
    return server_lifecycle.create_server(db, payload)


@router.get("/servers/discover", response_model=List[DiscoveredServerCandidate])
def discover_servers(
    project_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[DiscoveredServerCandidate]:
    return discover_servers_for_projects(db, project_id=project_id)


@router.get("/servers/{server_id}", response_model=LocalServerSchema)
def get_server(server_id: int, db: Session = Depends(get_db)) -> LocalServerSchema:
    return server_lifecycle.get_server(db, server_id)


@router.patch("/servers/{server_id}", response_model=LocalServerSchema)
def update_server(
    server_id: int,
    payload: LocalServerUpdate,
    db: Session = Depends(get_db),
) -> LocalServerSchema:
    return server_lifecycle.update_server(db, server_id, payload)


@router.delete("/servers/{server_id}")
def delete_server(server_id: int, db: Session = Depends(get_db)) -> dict:
    return server_lifecycle.delete_server(db, server_id)


@router.post("/servers/{server_id}/start", response_model=LocalServerSchema)
def start_server(
    server_id: int,
    payload: Optional[ServerStartRequest] = None,
    db: Session = Depends(get_db),
) -> LocalServerSchema:
    return server_lifecycle.start_server(db, server_id, payload=payload)


@router.post("/servers/{server_id}/stop", response_model=LocalServerSchema)
def stop_server(
    server_id: int,
    payload: Optional[ServerStopRequest] = None,
    db: Session = Depends(get_db),
) -> LocalServerSchema:
    return server_lifecycle.stop_server(db, server_id, payload=payload)


@router.post("/servers/{server_id}/restart", response_model=LocalServerSchema)
def restart_server(
    server_id: int,
    payload: Optional[ServerStartRequest] = None,
    db: Session = Depends(get_db),
) -> LocalServerSchema:
    return server_lifecycle.restart_server(db, server_id, payload=payload)


@router.post("/servers/{server_id}/health-check", response_model=ServerHealthCheckResult)
def trigger_health_check(server_id: int, db: Session = Depends(get_db)) -> ServerHealthCheckResult:
    return check_server_health(db, server_id)


@router.get("/servers/{server_id}/logs", response_model=ServerLogResponse)
def get_server_logs(
    server_id: int,
    limit: int = Query(default=200, ge=1, le=1000),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> ServerLogResponse:
    row = db.get(LocalServer, server_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Local server not found.")
    lines, total = server_log_manager.tail(server_id, limit=limit, search=search)
    return ServerLogResponse(
        server_id=row.id,
        server_name=row.name,
        log_file_path=str(server_log_manager.log_path_for(row.id)),
        total_lines=total,
        returned_lines=len(lines),
        lines=lines,
    )


@router.get("/servers/{server_id}/logs/export", response_class=PlainTextResponse)
def export_server_logs(server_id: int, db: Session = Depends(get_db)) -> PlainTextResponse:
    row = db.get(LocalServer, server_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Local server not found.")
    text = server_log_manager.export_text(server_id)
    return PlainTextResponse(
        content=text,
        headers={"Content-Disposition": f'attachment; filename="server_{server_id}.log"'},
    )


@router.get("/servers/{server_id}/logs/stream")
async def stream_server_logs(server_id: int, db: Session = Depends(get_db)) -> StreamingResponse:
    row = db.get(LocalServer, server_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Local server not found.")
    loop = asyncio.get_running_loop()
    queue = server_log_manager.subscribe(server_id, loop)

    async def _gen():
        try:
            initial, _ = server_log_manager.tail(server_id, limit=50)
            for line in initial:
                yield f"data: {json.dumps({'line': line})}\n\n"
            while True:
                try:
                    line = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {json.dumps({'line': line})}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            server_log_manager.unsubscribe(server_id, loop, queue)

    return StreamingResponse(_gen(), media_type="text/event-stream")


# --- Server Groups ---

@router.get("/server-groups", response_model=List[ServerGroupSchema])
def list_server_groups(db: Session = Depends(get_db)) -> List[ServerGroupSchema]:
    return server_group_service.list_server_groups(db)


@router.post("/server-groups", response_model=ServerGroupSchema, status_code=201)
def create_server_group(
    payload: ServerGroupCreate,
    db: Session = Depends(get_db),
) -> ServerGroupSchema:
    return server_group_service.create_server_group(db, payload)


@router.patch("/server-groups/{group_id}", response_model=ServerGroupSchema)
def update_server_group(
    group_id: int,
    payload: ServerGroupUpdate,
    db: Session = Depends(get_db),
) -> ServerGroupSchema:
    return server_group_service.update_server_group(db, group_id, payload)


@router.delete("/server-groups/{group_id}")
def delete_server_group(group_id: int, db: Session = Depends(get_db)) -> dict:
    return server_group_service.delete_server_group(db, group_id)


@router.post("/server-groups/{group_id}/start", response_model=ServerGroupExecutionResult)
def start_server_group(group_id: int, db: Session = Depends(get_db)) -> ServerGroupExecutionResult:
    return server_group_service.start_server_group(db, group_id)


@router.post("/server-groups/{group_id}/stop", response_model=ServerGroupExecutionResult)
def stop_server_group(group_id: int, db: Session = Depends(get_db)) -> ServerGroupExecutionResult:
    return server_group_service.stop_server_group(db, group_id)
