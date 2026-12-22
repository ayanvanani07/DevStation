"""User-controlled scoped AI memory rejecting embedded credentials."""

from __future__ import annotations

import re
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.ai.context_service import redact_ai_secrets
from src.ai.schemas import AIMemoryCreate, AIMemorySchema, AIMemoryUpdate
from src.models.ai_assistant import AIMemory
from src.models.project import Project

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
) -> List[AIMemorySchema]:
    stmt = select(AIMemory)
    if memory_type:
        stmt = stmt.where(AIMemory.memory_type == memory_type)
    if project_id is not None:
        stmt = stmt.where(AIMemory.project_id == project_id)
    rows = db.execute(stmt.order_by(AIMemory.updated_at.desc(), AIMemory.id.desc())).scalars().all()
    return [AIMemorySchema.model_validate(r, from_attributes=True) for r in rows]


def create_memory(db: Session, payload: AIMemoryCreate) -> AIMemorySchema:
    _ensure_no_secrets(payload.title, payload.content)
    if payload.project_id is not None and db.get(Project, payload.project_id) is None:
        raise HTTPException(status_code=404, detail="Referenced project not found.")
    row = AIMemory(
        memory_type=payload.memory_type,
        project_id=payload.project_id,
        title=payload.title.strip(),
        content=payload.content.strip(),
        enabled=payload.enabled,
        user_approved=payload.user_approved,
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
