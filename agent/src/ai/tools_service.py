"""Controlled Universal AI Tool Registry, Risk Levels (0-3), Permissions & Audit Logging."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import time
from typing import Any, Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from config import settings
from src.ai.context_service import is_sensitive_or_excluded_path, redact_ai_secrets
from src.ai.editing_service import apply_approved_file_edit
from src.ai.schemas import (
    AIApprovalSchema,
    AIToolDefinitionSchema,
    AIToolExecutionSchema,
    AIToolPermissionSchema,
    AIToolPermissionUpdate,
)
from src.core.ws_events import ws_event_hub
from src.models.ai_assistant import (
    AIApprovalRequest,
    AIToolExecution,
    AIToolPermission,
)
from src.models.api_workbench import ApiCollection
from src.models.automation import AutomationWorkflow
from src.models.database_manager import DatabaseConnection
from src.models.project import Project
from src.models.quality import TestRun
from src.models.terminal_server import LocalServer
from src.monitoring.event_registry import record_activity_event
from src.schema.automation_schema import ExecuteWorkflowRequest
from src.schema.database_schema import ExecuteSqlQueryRequest
from src.schema.quality_schema import TestRunRequest
from src.servers import port_service, server_lifecycle
from src.servers.log_service import server_log_manager
from src.services import (
    api_request_service,
    automation_service,
    database_explorer_service,
    database_query_service,
    git_service,
    project_service,
    quality_detection_service,
    test_runner_service,
)
from src.terminal import terminal_service
from src.utils.path_security import PathValidationError, resolve_safe_subpath

# Risk classification:
# 0: Read-only
# 1: Reversible low-risk
# 2: Modifying actions (approval required unless user opted specific trusted tool)
# 3: Destructive or external actions (ALWAYS requires explicit immediate confirmation)

_TOOLS: Dict[str, AIToolDefinitionSchema] = {
    # --- Projects & Filesystem ---
    "projects.list": AIToolDefinitionSchema(
        tool_id="projects.list",
        category="projects",
        description="List registered DevStation projects and detected technologies.",
        risk_level=0,
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "properties": {}},
    ),
    "projects.inspect_structure": AIToolDefinitionSchema(
        tool_id="projects.inspect_structure",
        category="projects",
        description="Inspect top-level files and folders inside a registered project root.",
        risk_level=0,
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "required": ["project_id"], "properties": {"project_id": {"type": "integer"}}},
    ),
    "projects.read_file": AIToolDefinitionSchema(
        tool_id="projects.read_file",
        category="projects",
        description="Read an approved non-sensitive file inside a registered project root.",
        risk_level=0,
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "required": ["project_id", "relative_path"], "properties": {"project_id": {"type": "integer"}, "relative_path": {"type": "string"}}},
    ),
    "projects.search": AIToolDefinitionSchema(
        tool_id="projects.search",
        category="projects",
        description="Search non-secret source/doc files inside a registered project root.",
        risk_level=0,
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "required": ["project_id", "query"], "properties": {"project_id": {"type": "integer"}, "query": {"type": "string"}}},
    ),
    "files.mkdir": AIToolDefinitionSchema(
        tool_id="files.mkdir",
        category="projects",
        description="Create a folder inside a registered project root (Level 1 reversible).",
        risk_level=1,
        requires_approval=False,
        read_only=False,
        parameters_schema={"type": "object", "required": ["project_id", "relative_path"], "properties": {"project_id": {"type": "integer"}, "relative_path": {"type": "string"}}},
    ),
    "files.create": AIToolDefinitionSchema(
        tool_id="files.create",
        category="projects",
        description="Create or overwrite a source/doc file inside an approved project root (Level 2 approval).",
        risk_level=2,
        requires_approval=True,
        read_only=False,
        parameters_schema={"type": "object", "required": ["project_id", "relative_path", "content"], "properties": {"project_id": {"type": "integer"}, "relative_path": {"type": "string"}, "content": {"type": "string"}}},
    ),
    "files.rename": AIToolDefinitionSchema(
        tool_id="files.rename",
        category="projects",
        description="Rename or move a file inside an approved project root (Level 2 approval).",
        risk_level=2,
        requires_approval=True,
        read_only=False,
        parameters_schema={"type": "object", "required": ["project_id", "source_path", "dest_path"], "properties": {"project_id": {"type": "integer"}, "source_path": {"type": "string"}, "dest_path": {"type": "string"}}},
    ),
    "files.delete": AIToolDefinitionSchema(
        tool_id="files.delete",
        category="projects",
        description="Delete a file inside an approved project root with backup (Level 3 immediate confirmation).",
        risk_level=3,
        requires_approval=True,
        read_only=False,
        parameters_schema={"type": "object", "required": ["project_id", "relative_path"], "properties": {"project_id": {"type": "integer"}, "relative_path": {"type": "string"}}},
    ),

    # --- Terminal (Phase 4 reuse) ---
    "terminal.list_sessions": AIToolDefinitionSchema(
        tool_id="terminal.list_sessions",
        category="terminal",
        description="List active DevStation terminal sessions.",
        risk_level=0,
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "properties": {}},
    ),
    "terminal.execute": AIToolDefinitionSchema(
        tool_id="terminal.execute",
        category="terminal",
        description="Send a command to an active DevStation terminal session (Level 2 approval).",
        risk_level=2,
        requires_approval=True,
        read_only=False,
        parameters_schema={"type": "object", "required": ["session_uid", "command"], "properties": {"session_uid": {"type": "string"}, "command": {"type": "string"}}},
    ),

    # --- Local Servers & Ports (Phase 4 reuse) ---
    "servers.list": AIToolDefinitionSchema(
        tool_id="servers.list",
        category="servers",
        description="List registered local development servers and status.",
        risk_level=0,
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "properties": {}},
    ),
    "servers.logs": AIToolDefinitionSchema(
        tool_id="servers.logs",
        category="servers",
        description="Tail recent bounded logs for a registered local server.",
        risk_level=0,
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "required": ["server_id"], "properties": {"server_id": {"type": "integer"}, "limit": {"type": "integer"}}},
    ),
    "servers.ports": AIToolDefinitionSchema(
        tool_id="servers.ports",
        category="servers",
        description="Inspect active TCP/UDP listening ports mapped to processes.",
        risk_level=0,
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "properties": {}},
    ),
    "servers.health_check": AIToolDefinitionSchema(
        tool_id="servers.health_check",
        category="servers",
        description="Run HTTP/TCP health probe against a registered local server (Level 1 reversible).",
        risk_level=1,
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "required": ["server_id"], "properties": {"server_id": {"type": "integer"}}},
    ),
    "servers.start": AIToolDefinitionSchema(
        tool_id="servers.start",
        category="servers",
        description="Start a registered DevStation local server (Level 2 approval).",
        risk_level=2,
        requires_approval=True,
        read_only=False,
        parameters_schema={"type": "object", "required": ["server_id"], "properties": {"server_id": {"type": "integer"}}},
    ),
    "servers.stop": AIToolDefinitionSchema(
        tool_id="servers.stop",
        category="servers",
        description="Stop a running DevStation local server (Level 2 approval).",
        risk_level=2,
        requires_approval=True,
        read_only=False,
        parameters_schema={"type": "object", "required": ["server_id"], "properties": {"server_id": {"type": "integer"}}},
    ),

    # --- Git (Phase 5 reuse) ---
    "git.repositories": AIToolDefinitionSchema(
        tool_id="git.repositories",
        category="git",
        description="List registered Git repositories in DevStation.",
        risk_level=0,
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "properties": {}},
    ),
    "git.status": AIToolDefinitionSchema(
        tool_id="git.status",
        category="git",
        description="Inspect working tree status for a registered Git repository.",
        risk_level=0,
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "required": ["repository_id"], "properties": {"repository_id": {"type": "integer"}}},
    ),
    "git.diff": AIToolDefinitionSchema(
        tool_id="git.diff",
        category="git",
        description="Inspect bounded Git diff for a registered repository.",
        risk_level=0,
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "required": ["repository_id"], "properties": {"repository_id": {"type": "integer"}, "staged": {"type": "boolean"}}},
    ),
    "git.branches": AIToolDefinitionSchema(
        tool_id="git.branches",
        category="git",
        description="List branches for a registered Git repository.",
        risk_level=0,
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "required": ["repository_id"], "properties": {"repository_id": {"type": "integer"}}},
    ),
    "git.fetch": AIToolDefinitionSchema(
        tool_id="git.fetch",
        category="git",
        description="Fetch remote updates for a registered repository (Level 1 safe read-sync).",
        risk_level=1,
        requires_approval=False,
        read_only=False,
        parameters_schema={"type": "object", "required": ["repository_id"], "properties": {"repository_id": {"type": "integer"}}},
    ),
    "git.commit": AIToolDefinitionSchema(
        tool_id="git.commit",
        category="git",
        description="Commit currently staged files in a registered repository (Level 2 approval).",
        risk_level=2,
        requires_approval=True,
        read_only=False,
        parameters_schema={"type": "object", "required": ["repository_id", "message"], "properties": {"repository_id": {"type": "integer"}, "message": {"type": "string"}}},
    ),
    "git.push": AIToolDefinitionSchema(
        tool_id="git.push",
        category="git",
        description="Push committed changes to remote repository (Level 3 immediate confirmation).",
        risk_level=3,
        requires_approval=True,
        read_only=False,
        parameters_schema={"type": "object", "required": ["repository_id"], "properties": {"repository_id": {"type": "integer"}, "remote": {"type": "string"}}},
    ),

    # --- Databases (Phase 7 reuse) ---
    "databases.list_connections": AIToolDefinitionSchema(
        tool_id="databases.list_connections",
        category="databases",
        description="List configured database connections (never exposes secrets).",
        risk_level=0,
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "properties": {}},
    ),
    "databases.inspect_schema": AIToolDefinitionSchema(
        tool_id="databases.inspect_schema",
        category="databases",
        description="Inspect tables for a configured database connection.",
        risk_level=0,
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "required": ["connection_id"], "properties": {"connection_id": {"type": "integer"}}},
    ),
    "databases.execute_read_query": AIToolDefinitionSchema(
        tool_id="databases.execute_read_query",
        category="databases",
        description="Run a read-only SELECT/EXPLAIN/PRAGMA query against a saved database connection (blocks writes).",
        risk_level=1,
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "required": ["connection_id", "query_text"], "properties": {"connection_id": {"type": "integer"}, "query_text": {"type": "string"}}},
    ),

    # --- API Workbench (Phase 6 reuse) ---
    "api.list_collections": AIToolDefinitionSchema(
        tool_id="api.list_collections",
        category="api",
        description="List API Workbench collection names.",
        risk_level=0,
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "properties": {}},
    ),
    "api.execute_saved_request": AIToolDefinitionSchema(
        tool_id="api.execute_saved_request",
        category="api",
        description="Execute a saved API Workbench HTTP request (Level 2 approval).",
        risk_level=2,
        requires_approval=True,
        read_only=False,
        parameters_schema={"type": "object", "required": ["request_id"], "properties": {"request_id": {"type": "integer"}}},
    ),

    # --- Testing & Automation (Phases 10 & 12 reuse) ---
    "testing.discover": AIToolDefinitionSchema(
        tool_id="testing.discover",
        category="testing",
        description="Detect available test frameworks & quality tools for a registered project.",
        risk_level=0,
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "required": ["project_id"], "properties": {"project_id": {"type": "integer"}}},
    ),
    "testing.list_runs": AIToolDefinitionSchema(
        tool_id="testing.list_runs",
        category="testing",
        description="List recent test execution reports.",
        risk_level=0,
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "properties": {"project_id": {"type": "integer"}}},
    ),
    "testing.run_suite": AIToolDefinitionSchema(
        tool_id="testing.run_suite",
        category="testing",
        description="Execute a real detected project test suite via Phase 10 TestRunner (Level 2 approval).",
        risk_level=2,
        requires_approval=True,
        read_only=False,
        parameters_schema={"type": "object", "required": ["project_id"], "properties": {"project_id": {"type": "integer"}, "framework": {"type": "string"}, "target_path": {"type": "string"}}},
    ),
    "automation.list_workflows": AIToolDefinitionSchema(
        tool_id="automation.list_workflows",
        category="automation",
        description="List DevStation automation workflows.",
        risk_level=0,
        requires_approval=False,
        read_only=True,
        parameters_schema={"type": "object", "properties": {}},
    ),
    "automation.run_workflow": AIToolDefinitionSchema(
        tool_id="automation.run_workflow",
        category="automation",
        description="Execute an existing Phase 12 automation workflow (Level 3 immediate confirmation).",
        risk_level=3,
        requires_approval=True,
        read_only=False,
        parameters_schema={"type": "object", "required": ["workflow_id"], "properties": {"workflow_id": {"type": "integer"}}},
    ),
}


def _get_permission_row(db: Session, tool: AIToolDefinitionSchema, project_id: Optional[int] = None) -> AIToolPermission:
    if project_id is not None:
        proj_row = db.execute(
            select(AIToolPermission).where(
                AIToolPermission.tool_id == tool.tool_id,
                AIToolPermission.project_id == project_id,
            )
        ).scalar_one_or_none()
        if proj_row is not None:
            return proj_row
    row = db.execute(
        select(AIToolPermission).where(
            AIToolPermission.tool_id == tool.tool_id,
            AIToolPermission.project_id.is_(None),
        )
    ).scalar_one_or_none()
    if row is None:
        row = AIToolPermission(
            tool_id=tool.tool_id,
            project_id=None,
            risk_level=tool.risk_level,
            enabled=True,
            trusted_auto_approve=False,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def list_registered_tools(db: Optional[Session] = None, project_id: Optional[int] = None) -> List[AIToolDefinitionSchema]:
    if db is None:
        return list(_TOOLS.values())
    global_perms = {
        r.tool_id: r
        for r in db.execute(select(AIToolPermission).where(AIToolPermission.project_id.is_(None))).scalars().all()
    }
    proj_perms = {}
    if project_id is not None:
        proj_perms = {
            r.tool_id: r
            for r in db.execute(select(AIToolPermission).where(AIToolPermission.project_id == project_id)).scalars().all()
        }
    out = []
    for t in _TOOLS.values():
        p = proj_perms.get(t.tool_id) or global_perms.get(t.tool_id)
        item = t.model_copy()
        if p:
            item.enabled = p.enabled
            item.trusted_auto_approve = False if t.risk_level >= 3 else p.trusted_auto_approve
        out.append(item)
    return out


def list_tool_permissions(db: Session, project_id: Optional[int] = None) -> List[AIToolPermissionSchema]:
    global_perms = {
        r.tool_id: r
        for r in db.execute(select(AIToolPermission).where(AIToolPermission.project_id.is_(None))).scalars().all()
    }
    proj_perms = {}
    if project_id is not None:
        proj_perms = {
            r.tool_id: r
            for r in db.execute(select(AIToolPermission).where(AIToolPermission.project_id == project_id)).scalars().all()
        }
    out: List[AIToolPermissionSchema] = []
    for t in _TOOLS.values():
        p = proj_perms.get(t.tool_id) or global_perms.get(t.tool_id)
        out.append(
            AIToolPermissionSchema(
                tool_id=t.tool_id,
                project_id=p.project_id if p else project_id,
                category=t.category,
                description=t.description,
                risk_level=t.risk_level,
                requires_approval=t.requires_approval,
                enabled=p.enabled if p else True,
                trusted_auto_approve=(False if t.risk_level >= 3 else (p.trusted_auto_approve if p else False)),
                notes=p.notes if p else None,
            )
        )
    return out


def update_tool_permission(db: Session, tool_id: str, payload: AIToolPermissionUpdate) -> AIToolPermissionSchema:
    tool = _TOOLS.get(tool_id)
    if tool is None:
        raise HTTPException(status_code=404, detail=f"Unknown tool '{tool_id}'.")
    if payload.project_id is not None:
        row = db.execute(
            select(AIToolPermission).where(
                AIToolPermission.tool_id == tool_id,
                AIToolPermission.project_id == payload.project_id,
            )
        ).scalar_one_or_none()
        if row is None:
            base = _get_permission_row(db, tool)
            row = AIToolPermission(
                tool_id=tool.tool_id,
                project_id=payload.project_id,
                risk_level=tool.risk_level,
                enabled=base.enabled,
                trusted_auto_approve=base.trusted_auto_approve,
                notes=base.notes,
            )
            db.add(row)
    else:
        row = _get_permission_row(db, tool)

    if payload.enabled is not None:
        row.enabled = payload.enabled
    if payload.trusted_auto_approve is not None:
        if payload.trusted_auto_approve and tool.risk_level >= 3:
            raise HTTPException(
                status_code=403,
                detail=f"Level 3 destructive/external tool '{tool_id}' can NEVER skip explicit confirmation.",
            )
        row.trusted_auto_approve = payload.trusted_auto_approve
    if payload.notes is not None:
        row.notes = payload.notes
    db.commit()
    db.refresh(row)
    return AIToolPermissionSchema(
        tool_id=tool.tool_id,
        project_id=row.project_id,
        category=tool.category,
        description=tool.description,
        risk_level=tool.risk_level,
        requires_approval=tool.requires_approval,
        enabled=row.enabled,
        trusted_auto_approve=False if tool.risk_level >= 3 else row.trusted_auto_approve,
        notes=row.notes,
    )


def revoke_all_auto_approve(db: Session) -> dict:
    rows = db.execute(select(AIToolPermission).where(AIToolPermission.trusted_auto_approve.is_(True))).scalars().all()
    for row in rows:
        row.trusted_auto_approve = False
    db.commit()
    return {"revoked_count": len(rows)}


def _record_tool_execution(
    db: Session,
    *,
    tool: AIToolDefinitionSchema,
    status: str,
    arguments: Dict[str, Any],
    result: Optional[Dict[str, Any]] = None,
    duration_ms: Optional[float] = None,
    error_message: Optional[str] = None,
    task_id: Optional[int] = None,
    conversation_id: Optional[int] = None,
    approval_id: Optional[int] = None,
) -> None:
    safe_args = {}
    for k, v in (arguments or {}).items():
        if isinstance(v, str):
            safe_args[k] = redact_ai_secrets(v[:500])[0]
        else:
            safe_args[k] = v
    summary = None
    if result is not None:
        try:
            summary = {"preview": redact_ai_secrets(str(result)[:800])[0]}
        except Exception:
            summary = {"recorded": True}
    db.add(
        AIToolExecution(
            tool_id=tool.tool_id,
            category=tool.category,
            risk_level=tool.risk_level,
            task_id=task_id,
            conversation_id=conversation_id,
            approval_id=approval_id,
            status=status,
            arguments_json=safe_args,
            result_summary_json=summary,
            duration_ms=duration_ms,
            error_message=error_message[:500] if error_message else None,
        )
    )
    db.commit()


def list_tool_executions(db: Session, limit: int = 100) -> List[AIToolExecutionSchema]:
    rows = db.execute(select(AIToolExecution).order_by(AIToolExecution.id.desc()).limit(limit)).scalars().all()
    return [AIToolExecutionSchema.model_validate(r, from_attributes=True) for r in rows]


def _resolve_project_safe_file(db: Session, project_id: int, rel_path: str) -> tuple[Project, Path, str]:
    proj = db.get(Project, int(project_id))
    if proj is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    clean = str(rel_path or "").strip().replace("\\", "/")
    if not clean or is_sensitive_or_excluded_path(clean):
        raise HTTPException(status_code=403, detail="Access to sensitive, binary, or excluded file path is blocked.")
    try:
        resolved = resolve_safe_subpath(Path(proj.path), clean)
    except PathValidationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return proj, resolved, clean


def _execute_tool_handler(db: Session, tool_id: str, args: Dict[str, Any]) -> Dict[str, Any]:
    if tool_id == "projects.list":
        rows = db.execute(select(Project).order_by(Project.name.asc())).scalars().all()
        return {"projects": [{"id": p.id, "name": p.name, "path": p.path, "primary_technology": p.primary_technology} for p in rows]}

    if tool_id == "projects.inspect_structure":
        pid = int(args["project_id"])
        proj = db.get(Project, pid)
        if proj is None:
            raise HTTPException(status_code=404, detail="Project not found.")
        return project_service.browse_project_structure(db, pid, relative_path="").model_dump(mode="json")

    if tool_id == "projects.read_file":
        _, target, rel = _resolve_project_safe_file(db, int(args["project_id"]), str(args["relative_path"]))
        if not target.is_file():
            raise HTTPException(status_code=404, detail="File not found.")
        raw = target.read_text(encoding="utf-8", errors="replace")[:24000]
        redacted, _ = redact_ai_secrets(raw)
        return {"project_id": int(args["project_id"]), "relative_path": rel, "content": redacted}

    if tool_id == "projects.search":
        pid = int(args["project_id"])
        needle = str(args["query"]).strip().lower()
        if len(needle) < 2:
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
                        matches.append({"path": rel, "line": idx, "excerpt": redact_ai_secrets(ln[:200])[0]})
                        if len(matches) >= 30:
                            break
            except OSError:
                continue
        return {"project_id": pid, "query": needle, "matches": matches}

    if tool_id == "files.mkdir":
        _, target, rel = _resolve_project_safe_file(db, int(args["project_id"]), str(args["relative_path"]))
        target.mkdir(parents=True, exist_ok=True)
        return {"created": True, "relative_path": rel}

    if tool_id == "files.create":
        _, target, rel = _resolve_project_safe_file(db, int(args["project_id"]), str(args["relative_path"]))
        content = str(args.get("content") or "")
        if len(content.encode("utf-8")) > 512 * 1024:
            raise HTTPException(status_code=400, detail="File exceeds 512 KB limit.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return {"written": True, "relative_path": rel, "bytes": len(content.encode("utf-8"))}

    if tool_id == "files.rename":
        _, src, src_rel = _resolve_project_safe_file(db, int(args["project_id"]), str(args["source_path"]))
        _, dst, dst_rel = _resolve_project_safe_file(db, int(args["project_id"]), str(args["dest_path"]))
        if not src.exists():
            raise HTTPException(status_code=404, detail="Source file does not exist.")
        dst.parent.mkdir(parents=True, exist_ok=True)
        src.rename(dst)
        return {"renamed": True, "from": src_rel, "to": dst_rel}

    if tool_id == "files.delete":
        _, target, rel = _resolve_project_safe_file(db, int(args["project_id"]), str(args["relative_path"]))
        if not target.is_file():
            raise HTTPException(status_code=404, detail="Target file not found.")
        backup_dir = settings.resolved_data_dir / "ai-backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        backup_path = backup_dir / f"del_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{target.name}.bak"
        backup_path.write_bytes(target.read_bytes())
        target.unlink()
        return {"deleted": True, "relative_path": rel, "backup_path": str(backup_path)}

    if tool_id == "git.repositories":
        return {"repositories": [r.model_dump(mode="json") for r in git_service.list_repositories(db)]}

    if tool_id == "git.status":
        return git_service.get_repository_status(db, int(args["repository_id"])).model_dump(mode="json")

    if tool_id == "git.diff":
        return git_service.get_repository_diff(db, int(args["repository_id"]), staged=bool(args.get("staged", False))).model_dump(mode="json")

    if tool_id == "git.branches":
        return {"branches": [b.model_dump(mode="json") for b in git_service.list_branches(db, int(args["repository_id"]))]}

    if tool_id == "git.fetch":
        return git_service.fetch_remote(db, int(args["repository_id"]), remote=str(args.get("remote") or "origin"))

    if tool_id == "git.commit":
        return git_service.commit_staged(db, int(args["repository_id"]), message=str(args["message"])).model_dump(mode="json")

    if tool_id == "git.push":
        return git_service.push_branch(db, int(args["repository_id"]), remote=str(args.get("remote") or "origin"))

    if tool_id == "servers.list":
        return {"servers": [s.model_dump(mode="json") for s in server_lifecycle.list_servers(db)]}

    if tool_id == "servers.logs":
        sid = int(args["server_id"])
        limit = max(1, min(int(args.get("limit", 50)), 200))
        srv = db.get(LocalServer, sid)
        if srv is None:
            raise HTTPException(status_code=404, detail="Local server not found.")
        lines, total = server_log_manager.tail(sid, limit=limit)
        return {"server_id": sid, "name": srv.name, "total_lines": total, "lines": [redact_ai_secrets(ln)[0] for ln in lines]}

    if tool_id == "servers.ports":
        return {"ports": [p.model_dump(mode="json") for p in port_service.list_listening_ports(db)]}

    if tool_id == "servers.health_check":
        return server_lifecycle.run_server_health_check(db, int(args["server_id"])).model_dump(mode="json")

    if tool_id == "servers.start":
        return {"server": server_lifecycle.start_server(db, int(args["server_id"])).model_dump(mode="json")}

    if tool_id == "servers.stop":
        return {"server": server_lifecycle.stop_server(db, int(args["server_id"])).model_dump(mode="json")}

    if tool_id == "terminal.list_sessions":
        return {"sessions": [s.model_dump(mode="json") for s in terminal_service.list_terminal_sessions(db)]}

    if tool_id == "terminal.execute":
        entry = terminal_service.execute_terminal_command(db, str(args["session_uid"]), str(args["command"]), append_newline=True)
        return {"command_history": entry.model_dump(mode="json")}

    if tool_id == "databases.list_connections":
        conns = db.execute(select(DatabaseConnection).order_by(DatabaseConnection.name.asc())).scalars().all()
        return {"connections": [{"id": c.id, "name": c.name, "database_type": c.database_type, "host": c.host, "database_name": c.database_name} for c in conns]}

    if tool_id == "databases.inspect_schema":
        cid = int(args["connection_id"])
        tables = database_explorer_service.list_tables(db, cid)
        return {"connection_id": cid, "tables": [t.model_dump(mode="json") for t in tables]}

    if tool_id == "databases.execute_read_query":
        qtext = str(args["query_text"]).strip()
        first_word = (qtext.split() or [""])[0].upper()
        if first_word not in {"SELECT", "EXPLAIN", "PRAGMA", "SHOW", "WITH"}:
            raise HTTPException(
                status_code=403,
                detail=f"AI database read tool strictly blocks '{first_word}' statements; only SELECT/EXPLAIN/PRAGMA/SHOW/WITH queries are allowed.",
            )
        res = database_query_service.execute_sql_query(
            db,
            int(args["connection_id"]),
            ExecuteSqlQueryRequest(query_text=qtext, page=1, page_size=50, max_rows=200, confirm_destructive=False),
        )
        return res.model_dump(mode="json")

    if tool_id == "api.list_collections":
        cols = db.execute(select(ApiCollection).order_by(ApiCollection.name.asc())).scalars().all()
        return {"collections": [{"id": c.id, "name": c.name, "description": c.description} for c in cols]}

    if tool_id == "api.execute_saved_request":
        res = api_request_service.execute_saved_request_by_id(db, int(args["request_id"]))
        return res.model_dump(mode="json")

    if tool_id == "testing.discover":
        det = quality_detection_service.detect_tools_for_project(db, int(args["project_id"]))
        return det.model_dump(mode="json") if hasattr(det, "model_dump") else dict(det)

    if tool_id == "testing.list_runs":
        stmt = select(TestRun).order_by(TestRun.id.desc()).limit(20)
        if args.get("project_id") is not None:
            stmt = stmt.where(TestRun.project_id == int(args["project_id"]))
        runs = db.execute(stmt).scalars().all()
        return {"runs": [{"id": r.id, "project_id": r.project_id, "framework": r.framework, "status": r.status, "total_tests": r.total_tests, "failed_tests": r.failed_tests} for r in runs]}

    if tool_id == "testing.run_suite":
        req = TestRunRequest(framework=args.get("framework"), target_path=args.get("target_path"), async_run=False)
        res = test_runner_service.start_test_run(db, int(args["project_id"]), req)
        return res.model_dump(mode="json")

    if tool_id == "automation.list_workflows":
        wfs = db.execute(select(AutomationWorkflow).order_by(AutomationWorkflow.name.asc())).scalars().all()
        return {"workflows": [{"id": w.id, "name": w.name, "is_enabled": w.is_enabled} for w in wfs]}

    if tool_id == "automation.run_workflow":
        res = automation_service.execute_workflow_dto(db, int(args["workflow_id"]), ExecuteWorkflowRequest(trigger_source="ai_assistant", async_run=False))
        return res.model_dump(mode="json")

    raise HTTPException(status_code=400, detail=f"Unsupported tool '{tool_id}'.")


def execute_tool_request(
    db: Session,
    tool_id: str,
    arguments: Dict[str, Any],
    conversation_id: Optional[int] = None,
    task_id: Optional[int] = None,
) -> Dict[str, Any]:
    tool = _TOOLS.get(tool_id)
    if tool is None:
        raise HTTPException(status_code=404, detail=f"Unknown or unapproved AI tool '{tool_id}'.")

    arg_proj = None
    if isinstance(arguments, dict) and arguments.get("project_id") is not None:
        try:
            arg_proj = int(arguments["project_id"])
        except (TypeError, ValueError):
            arg_proj = None

    perm = _get_permission_row(db, tool, project_id=arg_proj)
    if not perm.enabled:
        raise HTTPException(status_code=403, detail=f"Tool '{tool_id}' has been disabled in AI Permissions.")

    must_approve = tool.requires_approval
    if tool.risk_level >= 3:
        must_approve = True  # Level 3 can NEVER skip human confirmation
    elif tool.risk_level == 2 and perm.trusted_auto_approve:
        must_approve = False

    if must_approve:
        approval = AIApprovalRequest(
            conversation_id=conversation_id,
            action_type="tool.execute",
            tool_id=tool_id,
            title=f"Approve Level {tool.risk_level} action: {tool_id}",
            summary=f"Tool '{tool_id}' (risk level {tool.risk_level}) requires explicit confirmation before execution.",
            arguments_json=dict(arguments or {}),
            status="pending",
        )
        db.add(approval)
        db.commit()
        db.refresh(approval)
        ws_event_hub.publish(
            "ai.approval.requested",
            {"approval_id": approval.id, "action_type": approval.action_type, "title": approval.title},
        )
        _record_tool_execution(
            db,
            tool=tool,
            status="awaiting_approval",
            arguments=arguments or {},
            task_id=task_id,
            conversation_id=conversation_id,
            approval_id=approval.id,
        )
        return {
            "executed": False,
            "requires_approval": True,
            "risk_level": tool.risk_level,
            "approval": AIApprovalSchema.model_validate(approval, from_attributes=True).model_dump(mode="json"),
        }

    t0 = time.perf_counter()
    try:
        result = _execute_tool_handler(db, tool_id, arguments or {})
        dur = round((time.perf_counter() - t0) * 1000.0, 1)
        _record_tool_execution(
            db,
            tool=tool,
            status="executed",
            arguments=arguments or {},
            result=result,
            duration_ms=dur,
            task_id=task_id,
            conversation_id=conversation_id,
        )
        return {"executed": True, "requires_approval": False, "risk_level": tool.risk_level, "tool_id": tool_id, "result": result}
    except HTTPException as exc:
        dur = round((time.perf_counter() - t0) * 1000.0, 1)
        _record_tool_execution(
            db,
            tool=tool,
            status="failed",
            arguments=arguments or {},
            duration_ms=dur,
            error_message=str(exc.detail),
            task_id=task_id,
            conversation_id=conversation_id,
        )
        raise


def list_approvals(db: Session, status_filter: Optional[str] = None) -> List[AIApprovalSchema]:
    stmt = select(AIApprovalRequest).order_by(AIApprovalRequest.id.desc()).limit(60)
    if status_filter:
        stmt = stmt.where(AIApprovalRequest.status == status_filter)
    rows = db.execute(stmt).scalars().all()
    return [AIApprovalSchema.model_validate(r, from_attributes=True) for r in rows]


def approve_request(
    db: Session,
    approval_id: int,
    *,
    approved_hunks: Optional[List[int]] = None,
) -> AIApprovalSchema:
    row = db.get(AIApprovalRequest, approval_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Approval request not found.")
    if row.status != "pending":
        raise HTTPException(status_code=409, detail=f"Approval request is already '{row.status}'.")

    now_dt = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    try:
        if row.action_type == "file.edit":
            result = apply_approved_file_edit(db, row, approved_hunks=approved_hunks)
        elif row.tool_id and row.tool_id in _TOOLS:
            result = _execute_tool_handler(db, row.tool_id, dict(row.arguments_json or {}))
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported approved action '{row.action_type}/{row.tool_id}'.")

        dur = round((time.perf_counter() - t0) * 1000.0, 1)
        row.status = "executed"
        row.result_json = result
        row.resolved_at = now_dt
        db.commit()
        db.refresh(row)
        ws_event_hub.publish(
            "ai.approval.resolved",
            {"approval_id": row.id, "status": "executed", "title": row.title},
        )

        if row.tool_id and row.tool_id in _TOOLS:
            _record_tool_execution(
                db,
                tool=_TOOLS[row.tool_id],
                status="executed",
                arguments=dict(row.arguments_json or {}),
                result=result,
                duration_ms=dur,
                conversation_id=row.conversation_id,
                approval_id=row.id,
            )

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
    ws_event_hub.publish(
        "ai.approval.resolved",
        {"approval_id": row.id, "status": "rejected", "title": row.title},
    )
    return AIApprovalSchema.model_validate(row, from_attributes=True)
