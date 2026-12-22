"""Controlled code formatting check and confirmation-gated write service."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.integrations.quality.base import QualityIntegrationError, validate_target_subpath
from src.integrations.quality.process_manager import run_quality_command
from src.models.activity import Activity
from src.models.quality import QualityExecution
from src.schema.quality_schema import FormatRequest, FormatResponse
from src.services.quality_detection_service import (
    detect_tools_for_project,
    pick_installed_tool,
    resolve_project_and_root,
)

_REFORMAT_RE = re.compile(r"(?im)^would reformat\s+(.+?)\s*$")


def _build_format_command(
    tool_id: str,
    exe_path: str,
    safe_target: Optional[str],
    write: bool,
) -> List[str]:
    target = safe_target or "."
    tid = tool_id.lower()

    if tid == "prettier":
        return [exe_path, "--write" if write else "--check", target]
    if tid == "biome":
        return [exe_path, "format", *(["--write"] if write else []), target]
    if tid == "black":
        return [exe_path, *([] if write else ["--check", "--diff"]), target]
    if tid == "ruff-format":
        return [exe_path, "format", *([] if write else ["--check", "--diff"]), target]
    if tid == "gofmt":
        return [exe_path, "-w" if write else "-l", target]
    if tid == "rustfmt":
        return [exe_path, *([] if write else ["--check"]), target]
    if tid == "php-cs-fixer":
        return [exe_path, "fix", target, *([] if write else ["--dry-run", "--diff"])]

    raise HTTPException(status_code=400, detail=f"Unsupported formatter '{tool_id}'.")


def _extract_changed_files(tool_id: str, stdout: str, stderr: str) -> List[str]:
    combined = f"{stdout}\n{stderr}"
    files: List[str] = []
    if tool_id in ("black", "ruff-format"):
        for line in combined.splitlines():
            m = _REFORMAT_RE.match(line)
            if m:
                files.append(m.group(1).strip())
            elif line.startswith("reformatted "):
                files.append(line.split("reformatted ", 1)[1].strip())
    elif tool_id == "gofmt":
        files = [ln.strip() for ln in stdout.splitlines() if ln.strip().endswith(".go")]
    elif tool_id == "prettier":
        for line in combined.splitlines():
            s = line.strip()
            if s.startswith("[warn] ") and not s.startswith("[warn] Code style"):
                files.append(s.replace("[warn] ", "", 1).strip())
            elif not s.startswith("[") and s and "ms" in s and ("/" in s or "\\" in s or "." in s):
                files.append(s.split()[0])
    return sorted(set(files))[:200]


def execute_formatting(
    db: Session,
    project_id: int,
    payload: FormatRequest,
    write: bool,
) -> FormatResponse:
    """Run formatter in read-only check mode OR confirmed file-write mode."""
    project, root = resolve_project_and_root(db, project_id)
    if write and not payload.confirm_format:
        raise HTTPException(
            status_code=409,
            detail="Applying formatting changes modifies project files and requires explicit confirmation (confirm_format=true).",
        )

    tools_res = detect_tools_for_project(db, project_id)
    # Biome may register under linting even though it also formats
    formatter_candidates = [
        t for t in tools_res.tools if t.category == "formatting" or t.tool_id == "biome"
    ]
    if payload.tool_id:
        tool = pick_installed_tool(formatter_candidates, "formatting", payload.tool_id)
    else:
        tool = pick_installed_tool(formatter_candidates, "formatting")

    if not tool.executable_path:
        raise HTTPException(status_code=400, detail=f"Executable missing for {tool.name}.")

    try:
        safe_target = validate_target_subpath(root, payload.target_path)
    except QualityIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    cmd = _build_format_command(tool.tool_id, tool.executable_path, safe_target, write=write)
    started_at = datetime.now(timezone.utc)

    try:
        proc_res = run_quality_command(cmd, cwd=root, timeout_seconds=payload.timeout_seconds)
    except QualityIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    changed = _extract_changed_files(tool.tool_id, proc_res.stdout, proc_res.stderr)
    combined = f"{proc_res.stdout}\n{proc_res.stderr}".strip()

    if proc_res.timed_out or proc_res.exit_code is None:
        status = "Error"
    elif write:
        status = "Formatted" if proc_res.exit_code == 0 else "Error"
    else:
        if proc_res.exit_code == 0 and not changed:
            status = "Clean"
        elif proc_res.exit_code == 1 or changed:
            status = "Needs Formatting"
        else:
            status = "Error"

    db.add(
        QualityExecution(
            profile_id=None,
            project_id=project.id,
            check_kind="format",
            tool_name=tool.tool_id,
            status="Passed" if status in ("Clean", "Formatted") else ("Failed" if status == "Needs Formatting" else "Error"),
            error_count=len(changed) if status == "Needs Formatting" else (1 if status == "Error" else 0),
            warning_count=0,
            summary={"mode": "format" if write else "check", "changed_files": changed[:50]},
            started_at=started_at,
            completed_at=datetime.now(timezone.utc),
            duration=proc_res.duration_seconds,
        )
    )
    db.add(
        Activity(
            entity_type="quality",
            project_id=project.id,
            action="quality.format_applied" if write else "quality.format_checked",
            message=f"{tool.name} {'formatted' if write else 'checked'} '{project.name}': {status}.",
        )
    )
    db.commit()

    return FormatResponse(
        project_id=project.id,
        tool_name=tool.tool_id,
        mode="format" if write else "check",
        status=status,
        changed_files=changed,
        preview_diff=combined[:16000],
        raw_output=combined[:16000],
        exit_code=proc_res.exit_code,
        duration=proc_res.duration_seconds,
    )
