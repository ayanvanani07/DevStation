"""Dependency-ordered Server Group orchestration service."""

from __future__ import annotations

import time
from typing import Dict, List

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.terminal_server import LocalServer, ServerGroup, ServerGroupMember
from src.servers.health_checker import check_server_health
from src.servers.port_service import is_tcp_port_bound
from src.servers.schemas import (
    ServerGroupCreate,
    ServerGroupExecutionResult,
    ServerGroupMemberInput,
    ServerGroupMemberSchema,
    ServerGroupSchema,
    ServerGroupUpdate,
    ServerStopRequest,
)
from src.servers.server_lifecycle import start_server, stop_server


def _validate_members(db: Session, members: List[ServerGroupMemberInput]) -> None:
    seen_server_ids: set[int] = set()
    member_ids = {m.server_id for m in members}
    for m in members:
        if m.server_id in seen_server_ids:
            raise HTTPException(status_code=400, detail="Duplicate server in group members.")
        seen_server_ids.add(m.server_id)
        if db.get(LocalServer, m.server_id) is None:
            raise HTTPException(status_code=404, detail=f"Server ID {m.server_id} not found.")
        if m.depends_on_server_id is not None:
            if m.depends_on_server_id == m.server_id:
                raise HTTPException(status_code=400, detail="A server cannot depend on itself.")
            if m.depends_on_server_id not in member_ids:
                raise HTTPException(
                    status_code=400,
                    detail="Dependency server must also be a member of the same server group.",
                )

    # Topological / cycle check
    deps = {m.server_id: m.depends_on_server_id for m in members}
    for start_id in deps:
        visited: set[int] = set()
        curr = deps[start_id]
        while curr is not None:
            if curr == start_id or curr in visited:
                raise HTTPException(status_code=400, detail="Circular dependency detected in server group.")
            visited.add(curr)
            curr = deps.get(curr)


def _topo_sort_members(members: List[ServerGroupMember]) -> List[ServerGroupMember]:
    by_srv = {m.server_id: m for m in members}
    ordered: List[ServerGroupMember] = []
    placed: set[int] = set()
    remaining = sorted(members, key=lambda m: (m.startup_order, m.id))

    while remaining:
        progressed = False
        next_remaining: List[ServerGroupMember] = []
        for m in remaining:
            dep = m.depends_on_server_id
            if dep is None or dep in placed or dep not in by_srv:
                ordered.append(m)
                placed.add(m.server_id)
                progressed = True
            else:
                next_remaining.append(m)
        if not progressed:
            ordered.extend(next_remaining)
            break
        remaining = next_remaining
    return ordered


def _group_to_schema(db: Session, group: ServerGroup) -> ServerGroupSchema:
    servers: Dict[int, LocalServer] = {
        s.id: s for s in db.execute(select(LocalServer)).scalars().all()
    }
    member_schemas: List[ServerGroupMemberSchema] = []
    running = 0
    for m in sorted(group.members, key=lambda x: (x.startup_order, x.id)):
        srv = servers.get(m.server_id)
        dep = servers.get(m.depends_on_server_id) if m.depends_on_server_id else None
        if srv and srv.status == "running":
            running += 1
        member_schemas.append(
            ServerGroupMemberSchema(
                id=m.id,
                server_id=m.server_id,
                server_name=srv.name if srv else f"Server #{m.server_id}",
                server_status=srv.status if srv else "unknown",
                expected_port=srv.expected_port if srv else None,
                startup_order=m.startup_order,
                depends_on_server_id=m.depends_on_server_id,
                depends_on_server_name=dep.name if dep else None,
                wait_for_ready=m.wait_for_ready,
            )
        )
    return ServerGroupSchema(
        id=group.id,
        name=group.name,
        description=group.description,
        project_id=group.project_id,
        workspace_id=group.workspace_id,
        members=member_schemas,
        running_count=running,
        total_count=len(member_schemas),
        created_at=group.created_at,
        updated_at=group.updated_at,
    )


def list_server_groups(db: Session) -> List[ServerGroupSchema]:
    groups = db.execute(select(ServerGroup).order_by(ServerGroup.name.asc())).scalars().all()
    return [_group_to_schema(db, g) for g in groups]


def create_server_group(db: Session, payload: ServerGroupCreate) -> ServerGroupSchema:
    if db.execute(select(ServerGroup).where(ServerGroup.name == payload.name.strip())).scalar_one_or_none():
        raise HTTPException(status_code=409, detail="A server group with this name already exists.")
    _validate_members(db, payload.members)
    group = ServerGroup(
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        project_id=payload.project_id,
        workspace_id=payload.workspace_id,
    )
    db.add(group)
    db.flush()
    for m in payload.members:
        db.add(
            ServerGroupMember(
                group_id=group.id,
                server_id=m.server_id,
                startup_order=m.startup_order,
                depends_on_server_id=m.depends_on_server_id,
                wait_for_ready=m.wait_for_ready,
            )
        )
    db.commit()
    db.refresh(group)
    return _group_to_schema(db, group)


