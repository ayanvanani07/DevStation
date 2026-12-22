"""Controlled DevStation AI Tool Registry & Scoped Approval Execution."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.ai.context_service import is_sensitive_or_excluded_path, redact_ai_secrets
from src.ai.editing_service import apply_approved_file_edit
from src.ai.schemas import AIApprovalSchema, AIToolDefinitionSchema
from src.models.ai_assistant import AIApprovalRequest
from src.models.api_workbench import ApiCollection
from src.models.automation import AutomationWorkflow
from src.models.database_manager import DatabaseConnection
from src.models.project import Project
from src.models.quality import TestRun
from src.models.repository import Repository
from src.models.terminal_server import LocalServer, ServerGroup
from src.monitoring.event_registry import record_activity_event
from src.servers import server_lifecycle
from src.servers.log_service import server_log_manager
from src.services import git_service
from src.terminal import terminal_service
from src.utils.path_security import PathValidationError, resolve_safe_subpath

_TOOLS: Dict[str, AIToolDefinitionSchema] = {
    "projects.list": AIToolDefinitionSchema(
        tool_id="projects.list",
        category="projects",
        description="List registered DevStation projects and detected stacks.",
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "properties": {}},
    ),
    "projects.read_file": AIToolDefinitionSchema(
        tool_id="projects.read_file",
        category="projects",
        description="Read an approved non-sensitive file inside a registered DevStation project root.",
        requires_approval=False,
        read_only=True,
        parameters_schema={
            "type": "object",
            "required": ["project_id", "relative_path"],
            "properties": {
                "project_id": {"type": "integer"},
                "relative_path": {"type": "string"},
            },
        },
    ),
    "projects.search": AIToolDefinitionSchema(
        tool_id="projects.search",
        category="projects",
        description="Search non-secret text files inside a registered DevStation project root.",
        requires_approval=False,
        read_only=True,
        parameters_schema={
            "type": "object",
            "required": ["project_id", "query"],
            "properties": {
                "project_id": {"type": "integer"},
                "query": {"type": "string"},
            },
        },
    ),
    "git.status": AIToolDefinitionSchema(
        tool_id="git.status",
        category="git",
        description="Inspect working tree status for a registered Git repository.",
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "required": ["repository_id"], "properties": {"repository_id": {"type": "integer"}}},
    ),
    "git.diff": AIToolDefinitionSchema(
        tool_id="git.diff",
        category="git",
        description="Inspect bounded Git diff for a registered repository.",
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "required": ["repository_id"], "properties": {"repository_id": {"type": "integer"}, "staged": {"type": "boolean"}}},
    ),
    "servers.list": AIToolDefinitionSchema(
        tool_id="servers.list",
        category="servers",
        description="List registered local development servers and current status.",
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "properties": {}},
    ),
    "servers.logs": AIToolDefinitionSchema(
        tool_id="servers.logs",
        category="servers",
        description="Tail recent bounded logs for a registered local server.",
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "required": ["server_id"], "properties": {"server_id": {"type": "integer"}, "limit": {"type": "integer"}}},
    ),
    "servers.start": AIToolDefinitionSchema(
        tool_id="servers.start",
        category="servers",
        description="Request starting a registered DevStation local server (approval required).",
        requires_approval=True,
        read_only=False,
        parameters_schema={"type": "object", "required": ["server_id"], "properties": {"server_id": {"type": "integer"}}},
    ),
    "servers.stop": AIToolDefinitionSchema(
        tool_id="servers.stop",
        category="servers",
        description="Request stopping a running DevStation local server (approval required).",
        requires_approval=True,
        read_only=False,
        parameters_schema={"type": "object", "required": ["server_id"], "properties": {"server_id": {"type": "integer"}}},
    ),
    "terminal.list_sessions": AIToolDefinitionSchema(
        tool_id="terminal.list_sessions",
        category="terminal",
        description="List active DevStation terminal sessions.",
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "properties": {}},
    ),
    "terminal.execute": AIToolDefinitionSchema(
        tool_id="terminal.execute",
        category="terminal",
        description="Send a command to an active DevStation terminal session (approval required).",
        requires_approval=True,
        read_only=False,
        parameters_schema={
            "type": "object",
            "required": ["session_uid", "command"],
            "properties": {"session_uid": {"type": "string"}, "command": {"type": "string"}},
        },
    ),
    "testing.list_runs": AIToolDefinitionSchema(
        tool_id="testing.list_runs",
        category="testing",
        description="List recent test execution reports.",
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "properties": {"project_id": {"type": "integer"}}},
    ),
    "databases.list_connections": AIToolDefinitionSchema(
        tool_id="databases.list_connections",
        category="databases",
        description="List configured database connections (never exposes secrets).",
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "properties": {}},
    ),
    "api.list_collections": AIToolDefinitionSchema(
        tool_id="api.list_collections",
        category="api",
        description="List API Workbench collection names.",
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "properties": {}},
    ),
    "automation.list_workflows": AIToolDefinitionSchema(
        tool_id="automation.list_workflows",
        category="automation",
        description="List DevStation automation workflows.",
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "properties": {}},
    ),
}


def list_registered_tools() -> List[AIToolDefinitionSchema]:
    return list(_TOOLS.values())


def _run_read_only_tool(db: Session, tool_id: str, args: Dict[str, Any]) -> Dict[str, Any]:
    if tool_id == "projects.list":
        rows = db.execute(select(Project).order_by(Project.name.asc())).scalars().all()
        return {
            "projects": [
                {"id": p.id, "name": p.name, "path": p.path, "primary_technology": p.primary_technology}
                for p in rows
            ]
        }

    if tool_id == "projects.read_file":
        pid = int(args["project_id"])
        rel = str(args["relative_path"]).strip()
        proj = db.get(Project, pid)
        if proj is None:
            raise HTTPException(status_code=404, detail="Project not found.")
        if is_sensitive_or_excluded_path(rel):
            raise HTTPException(status_code=403, detail="Reading sensitive/binary/excluded file is blocked.")
        try:
            target = resolve_safe_subpath(Path(proj.path), rel)
        except PathValidationError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        if not target.is_file():
            raise HTTPException(status_code=404, detail="File not found.")
        raw = target.read_text(encoding="utf-8", errors="replace")[:24000]
        redacted, _ = redact_ai_secrets(raw)
        return {"project_id": pid, "relative_path": rel, "content": redacted}

    if tool_id == "projects.search":
        pid = int(args["project_id"])
        needle = str(args["query"]).strip().lower()
        if not needle or len(needle) < 2:
            raise HTTPException(status_code=400, detail="Search query must be at least 2 characters.")
        proj = db.get(Project, pid)
        if proj is None:
            raise HTTPException(status_code=404, detail="Project not found.")
        root = Path(proj.path).resolve()
        matches: List[Dict[str, Any]] = []
        for path in root.rglob("*"):
            if len(matches) >= 30:
                break
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            if is_sensitive_or_excluded_path(rel):
                continue
            try:
                if path.stat().st_size > 128 * 1024:
                    continue
                for idx, ln in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                    if needle in ln.lower():
                        red, _ = redact_ai_secrets(ln[:200])
                        matches.append({"path": rel, "line": idx, "excerpt": red})
                        if len(matches) >= 30:
                            break
            except OSError:
                continue
        return {"project_id": pid, "query": needle, "matches": matches}

    if tool_id == "git.status":
        rid = int(args["repository_id"])
        return git_service.get_repository_status(db, rid).model_dump(mode="json")

    if tool_id == "git.diff":
        rid = int(args["repository_id"])
        staged = bool(args.get("staged", False))
        return git_service.get_repository_diff(db, rid, staged=staged).model_dump(mode="json")

    if tool_id == "servers.list":
        return {"servers": [s.model_dump(mode="json") for s in server_lifecycle.list_servers(db)]}

    if tool_id == "servers.logs":
        sid = int(args["server_id"])
        limit = max(1, min(int(args.get("limit", 50)), 200))
        srv = db.get(LocalServer, sid)
        if srv is None:
            raise HTTPException(status_code=404, detail="Local server not found.")
        lines, total = server_log_manager.tail(sid, limit=limit)
        redacted_lines = [redact_ai_secrets(ln)[0] for ln in lines]
        return {"server_id": sid, "name": srv.name, "total_lines": total, "lines": redacted_lines}

    if tool_id == "terminal.list_sessions":
        return {"sessions": [s.model_dump(mode="json") for s in terminal_service.list_terminal_sessions(db)]}

    if tool_id == "testing.list_runs":
        stmt = select(TestRun).order_by(TestRun.id.desc()).limit(20)
        if args.get("project_id") is not None:
            stmt = stmt.where(TestRun.project_id == int(args["project_id"]))
        runs = db.execute(stmt).scalars().all()
        return {
            "runs": [
                {"id": r.id, "project_id": r.project_id, "framework": r.framework, "status": r.status, "total_tests": r.total_tests, "failed_tests": r.failed_tests}
                for r in runs
            ]
        }

    if tool_id == "databases.list_connections":
        conns = db.execute(select(DatabaseConnection).order_by(DatabaseConnection.name.asc())).scalars().all()
        return {
            "connections": [
                {"id": c.id, "name": c.name, "database_type": c.database_type, "host": c.host, "database_name": c.database_name}
                for c in conns
            ]
        }

    if tool_id == "api.list_collections":
        cols = db.execute(select(ApiCollection).order_by(ApiCollection.name.asc())).scalars().all()
        return {"collections": [{"id": c.id, "name": c.name, "description": c.description} for c in cols]}

    if tool_id == "automation.list_workflows":
        wfs = db.execute(select(AutomationWorkflow).order_by(AutomationWorkflow.name.asc())).scalars().all()
        return {"workflows": [{"id": w.id, "name": w.name, "is_enabled": w.is_enabled} for w in wfs]}

    raise HTTPException(status_code=400, detail=f"Tool '{tool_id}' cannot run directly.")


def execute_tool_request(
    db: Session,
    tool_id: str,
    arguments: Dict[str, Any],
    conversation_id: Optional[int] = None,
) -> Dict[str, Any]:
    tool = _TOOLS.get(tool_id)
    if tool is None:
        raise HTTPException(status_code=404, detail=f"Unknown or unapproved AI tool '{tool_id}'.")

    # Side-effect tools NEVER run directly without explicit human approval
    if tool.requires_approval:
        approval = AIApprovalRequest(
            conversation_id=conversation_id,
            action_type="tool.execute",
            tool_id=tool_id,
            title=f"Approve tool execution: {tool_id}",
            summary=f"AI tool request '{tool_id}' requires explicit confirmation before execution.",
            arguments_json=dict(arguments or {}),
            status="pending",
        )
        db.add(approval)
        db.commit()
        db.refresh(approval)
        return {
            "executed": False,
            "requires_approval": True,
            "approval": AIApprovalSchema.model_validate(approval, from_attributes=True).model_dump(mode="json"),
        }

    result = _run_read_only_tool(db, tool_id, arguments or {})
    return {"executed": True, "requires_approval": False, "tool_id": tool_id, "result": result}


def list_approvals(db: Session, status_filter: Optional[str] = None) -> List[AIApprovalSchema]:
    stmt = select(AIApprovalRequest).order_by(AIApprovalRequest.id.desc()).limit(60)
    if status_filter:
        stmt = stmt.where(AIApprovalRequest.status == status_filter)
    rows = db.execute(stmt).scalars().all()
    return [AIApprovalSchema.model_validate(r, from_attributes=True) for r in rows]


def approve_request(db: Session, approval_id: int) -> AIApprovalSchema:
    row = db.get(AIApprovalRequest, approval_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Approval request not found.")
    if row.status != "pending":
        raise HTTPException(status_code=409, detail=f"Approval request is already '{row.status}'.")

    now_dt = datetime.now(timezone.utc)
    try:
        if row.action_type == "file.edit":
            result = apply_approved_file_edit(db, row)
        elif row.tool_id == "servers.start":
            sid = int(row.arguments_json["server_id"])
            srv = server_lifecycle.start_server(db, sid)
            result = {"server": srv.model_dump(mode="json")}
        elif row.tool_id == "servers.stop":
            sid = int(row.arguments_json["server_id"])
            srv = server_lifecycle.stop_server(db, sid)
            result = {"server": srv.model_dump(mode="json")}
        elif row.tool_id == "terminal.execute":
            suid = str(row.arguments_json["session_uid"])
            cmd = str(row.arguments_json["command"])
            entry = terminal_service.execute_terminal_command(db, suid, cmd, append_newline=True)
            result = {"command_history": entry.model_dump(mode="json")}
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported approved action '{row.action_type}/{row.tool_id}'.")

        row.status = "executed"
        row.result_json = result
        row.resolved_at = now_dt
        db.commit()
        db.refresh(row)

        record_activity_event(
            db,
            source_module="ai",
            event_type="ai.approval.executed",
            title=row.title,
            message=f"Executed approved AI action '{row.tool_id or row.action_type}'.",
            entity_type="ai_approval",
            entity_id=str(row.id),
            status="executed",
        )
        return AIApprovalSchema.model_validate(row, from_attributes=True)
    except HTTPException as exc:
        row.status = "failed"
        row.error_message = str(exc.detail)
        row.resolved_at = now_dt
        db.commit()
        raise


def reject_request(db: Session, approval_id: int) -> AIApprovalSchema:
    row = db.get(AIApprovalRequest, approval_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Approval request not found.")
    if row.status != "pending":
        raise HTTPException(status_code=409, detail=f"Approval request is already '{row.status}'.")
    row.status = "rejected"
    row.resolved_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)
    return AIApprovalSchema.model_validate(row, from_attributes=True)
