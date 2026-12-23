"""Assisted File Editing with diff previews, path guards, backups & explicit approvals."""

from __future__ import annotations

from datetime import datetime, timezone
import difflib
from pathlib import Path
from typing import List, Optional
import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from config import settings
from src.ai.context_service import is_sensitive_or_excluded_path
from src.ai.schemas import AIApprovalSchema, AIFileSnapshotSchema, AIProposedFileEditRequest
from src.core.ws_events import ws_event_hub
from src.models.ai_assistant import AIApprovalRequest, AIFileSnapshot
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
            "before_content": old_text,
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
    ws_event_hub.publish(
        "ai.approval.requested",
        {"approval_id": approval.id, "action_type": approval.action_type, "title": approval.title},
    )
    return AIApprovalSchema.model_validate(approval, from_attributes=True)


def _apply_hunk_selection(before_text: str, after_text: str, approved_hunks: Optional[List[int]]) -> str:
    """Apply either the full proposed file or only selected SequenceMatcher diff hunks."""
    if approved_hunks is None:
        return after_text
    selected = set(approved_hunks)
    old_lines = before_text.splitlines(keepends=True)
    new_lines = after_text.splitlines(keepends=True)
    matcher = difflib.SequenceMatcher(None, old_lines, new_lines)
    merged: List[str] = []
    hunk_idx = 0
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            merged.extend(old_lines[i1:i2])
        else:
            if hunk_idx in selected:
                merged.extend(new_lines[j1:j2])
            else:
                merged.extend(old_lines[i1:i2])
            hunk_idx += 1
    return "".join(merged)


def apply_approved_file_edit(
    db: Session,
    approval: AIApprovalRequest,
    *,
    approved_hunks: Optional[List[int]] = None,
) -> dict:
    """Write approved file edit safely after saving a local backup copy and AIFileSnapshot."""
    args = dict(approval.arguments_json or {})
    project_id = int(args["project_id"])
    rel_path = str(args["relative_path"])
    proposed_content = str(args["new_content"])

    project, resolved, clean_rel = _validate_target(db, project_id, rel_path)
    file_existed = resolved.exists()
    before_content = ""
    backup_path_str: str | None = None
    if file_existed:
        before_content = resolved.read_text(encoding="utf-8", errors="replace")
        backup_dir = settings.resolved_data_dir / "ai-backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        backup_file = backup_dir / f"{stamp}_{uuid.uuid4().hex[:8]}_{resolved.name}.bak"
        backup_file.write_bytes(resolved.read_bytes())
        backup_path_str = str(backup_file)

    final_content = _apply_hunk_selection(before_content, proposed_content, approved_hunks)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    resolved.write_text(final_content, encoding="utf-8")

    snap = AIFileSnapshot(
        project_id=project.id,
        approval_id=approval.id,
        relative_path=clean_rel,
        file_existed=file_existed,
        before_content=before_content if file_existed else None,
        after_content=final_content,
        backup_path=backup_path_str,
        reverted=False,
    )
    db.add(snap)
    db.commit()
    db.refresh(snap)

    return {
        "applied": True,
        "snapshot_id": snap.id,
        "project_id": project.id,
        "relative_path": clean_rel,
        "target_path": str(resolved),
        "backup_path": backup_path_str,
        "bytes_written": len(final_content.encode("utf-8")),
    }


def list_snapshots(db: Session, project_id: Optional[int] = None, limit: int = 40) -> List[AIFileSnapshotSchema]:
    stmt = select(AIFileSnapshot).order_by(AIFileSnapshot.id.desc()).limit(min(max(limit, 1), 100))
    if project_id is not None:
        stmt = stmt.where(AIFileSnapshot.project_id == project_id)
    rows = db.execute(stmt).scalars().all()
    return [AIFileSnapshotSchema.model_validate(r, from_attributes=True) for r in rows]


def undo_snapshot(db: Session, snapshot_id: int) -> AIFileSnapshotSchema:
    snap = db.get(AIFileSnapshot, snapshot_id)
    if snap is None:
        raise HTTPException(status_code=404, detail="File snapshot not found.")
    if snap.reverted:
        raise HTTPException(status_code=409, detail="Snapshot was already reverted.")

    _, resolved, _clean = _validate_target(db, snap.project_id, snap.relative_path)
    if resolved.exists():
        backup_dir = settings.resolved_data_dir / "ai-backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        (backup_dir / f"preundo_{stamp}_{uuid.uuid4().hex[:6]}_{resolved.name}.bak").write_bytes(resolved.read_bytes())

    if snap.file_existed:
        resolved.parent.mkdir(parents=True, exist_ok=True)
        resolved.write_text(snap.before_content or "", encoding="utf-8")
    else:
        if resolved.exists():
            resolved.unlink()

    snap.reverted = True
    snap.reverted_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(snap)
    return AIFileSnapshotSchema.model_validate(snap, from_attributes=True)