def update_server_group(db: Session, group_id: int, payload: ServerGroupUpdate) -> ServerGroupSchema:
    group = db.get(ServerGroup, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Server group not found.")
    if payload.name is not None:
        group.name = payload.name.strip()
    if payload.description is not None:
        group.description = payload.description.strip() or None
    if payload.project_id is not None:
        group.project_id = payload.project_id
    if payload.workspace_id is not None:
        group.workspace_id = payload.workspace_id
    if payload.members is not None:
        _validate_members(db, payload.members)
        group.members.clear()
        db.flush()
        for m in payload.members:
            group.members.append(
                ServerGroupMember(
                    group_id=group.id,
                    server_id=m.server_id,
                    startup_order=m.startup_order,
                    depends_on_server_id=m.depends_on_server_id,
                    wait_for_ready=m.wait_for_ready,
                )
            )
    db.commit()
    db.refresh(group)
    return _group_to_schema(db, group)


def delete_server_group(db: Session, group_id: int) -> Dict[str, object]:
    group = db.get(ServerGroup, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Server group not found.")
    db.delete(group)
    db.commit()
    return {"deleted": True, "id": group_id}


def _wait_for_server_ready(db: Session, server: LocalServer, timeout_sec: float = 12.0) -> bool:
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        db.refresh(server)
        if server.status != "running":
            return False
        if server.health_check_url or server.expected_port:
            if server.expected_port and is_tcp_port_bound(server.expected_port, host=server.host):
                return True
            result = check_server_health(db, server.id)
            if result.health_status == "healthy":
                return True
        else:
            return True
        time.sleep(0.35)
    return server.status == "running"


def start_server_group(db: Session, group_id: int) -> ServerGroupExecutionResult:
    group = db.get(ServerGroup, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Server group not found.")

    ordered = _topo_sort_members(list(group.members))
    started: List[str] = []
    skipped: List[str] = []
    failed_name: str | None = None
    error_msg: str | None = None

    for idx, member in enumerate(ordered):
        srv = db.get(LocalServer, member.server_id)
        if srv is None:
            continue
        if member.depends_on_server_id is not None:
            dep = db.get(LocalServer, member.depends_on_server_id)
            if dep is None or dep.status != "running":
                failed_name = srv.name
                error_msg = f"Required dependency '{dep.name if dep else member.depends_on_server_id}' is not running."
                skipped = [
                    (db.get(LocalServer, rem.server_id).name if db.get(LocalServer, rem.server_id) else f"#{rem.server_id}")
                    for rem in ordered[idx + 1 :]
                ]
                break

        try:
            if srv.status != "running":
                start_server(db, srv.id)
                started.append(srv.name)
            if member.wait_for_ready:
                ready = _wait_for_server_ready(db, srv, timeout_sec=10.0)
                if not ready:
                    failed_name = srv.name
                    error_msg = f"Server '{srv.name}' did not remain healthy/running during readiness check."
                    skipped = [
                        (db.get(LocalServer, rem.server_id).name if db.get(LocalServer, rem.server_id) else f"#{rem.server_id}")
                        for rem in ordered[idx + 1 :]
                    ]
                    break
        except HTTPException as exc:
            failed_name = srv.name
            error_msg = str(exc.detail)
            skipped = [
                (db.get(LocalServer, rem.server_id).name if db.get(LocalServer, rem.server_id) else f"#{rem.server_id}")
                for rem in ordered[idx + 1 :]
            ]
            break

    return ServerGroupExecutionResult(
        group_id=group.id,
        group_name=group.name,
        action="start",
        started_servers=started,
        skipped_servers=skipped,
        failed_server=failed_name,
        error=error_msg,
        success=failed_name is None,
    )


def stop_server_group(db: Session, group_id: int) -> ServerGroupExecutionResult:
    group = db.get(ServerGroup, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Server group not found.")

    ordered = list(reversed(_topo_sort_members(list(group.members))))
    stopped: List[str] = []
    for member in ordered:
        srv = db.get(LocalServer, member.server_id)
        if srv is not None and srv.status in {"running", "starting"}:
            stop_server(db, srv.id, ServerStopRequest(force=False))
            stopped.append(srv.name)

    return ServerGroupExecutionResult(
        group_id=group.id,
        group_name=group.name,
        action="stop",
        stopped_servers=stopped,
        success=True,
    )
