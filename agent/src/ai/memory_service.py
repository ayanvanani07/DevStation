"""User-controlled scoped AI memory rejecting embedded credentials."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.ai.context_service import redact_ai_secrets
from src.ai.schemas import AIMemoryCreate, AIMemorySchema, AIMemoryUpdate
from src.models.ai_assistant import AIMemory
from src.models.project import Project
from src.utils.path_security import PathValidationError, resolve_safe_subpath

_CREDENTIAL_KEY_RE = re.compile(
    r"(?:password|api[_-]?key|secret|private[_-]?key|token)\s*[:=]\s*[^\s,;]{6,}",
    re.IGNORECASE,
)


def _ensure_no_secrets(title: str, content: str) -> None:
    for text in (title, content):
        _, redactions = redact_ai_secrets(text)
        if redactions > 0 or _CREDENTIAL_KEY_RE.search(text):
            raise HTTPException(
                status_code=400,
                detail="Secrets, passwords, private keys, or API tokens cannot be saved in AI Memory. Use DPAPI Secret Vault instead.",
            )


def list_memories(
    db: Session,
    *,
    memory_type: Optional[str] = None,
    project_id: Optional[int] = None,
    status_filter: Optional[str] = None,
) -> List[AIMemorySchema]:
    stmt = select(AIMemory)
    if memory_type:
        stmt = stmt.where(AIMemory.memory_type == memory_type)
    if project_id is not None:
        stmt = stmt.where(AIMemory.project_id == project_id)
    if status_filter:
        stmt = stmt.where(AIMemory.status == status_filter)
    rows = db.execute(stmt.order_by(AIMemory.updated_at.desc(), AIMemory.id.desc())).scalars().all()
    return [AIMemorySchema.model_validate(r, from_attributes=True) for r in rows]


def create_memory(db: Session, payload: AIMemoryCreate) -> AIMemorySchema:
    _ensure_no_secrets(payload.title, payload.content)
    if payload.project_id is not None and db.get(Project, payload.project_id) is None:
        raise HTTPException(status_code=404, detail="Referenced project not found.")
    is_proposed = payload.status == "proposed"
    row = AIMemory(
        memory_type=payload.memory_type,
        project_id=payload.project_id,
        title=payload.title.strip(),
        content=payload.content.strip(),
        enabled=False if is_proposed else payload.enabled,
        user_approved=False if is_proposed else payload.user_approved,
        status=payload.status,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return AIMemorySchema.model_validate(row, from_attributes=True)


def update_memory(db: Session, memory_id: int, payload: AIMemoryUpdate) -> AIMemorySchema:
    row = db.get(AIMemory, memory_id)
    if row is None:
        raise HTTPException(status_code=404, detail="AI memory record not found.")
    new_title = payload.title.strip() if payload.title is not None else row.title
    new_content = payload.content.strip() if payload.content is not None else row.content
    _ensure_no_secrets(new_title, new_content)
    row.title = new_title
    row.content = new_content
    if payload.enabled is not None:
        row.enabled = payload.enabled
    if payload.user_approved is not None:
        row.user_approved = payload.user_approved
    db.commit()
    db.refresh(row)
    return AIMemorySchema.model_validate(row, from_attributes=True)


def delete_memory(db: Session, memory_id: int) -> dict:
    row = db.get(AIMemory, memory_id)
    if row is None:
        raise HTTPException(status_code=404, detail="AI memory record not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": memory_id}


def decide_proposed_memory(db: Session, memory_id: int, *, approved: bool) -> AIMemorySchema:
    row = db.get(AIMemory, memory_id)
    if row is None:
        raise HTTPException(status_code=404, detail="AI memory record not found.")
    row.status = "approved" if approved else "rejected"
    row.user_approved = approved
    row.enabled = approved
    db.commit()
    db.refresh(row)
    return AIMemorySchema.model_validate(row, from_attributes=True)


def read_project_rules_file(db: Session, project_id: int) -> Dict[str, object]:
    proj = db.get(Project, project_id)
    if proj is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    root = Path(proj.path)
    out = []
    for rel in (".devstation-rules", "AGENTS.md"):
        try:
            p = resolve_safe_subpath(root, rel)
            out.append({
                "file": rel,
                "exists": p.is_file(),
                "content": p.read_text(encoding="utf-8", errors="replace")[:12000] if p.is_file() else "",
            })
        except (PathValidationError, OSError):
            out.append({"file": rel, "exists": False, "content": ""})
    return {"project_id": proj.id, "project_name": proj.name, "files": out}


def sync_memory_to_rules_file(db: Session, *, project_id: int, target_file: str) -> Dict[str, object]:
    if target_file not in {".devstation-rules", "AGENTS.md"}:
        raise HTTPException(status_code=400, detail="Rules sync only writes to '.devstation-rules' or 'AGENTS.md'.")
    proj = db.get(Project, project_id)
    if proj is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    try:
        dest = resolve_safe_subpath(Path(proj.path), target_file)
    except PathValidationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    rows = (
        db.execute(
            select(AIMemory)
            .where(AIMemory.enabled.is_(True), AIMemory.user_approved.is_(True))
            .order_by(AIMemory.id.asc())
        )
        .scalars()
        .all()
    )
    scoped = [
        r for r in rows if r.status == "approved" and (r.project_id is None or r.project_id == project_id)
    ]
    lines = [
        f"# DevStation AI Rules ({proj.name})",
        "",
        "<!-- Managed cleanly by DevStation AI Permissions & Memory -->",
        "",
    ]
    for r in scoped:
        _ensure_no_secrets(r.title, r.content)
        scope_tag = f"project:{proj.name}" if r.project_id else r.memory_type
        lines.append(f"## {r.title} [{scope_tag}]")
        lines.append(r.content)
        lines.append("")
    payload_text = "\n".join(lines).rstrip() + "\n"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(payload_text, encoding="utf-8")
    return {
        "synced": True,
        "project_id": proj.id,
        "target_file": target_file,
        "path": str(dest),
        "rules_count": len(scoped),
    }
