"""Modular Software Application Integrations & Controlled MCP Ecosystem."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import shlex
import shutil
import subprocess
from typing import Any, Dict, List

import httpx
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.ai.browser_service import detect_browser_executable
from src.ai.schemas import AIIntegrationCreate, AIIntegrationSchema
from src.models.ai_assistant import AIIntegration
from src.models.database_manager import DatabaseConnection
from src.terminal.shell_detector import detect_available_shells


def probe_builtin_software_connectors(db: Session) -> List[Dict[str, Any]]:
    """Probe real installed software connectors without fabricating capabilities."""
    git_exe = shutil.which("git")
    vscode_exe = shutil.which("code") or shutil.which("code.cmd")
    docker_exe = shutil.which("docker")
    browser_exe = detect_browser_executable()
    shells = detect_available_shells()
    db_count = len(db.execute(select(DatabaseConnection)).scalars().all())

    return [
        {
            "connector_kind": "vscode",
            "name": "Visual Studio Code",
            "installed": bool(vscode_exe),
            "executable": vscode_exe,
            "method": "CLI / IPC (`code`)",
            "supported_operations": ["Open project workspace", "Open file at line"],
            "limitations": "Does not expose full live editor AST without VS Code extension.",
            "health": "available" if vscode_exe else "not_installed",
        },
        {
            "connector_kind": "git",
            "name": "Git CLI Integration",
            "installed": bool(git_exe),
            "executable": git_exe,
            "method": "Phase 5 GitService (CLI)",
            "supported_operations": ["Status", "Diff", "Branches", "History", "Approved Commit/Push"],
            "limitations": "Operates strictly inside registered repository roots.",
            "health": "available" if git_exe else "not_installed",
        },
        {
            "connector_kind": "docker",
            "name": "Docker CLI / Engine",
            "installed": bool(docker_exe),
            "executable": docker_exe,
            "method": "Phase 9 Docker CLI Integration",
            "supported_operations": ["List containers", "Inspect logs/stats"],
            "limitations": "Requires Docker daemon running for live container queries.",
            "health": "available" if docker_exe else "not_installed",
        },
        {
            "connector_kind": "terminal",
            "name": "Windows Terminal / Shells",
            "installed": len(shells) > 0,
            "executable": f"{len(shells)} shell(s) detected",
            "method": "Phase 4 TerminalService",
            "supported_operations": ["List sessions", "Open PTY session", "Approved command execution"],
            "limitations": "No hidden shell execution; commands require Level 2 approval.",
            "health": "available" if shells else "not_installed",
        },
        {
            "connector_kind": "database",
            "name": "Database Connectors (SQLite/PG/MySQL)",
            "installed": True,
            "executable": f"{db_count} saved connection(s)",
            "method": "Phase 7 DatabaseService",
            "supported_operations": ["List connections", "Inspect schemas", "Read-only SELECT execution"],
            "limitations": "Write/DDL SQL is blocked or requires explicit confirmation.",
            "health": "available",
        },
        {
            "connector_kind": "browser",
            "name": "Chrome / Edge CDP Automation",
            "installed": bool(browser_exe),
            "executable": browser_exe,
            "method": "Headless DevTools Protocol (CDP)",
            "supported_operations": ["Inspect DOM", "Links/Images audit", "Console errors", "Screenshots", "Approved Click/Fill"],
            "limitations": "Restricted strictly to explicitly authorized AIBrowserPermission domains.",
            "health": "available" if browser_exe else "not_installed",
        },
    ]


def list_integrations(db: Session) -> List[AIIntegrationSchema]:
    rows = db.execute(select(AIIntegration).order_by(AIIntegration.name.asc())).scalars().all()
    return [AIIntegrationSchema.model_validate(r, from_attributes=True) for r in rows]


def register_integration(db: Session, payload: AIIntegrationCreate) -> AIIntegrationSchema:
    existing = db.execute(select(AIIntegration).where(AIIntegration.name == payload.name.strip())).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="An integration or MCP server with this name already exists.")
    row = AIIntegration(
        integration_type=payload.integration_type,
        connector_kind=payload.connector_kind.strip(),
        name=payload.name.strip(),
        endpoint_or_command=payload.endpoint_or_command.strip() if payload.endpoint_or_command else None,
        enabled=payload.enabled,
        permissions_json=dict(payload.permissions_json or {}),
        tools_json=[],
        health_status="configured",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return AIIntegrationSchema.model_validate(row, from_attributes=True)


def toggle_integration(db: Session, integration_id: int, enabled: bool) -> AIIntegrationSchema:
    row = db.get(AIIntegration, integration_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Integration not found.")
    row.enabled = enabled
    db.commit()
    db.refresh(row)
    return AIIntegrationSchema.model_validate(row, from_attributes=True)


def delete_integration(db: Session, integration_id: int) -> dict:
    row = db.get(AIIntegration, integration_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Integration not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": integration_id}


async def test_and_discover_integration(db: Session, integration_id: int) -> AIIntegrationSchema:
    """Validate MCP server schema/tool discovery or software connector health safely."""
    row = db.get(AIIntegration, integration_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Integration not found.")

    now_dt = datetime.now(timezone.utc)
    row.last_checked_at = now_dt

    if row.connector_kind == "mcp_http":
        endpoint = (row.endpoint_or_command or "").strip()
        if not endpoint.startswith(("http://", "https://")):
            row.health_status = "error"
            row.last_error = "HTTP MCP endpoint must start with http:// or https://."
            db.commit()
            db.refresh(row)
            return AIIntegrationSchema.model_validate(row, from_attributes=True)
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(
                    endpoint,
                    json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
                )
            if resp.status_code >= 400:
                raise RuntimeError(f"HTTP {resp.status_code}")
            body = resp.json()
            tools = ((body.get("result") or {}).get("tools")) or []
            sanitized_tools = [
                {
                    "name": str(t.get("name") or "")[:120],
                    # Treat third-party descriptions strictly as untrusted data
                    "description": str(t.get("description") or "")[:300],
                    "untrusted_external": True,
                }
                for t in tools
                if isinstance(t, dict) and t.get("name")
            ]
            row.tools_json = sanitized_tools
            row.health_status = "connected"
            row.last_error = None
        except Exception as exc:
            row.health_status = "error"
            row.last_error = f"MCP discovery failed: {str(exc)[:300]}"
    elif row.connector_kind == "mcp_stdio":
        cmd = (row.endpoint_or_command or "").strip()
        if not cmd:
            row.health_status = "error"
            row.last_error = "No command configured for stdio MCP server."
        else:
            try:
                parts = shlex.split(cmd, posix=False)
                exe_path = shutil.which(parts[0])
                if not exe_path:
                    raise FileNotFoundError(f"Executable '{parts[0]}' not found on PATH.")
                req = (
                    json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "DevStation", "version": "1.0.0"}}})
                    + "\n"
                    + json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
                    + "\n"
                )
                proc = subprocess.run(parts, input=req, capture_output=True, text=True, timeout=6, check=False)
                tools_found: List[Dict[str, Any]] = []
                for line in (proc.stdout or "").splitlines():
                    try:
                        msg = json.loads(line)
                        if msg.get("id") == 2:
                            for t in ((msg.get("result") or {}).get("tools") or []):
                                if isinstance(t, dict) and t.get("name"):
                                    tools_found.append(
                                        {
                                            "name": str(t.get("name"))[:120],
                                            "description": str(t.get("description") or "")[:300],
                                            "untrusted_external": True,
                                        }
                                    )
                    except Exception:
                        continue
                row.tools_json = tools_found
                row.health_status = "connected" if proc.returncode == 0 else "error"
                row.last_error = None if proc.returncode == 0 else (proc.stderr or "Non-zero exit from MCP process")[:300]
            except Exception as exc:
                row.health_status = "error"
                row.last_error = str(exc)[:300]
    else:
        builtin = {b["connector_kind"]: b for b in probe_builtin_software_connectors(db)}
        match = builtin.get(row.connector_kind)
        if match:
            row.health_status = "connected" if match["installed"] else "error"
            row.tools_json = [{"name": op, "untrusted_external": False} for op in match["supported_operations"]]
            row.last_error = None if match["installed"] else "Connector binary not detected."
        else:
            row.health_status = "error"
            row.last_error = f"Unsupported connector kind '{row.connector_kind}'."

    db.commit()
    db.refresh(row)
    return AIIntegrationSchema.model_validate(row, from_attributes=True)
