"""Local Project Indexing & Chunk Retrieval (SQLite-backed, zero paid embeddings)."""

from __future__ import annotations

from datetime import datetime, timezone
import fnmatch
from pathlib import Path
import re
from typing import Dict, List

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from src.ai.context_service import _load_aiignore_patterns, is_sensitive_or_excluded_path, redact_ai_secrets
from src.models.ai_assistant import AIProjectChunk, AISettings
from src.models.project import Project

_ALLOWED_TEXT_EXTS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".json", ".md", ".txt", ".yml", ".yaml",
    ".toml", ".sql", ".css", ".html", ".sh", ".ps1", ".bat", ".ini", ".cfg",
}
_SYMBOL_RE = re.compile(r"^\s*(?:def|async\s+def|class|function|export\s+(?:async\s+)?function|export\s+(?:const|class)|router\.)\s*([A-Za-z_][A-Za-z0-9_]*)", re.MULTILINE)
_WORD_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{1,40}")


def _load_gitignore_patterns(root: Path) -> List[str]:
    gi = root / ".gitignore"
    if not gi.is_file():
        return []
    patterns = []
    try:
        for raw in gi.read_text(encoding="utf-8", errors="replace").splitlines():
            ln = raw.strip()
            if ln and not ln.startswith("#"):
                patterns.append(ln.rstrip("/"))
    except OSError:
        return []
    return patterns[:200]


def _matches_gitignore(rel: str, patterns: List[str]) -> bool:
    for pat in patterns:
        if fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(Path(rel).name, pat) or rel.startswith(pat + "/"):
            return True
    return False


def index_project_chunks(db: Session, project_id: int, *, max_files: int = 300) -> Dict[str, object]:
    """Index safe source/doc files of a registered project into ai_project_chunks locally."""
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")

    root = Path(project.path).resolve()
    if not root.exists():
        raise HTTPException(status_code=404, detail="Project root directory does not exist.")

    gi_patterns = _load_gitignore_patterns(root)
    settings_row = db.get(AISettings, 1)
    if settings_row is None or getattr(settings_row, "aiignore_enabled", True):
        gi_patterns.extend(_load_aiignore_patterns(root))
    db.execute(delete(AIProjectChunk).where(AIProjectChunk.project_id == project_id))

    files_indexed = 0
    chunks_created = 0
    now_dt = datetime.now(timezone.utc)

    for path in root.rglob("*"):
        if files_indexed >= max_files:
            break
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if is_sensitive_or_excluded_path(rel) or _matches_gitignore(rel, gi_patterns):
            continue
        if path.suffix.lower() not in _ALLOWED_TEXT_EXTS and path.name not in {"Dockerfile", "Makefile", "README"}:
            continue
        try:
            if path.stat().st_size > 160 * 1024:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        redacted, _ = redact_ai_secrets(text)
        lines = redacted.splitlines()
        if not lines:
            continue
        files_indexed += 1
        chunk_size = 60
        for idx, start in enumerate(range(0, len(lines), chunk_size)):
            end = min(len(lines), start + chunk_size)
            slice_text = "\n".join(lines[start:end])
            symbols = ",".join(_SYMBOL_RE.findall(slice_text)[:20])
            db.add(
                AIProjectChunk(
                    project_id=project_id,
                    relative_path=rel,
                    chunk_index=idx,
                    symbols=symbols,
                    content=slice_text[:4000],
                    line_start=start + 1,
                    line_end=end,
                    updated_at=now_dt,
                )
            )
            chunks_created += 1

    db.commit()
    return {
        "project_id": project_id,
        "files_indexed": files_indexed,
        "chunks_created": chunks_created,
        "indexed_at": now_dt.isoformat(),
    }


def retrieve_relevant_chunks(db: Session, project_id: int, query: str, *, limit: int = 6) -> List[Dict[str, object]]:
    """Score local project chunks against query keywords & code symbols (zero external calls)."""
    rows = db.execute(select(AIProjectChunk).where(AIProjectChunk.project_id == project_id)).scalars().all()
    if not rows:
        index_project_chunks(db, project_id)
        rows = db.execute(select(AIProjectChunk).where(AIProjectChunk.project_id == project_id)).scalars().all()

    terms = [t.lower() for t in _WORD_RE.findall(query or "")]
    if not terms:
        return [
            {
                "relative_path": r.relative_path,
                "line_start": r.line_start,
                "line_end": r.line_end,
                "symbols": r.symbols,
                "excerpt": r.content[:800],
                "score": 1,
            }
            for r in rows[:limit]
        ]

    scored = []
    for r in rows:
        hay_path = r.relative_path.lower()
        hay_sym = (r.symbols or "").lower()
        hay_body = r.content.lower()
        score = 0
        for term in set(terms):
            if term in hay_sym:
                score += 6
            if term in hay_path:
                score += 4
            hits = hay_body.count(term)
            if hits:
                score += min(hits, 5)
        if score > 0:
            scored.append((score, r))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [
        {
            "relative_path": r.relative_path,
            "line_start": r.line_start,
            "line_end": r.line_end,
            "symbols": r.symbols,
            "excerpt": r.content[:1200],
            "score": sc,
        }
        for sc, r in scored[:limit]
    ]


def get_project_index_stats(db: Session, project_id: int) -> Dict[str, object]:
    rows = db.execute(select(AIProjectChunk).where(AIProjectChunk.project_id == project_id)).scalars().all()
    files = {r.relative_path for r in rows}
    last_updated = max((r.updated_at for r in rows), default=None)
    return {
        "project_id": project_id,
        "files_count": len(files),
        "chunks_count": len(rows),
        "last_indexed_at": last_updated.isoformat() if last_updated else None,
    }


def clear_project_index(db: Session, project_id: int) -> Dict[str, object]:
    deleted = db.execute(delete(AIProjectChunk).where(AIProjectChunk.project_id == project_id)).rowcount
    db.commit()
    return {"project_id": project_id, "cleared": True, "deleted_chunks": int(deleted or 0)}
