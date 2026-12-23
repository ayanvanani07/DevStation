"""Controlled, secret-redacted project & workspace context retrieval for AI requests."""

from __future__ import annotations

import fnmatch
import os
from pathlib import Path
import re
from typing import Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.ai.schemas import ContextItemPreview, ContextPreviewResponse, ContextSelectionConfig
from src.models.ai_assistant import AIMemory, AISettings
from src.models.project import Project
from src.models.quality import TestRun
from src.models.repository import Repository
from src.models.terminal_server import LocalServer
from src.models.workspace import Workspace
from src.servers.log_service import server_log_manager
from src.services import git_service
from src.terminal.pty_session import pty_session_registry
from src.terminal.terminal_service import list_command_history
from src.monitoring.event_registry import redact_text
from src.utils.path_security import PathValidationError, resolve_safe_subpath

_EXCLUDED_DIR_NAMES = {
    ".git",
    "node_modules",
    "venv",
    ".venv",
    "__pycache__",
    "dist",
    "build",
    ".pytest_cache",
    ".mypy_cache",
}
_SECRET_FILENAMES = {".env", ".env.local", ".env.production", ".env.development", "secrets.json", "id_rsa", "id_ed25519"}
_BINARY_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".exe", ".dll", ".pyd", ".whl", ".zip", ".db", ".sqlite", ".pdf", ".woff2"}
_EXTRA_SECRET_PATTERNS = [
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{16,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"),
]


def redact_ai_secrets(
    text: str,
    custom_patterns: Optional[List[Dict[str, str]]] = None,
) -> Tuple[str, int]:
    """Redact common API keys, private keys, URL secrets, and optional user regex patterns."""
    if not text:
        return "", 0
    cleaned = redact_text(text)
    count = 0 if cleaned == text else 1
    for pattern in _EXTRA_SECRET_PATTERNS:
        new_text, hits = pattern.subn("[REDACTED_SECRET]", cleaned)
        if hits:
            count += hits
            cleaned = new_text
    for item in (custom_patterns or []):
        pat_str = (item.get("pattern") or "").strip() if isinstance(item, dict) else ""
        if not pat_str:
            continue
        try:
            rx = re.compile(pat_str)
            new_text, hits = rx.subn("[REDACTED_CUSTOM]", cleaned)
            if hits:
                count += hits
                cleaned = new_text
        except re.error:
            continue
    return cleaned, count


def _load_aiignore_patterns(root: Path) -> List[str]:
    aiignore = root / ".aiignore"
    if not aiignore.is_file():
        return []
    patterns: List[str] = []
    try:
        for raw in aiignore.read_text(encoding="utf-8", errors="replace").splitlines():
            ln = raw.strip()
            if ln and not ln.startswith("#"):
                patterns.append(ln.rstrip("/"))
    except OSError:
        return []
    return patterns[:200]


def _matches_aiignore(rel_path: str, patterns: List[str]) -> bool:
    for pat in patterns:
        if fnmatch.fnmatch(rel_path, pat) or fnmatch.fnmatch(Path(rel_path).name, pat) or rel_path.startswith(pat + "/"):
            return True
    return False


def test_redaction_rules(
    db: Session,
    *,
    sample_text: str,
    extra_patterns: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, object]:
    settings_row = db.get(AISettings, 1)
    saved_patterns = list(settings_row.redaction_patterns_json or []) if settings_row else []
    patterns = extra_patterns if extra_patterns is not None else saved_patterns
    cleaned, count = redact_ai_secrets(sample_text, custom_patterns=patterns)
    matched_labels: List[str] = []
    for item in patterns:
        pat = (item.get("pattern") or "").strip() if isinstance(item, dict) else ""
        if not pat:
            continue
        try:
            if re.search(pat, sample_text):
                matched_labels.append(str(item.get("label") or pat))
        except re.error:
            continue
    return {"sanitized_text": cleaned, "redactions_count": count, "matched_labels": matched_labels}


def list_project_mention_files(db: Session, project_id: int, query: str = "", limit: int = 40) -> List[str]:
    proj = db.get(Project, project_id)
    if proj is None:
        return []
    root = Path(proj.path).resolve()
    if not root.is_dir():
        return []
    settings_row = db.get(AISettings, 1)
    aiignore = _load_aiignore_patterns(root) if (settings_row is None or getattr(settings_row, "aiignore_enabled", True)) else []
    q = (query or "").strip().lower()
    out: List[str] = []
    for p in root.rglob("*"):
        if len(out) >= limit:
            break
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if is_sensitive_or_excluded_path(rel) or _matches_aiignore(rel, aiignore):
            continue
        if q and q not in rel.lower():
            continue
        out.append(rel)
    return out


def is_sensitive_or_excluded_path(rel_path: str) -> bool:
    norm = (rel_path or "").replace("\\", "/").strip("/")
    parts = [p for p in norm.split("/") if p]
    if not parts:
        return False
    lower_parts = [p.lower() for p in parts]
    if any(p in _EXCLUDED_DIR_NAMES for p in lower_parts):
        return True
    filename = lower_parts[-1]
    if filename in _SECRET_FILENAMES:
        return True
    if filename.startswith(".env.") and filename not in {".env.example", ".env.sample", ".env.template"}:
        return True
    if any(filename.endswith(ext) for ext in (".pem", ".key", ".pfx", ".p12", ".kdbx")):
        return True
    if Path(filename).suffix.lower() in _BINARY_EXTENSIONS:
        return True
    return False


def _add_item(
    items: List[ContextItemPreview],
    *,
    source_type: str,
    label: str,
    raw_text: str,
    path: Optional[str],
    redact_enabled: bool,
    remaining_budget: int,
    per_item_cap: int = 8000,
    custom_patterns: Optional[List[Dict[str, str]]] = None,
) -> int:
    if remaining_budget <= 100 or not raw_text.strip():
        return remaining_budget
    redacted_count = 0
    text = raw_text
    if redact_enabled:
        text, redacted_count = redact_ai_secrets(text, custom_patterns=custom_patterns)
    cap = min(per_item_cap, remaining_budget)
    truncated = len(text) > cap
    bounded = text[:cap] + ("\n...[truncated context]" if truncated else "")
    items.append(
        ContextItemPreview(
            source_type=source_type,
            label=label,
            path=path,
            char_count=len(bounded),
            redacted_count=redacted_count,
            truncated=truncated,
            preview_excerpt=bounded,
        )
    )
    return max(0, remaining_budget - len(bounded))


def build_context_preview(
    db: Session,
    *,
    settings_row: AISettings,
    project_id: Optional[int],
    workspace_id: Optional[int],
    context_scope: str,
    config: ContextSelectionConfig,
    is_external_provider: bool = False,
) -> ContextPreviewResponse:
    if context_scope == "message" or not settings_row.allow_project_context:
        reason = None if settings_row.allow_project_context else "Project context sharing is disabled in AI Settings."
        return ContextPreviewResponse(
            allowed=settings_row.allow_project_context,
            external_data_warning=reason,
            total_chars=0,
            total_redactions=0,
            items=[],
            rendered_context="",
        )

    redact_enabled = bool(settings_row.redact_secrets)
    custom_patterns = list(getattr(settings_row, "redaction_patterns_json", []) or [])
    aiignore_enabled = bool(getattr(settings_row, "aiignore_enabled", True))
    budget = max(1000, min(settings_row.max_context_chars, 120000))
    items: List[ContextItemPreview] = []
    excluded: List[str] = []

    target_project_ids: List[int] = list(dict.fromkeys(config.project_ids))
    if project_id and project_id not in target_project_ids:
        target_project_ids.insert(0, project_id)
    effective_ws_id = config.workspace_id or workspace_id
    if context_scope == "workspace" and effective_ws_id:
        ws = db.get(Workspace, effective_ws_id)
        if ws is not None:
            for p in ws.projects:
                if p.id not in target_project_ids:
                    target_project_ids.append(p.id)

    projects: List[Project] = []
    for pid in target_project_ids[:5]:
        proj = db.get(Project, pid)
        if proj is not None:
            projects.append(proj)

    # 1. Project metadata & detected technologies (lightweight, high-signal)
    for proj in projects:
        techs = ", ".join(t.name for t in proj.technologies) or "unknown"
        summary = (
            f"Project: {proj.name} (id={proj.id})\n"
            f"Path: {proj.path}\n"
            f"Primary Technology: {proj.primary_technology}\n"
            f"Detected Stack: {techs}\n"
            f"Package Manager: {proj.package_manager or 'unknown'}\n"
            f"Description: {proj.description or 'N/A'}"
        )
        budget = _add_item(
            items,
            source_type="project",
            label=f"Project Overview: {proj.name}",
            raw_text=summary,
            path=proj.path,
            redact_enabled=redact_enabled,
            remaining_budget=budget,
            per_item_cap=2000,
            custom_patterns=custom_patterns,
        )

    # 1b. Approved user & project-scoped AI memory rules
    mem_stmt = select(AIMemory).where(
        AIMemory.enabled.is_(True),
        AIMemory.user_approved.is_(True),
    )
    all_mems = db.execute(mem_stmt).scalars().all()
    scoped_mems = [
        m
        for m in all_mems
        if getattr(m, "status", "approved") == "approved"
        and (m.project_id is None or m.project_id in target_project_ids)
    ]
    if scoped_mems:
        mem_lines = [f"- [{m.memory_type}] {m.title}: {m.content}" for m in scoped_mems[:12]]
        budget = _add_item(
            items,
            source_type="memory",
            label="Saved AI Rules & Memory",
            raw_text="\n".join(mem_lines),
            path=None,
            redact_enabled=redact_enabled,
            remaining_budget=budget,
            per_item_cap=2500,
            custom_patterns=custom_patterns,
        )

    # 2. Explicitly selected code / error text pasted by user
    if config.selected_code and config.selected_code.strip():
        budget = _add_item(
            items,
            source_type="selected_code",
            label="Selected Code Snippet",
            raw_text=config.selected_code,
            path=None,
            redact_enabled=redact_enabled,
            remaining_budget=budget,
            custom_patterns=custom_patterns,
        )
    if config.error_text and config.error_text.strip():
        budget = _add_item(
            items,
            source_type="error",
            label="Error / Stack Trace Input",
            raw_text=config.error_text,
            path=None,
            redact_enabled=redact_enabled,
            remaining_budget=budget,
            custom_patterns=custom_patterns,
        )

    # 3. Explicitly selected project files (strict path traversal + secret + .aiignore filter)
    for rel in config.file_paths[:12]:
        clean_rel = rel.strip().replace("\\", "/")
        if not clean_rel:
            continue
        if is_sensitive_or_excluded_path(clean_rel):
            excluded.append(f"{clean_rel} (excluded sensitive/binary/build path)")
            continue
        loaded = False
        for proj in projects:
            try:
                proj_root = Path(proj.path)
                if aiignore_enabled and _matches_aiignore(clean_rel, _load_aiignore_patterns(proj_root)):
                    excluded.append(f"{clean_rel} (excluded by .aiignore)")
                    loaded = True
                    break
                safe_path = resolve_safe_subpath(proj_root, clean_rel)
                if safe_path.is_file():
                    if safe_path.stat().st_size > 256 * 1024:
                        excluded.append(f"{clean_rel} (>256 KB size cap)")
                        loaded = True
                        break
                    content = safe_path.read_text(encoding="utf-8", errors="replace")
                    budget = _add_item(
                        items,
                        source_type="file",
                        label=f"File: {proj.name}/{clean_rel}",
                        raw_text=content,
                        path=clean_rel,
                        redact_enabled=redact_enabled,
                        remaining_budget=budget,
                        per_item_cap=9000,
                        custom_patterns=custom_patterns,
                    )
                    loaded = True
                    break
            except (PathValidationError, OSError):
                continue
        if not loaded and clean_rel not in [e.split(" ")[0] for e in excluded]:
            excluded.append(f"{clean_rel} (not found inside selected project roots)")

    # 4. Optional Git changes & diffs via Git service
    if config.include_git_diff and projects:
        for proj in projects[:2]:
            repo_row = db.execute(
                select(Repository).where(Repository.project_id == proj.id)
            ).scalar_one_or_none()
            if repo_row is not None:
                try:
                    diff_res = git_service.get_repository_diff(db, repo_row.id, staged=False)
                    if diff_res.raw_diff.strip():
                        budget = _add_item(
                            items,
                            source_type="git_diff",
                            label=f"Git Unstaged Diff: {repo_row.repository_name}",
                            raw_text=diff_res.raw_diff,
                            path=repo_row.repository_path,
                            redact_enabled=redact_enabled,
                            remaining_budget=budget,
                            per_item_cap=7000,
                        )
                except Exception:
                    pass

    # 5. Optional Terminal output / history
    if config.include_terminal_output:
        term_text = ""
        if config.terminal_session_uid:
            live = pty_session_registry.get(config.terminal_session_uid)
            if live:
                term_text = live.recent_output()[-4000:]
        if not term_text:
            pid_filter = projects[0].id if len(projects) == 1 else None
            hist = list_command_history(db, project_id=pid_filter, limit=15)
            term_text = "\n".join(
                f"[{h.shell_type}] {h.working_directory}> {h.command_redacted}" for h in hist
            )
        if term_text.strip():
            budget = _add_item(
                items,
                source_type="terminal",
                label="Recent Terminal Output / History",
                raw_text=term_text,
                path=None,
                redact_enabled=redact_enabled,
                remaining_budget=budget,
                per_item_cap=4000,
            )

    # 6. Optional Local Server Logs
    if config.include_server_logs:
        srv_ids: List[int] = []
        if config.server_id:
            srv_ids.append(config.server_id)
        elif projects:
            rows = (
                db.execute(
                    select(LocalServer).where(LocalServer.project_id.in_([p.id for p in projects]))
                )
                .scalars()
                .all()
            )
            srv_ids.extend([r.id for r in rows[:2]])
        for sid in srv_ids:
            srv = db.get(LocalServer, sid)
            lines, _ = server_log_manager.tail(sid, limit=60)
            if lines:
                budget = _add_item(
                    items,
                    source_type="server_logs",
                    label=f"Server Logs: {srv.name if srv else sid}",
                    raw_text="\n".join(lines),
                    path=None,
                    redact_enabled=redact_enabled,
                    remaining_budget=budget,
                    per_item_cap=4000,
                )

    # 7. Optional Test Results
    if config.include_test_results and projects:
        runs = (
            db.execute(
                select(TestRun)
                .where(TestRun.project_id.in_([p.id for p in projects]))
                .order_by(TestRun.id.desc())
                .limit(5)
            )
            .scalars()
            .all()
        )
        if runs:
            text = "\n".join(
                f"- Run #{r.id}: {r.framework} status={r.status} total={r.total_tests} failed={r.failed_tests} ({r.command})"
                for r in runs
            )
            budget = _add_item(
                items,
                source_type="tests",
                label="Recent Test Runs",
                raw_text=text,
                path=None,
                redact_enabled=redact_enabled,
                remaining_budget=budget,
                per_item_cap=3000,
            )

    # 8. Optional Documentation README excerpt
    if config.include_docs:
        for proj in projects[:2]:
            readme = Path(proj.path) / "README.md"
            if readme.is_file():
                try:
                    raw = readme.read_text(encoding="utf-8", errors="replace")[:4000]
                    budget = _add_item(
                        items,
                        source_type="docs",
                        label=f"README.md ({proj.name})",
                        raw_text=raw,
                        path="README.md",
                        redact_enabled=redact_enabled,
                        remaining_budget=budget,
                        per_item_cap=4000,
                    )
                except OSError:
                    pass

    rendered_parts = [f"### {item.label}\n{item.preview_excerpt}" for item in items]
    rendered = "\n\n".join(rendered_parts)
    warning = (
        "Selected context items will be transmitted to the configured external AI provider (secrets redacted)."
        if is_external_provider and items
        else None
    )
    return ContextPreviewResponse(
        allowed=True,
        external_data_warning=warning,
        total_chars=len(rendered),
        total_redactions=sum(i.redacted_count for i in items),
        excluded_files=excluded,
        items=items,
        rendered_context=rendered,
    )
