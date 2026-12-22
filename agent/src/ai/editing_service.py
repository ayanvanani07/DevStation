"""Assisted File Editing with diff previews, path guards, backups & explicit approvals."""

from __future__ import annotations

from datetime import datetime, timezone
import difflib
from pathlib import Path
import uuid

from fastapi import HTTPException
from sqlalchemy.orm import Session

from config import settings
from src.ai.context_service import is_sensitive_or_excluded_path
from src.ai.schemas import AIApprovalSchema, AIProposedFileEditRequest
from src.models.ai_assistant import AIApprovalRequest
from src.models.project import Project
from src.utils.path_security import PathValidationError, resolve_safe_subpath

MAX_EDIT_FILE_BYTES = 512 * 1024  # 512 KB cap


def _validate_target(db: Session, project_id: int, relative_path: str) -> tuple[Project, Path, str]:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    clean_rel = relative_path.strip().replace("\\", "/")
    if not clean_rel or is_sensitive_or_excluded_path(clean_rel):
        raise HTTPException(
            status_code=403,
            detail=f"Editing sensitive, binary, or excluded path '{relative_path}' is blocked.",
        )
    try:
        resolved = resolve_safe_subpath(Path(project.path), clean_rel)
    except PathValidationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return project, resolved, clean_rel


def propose_file_edit(db: Session, payload: AIProposedFileEditRequest) -> AIApprovalSchema:
    """Create a pending AIApprovalRequest containing an exact before/after unified diff."""
    project, resolved, clean_rel = _validate_target(db, payload.project_id, payload.relative_path)
    if len(payload.new_content.encode("utf-8")) > MAX_EDIT_FILE_BYTES:
        raise HTTPException(status_code=400, detail="Proposed file content exceeds 512 KB limit.")

    old_text = ""
    if resolved.exists():
        if not resolved.is_file():
            raise HTTPException(status_code=400, detail="Target path exists and is not a file.")
        if resolved.stat().st_size > MAX_EDIT_FILE_BYTES:
            raise HTTPException(status_code=400, detail="Existing file exceeds 512 KB safe edit limit.")
        old_text = resolved.read_text(encoding="utf-8", errors="replace")

    diff_lines = list(
        difflib.unified_diff(
            old_text.splitlines(keepends=True),
            payload.new_content.splitlines(keepends=True),
            fromfile=f"a/{clean_rel}",
            tofile=f"b/{clean_rel}",
        )
    )
    diff_preview = "".join(diff_lines) or f"(No changes detected for {clean_rel})"

    approval = AIApprovalRequest(
        conversation_id=payload.conversation_id,
        action_type="file.edit",
        tool_id="files.apply_edit",
        title=f"Edit {project.name}/{clean_rel}",
        summary=payload.summary,
        arguments_json={
            "project_id": project.id,
            "relative_path": clean_rel,
            "new_content": payload.new_content,
            "file_existed": resolved.exists(),
        },
        diff_preview=diff_preview,
        target_path=str(resolved),
        status="pending",
    )
    db.add(approval)
    db.commit()
    db.refresh(approval)
    return AIApprovalSchema.model_validate(approval, from_attributes=True)


def apply_approved_file_edit(db: Session, approval: AIApprovalRequest) -> dict:
    """Write approved file edit safely after saving a local backup copy."""
    args = dict(approval.arguments_json or {})
    project_id = int(args["project_id"])
    rel_path = str(args["relative_path"])
    new_content = str(args["new_content"])

    project, resolved, clean_rel = _validate_target(db, project_id, rel_path)
    backup_path_str: str | None = None
    if resolved.exists():
        backup_dir = settings.resolved_data_dir / "ai-backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        backup_file = backup_dir / f"{stamp}_{uuid.uuid4().hex[:8]}_{resolved.name}.bak"
        backup_file.write_bytes(resolved.read_bytes())
        backup_path_str = str(backup_file)

    resolved.parent.mkdir(parents=True, exist_ok=True)
    resolved.write_text(new_content, encoding="utf-8")
    return {
        "applied": True,
        "project_id": project.id,
        "relative_path": clean_rel,
        "target_path": str(resolved),
        "backup_path": backup_path_str,
        "bytes_written": len(new_content.encode("utf-8")),
    }
