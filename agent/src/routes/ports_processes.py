"""FastAPI routes for Ports Inspection, Conflict Diagnostics & Safe Process Controls."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from database.connection import get_db
from src.monitoring import process_monitor
from src.monitoring.schemas import ProcessListResponse, ProcessStopRequest, ProcessStopResponse
from src.servers.port_service import diagnose_port_conflict, list_listening_ports
from src.servers.schemas import ListeningPortSchema, PortConflictDiagnostic

router = APIRouter(tags=["ports-processes"])


@router.get("/ports", response_model=List[ListeningPortSchema])
def list_ports(
    owned_only: bool = Query(default=False),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[ListeningPortSchema]:
    items = list_listening_ports(db)
    if owned_only:
        items = [p for p in items if p.owned_by_devstation]
    if search:
        q = search.strip().lower()
        items = [
            p
            for p in items
            if q in str(p.port)
            or (p.process_name and q in p.process_name.lower())
            or (p.associated_server_name and q in p.associated_server_name.lower())
            or (p.associated_project_name and q in p.associated_project_name.lower())
        ]
    return items


@router.get("/ports/{port}/check", response_model=PortConflictDiagnostic)
def check_port(
    port: int,
    host: str = Query(default="127.0.0.1"),
    db: Session = Depends(get_db),
) -> PortConflictDiagnostic:
    return diagnose_port_conflict(db, port=port, host=host)


@router.get("/processes", response_model=ProcessListResponse)
def list_processes(
    category: str = Query(default="all"),
    search: Optional[str] = Query(default=None),
    sort_by: str = Query(default="cpu"),
    limit: int = Query(default=100, ge=1, le=300),
    db: Session = Depends(get_db),
) -> ProcessListResponse:
    return process_monitor.list_processes(
        db,
        category=category,
        search=search,
        sort_by=sort_by,
        limit=limit,
        include_details=True,
    )


@router.post("/processes/{pid}/stop", response_model=ProcessStopResponse)
def stop_owned_process(
    pid: int,
    payload: ProcessStopRequest,
    db: Session = Depends(get_db),
) -> ProcessStopResponse:
    return process_monitor.stop_managed_process(db, pid, payload)
