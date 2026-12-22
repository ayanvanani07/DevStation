"""Project documentation discovery, tree building, and incremental search indexing."""

from __future__ import annotations

import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.integrations.documentation.markdown_renderer import extract_markdown_metadata
from src.models.documentation import DocumentationIndex
from src.models.project import Project
from src.schema.documentation_schema import (
    DocumentationDiscoveryResponse,
    DocumentationFileEntrySchema,
    DocumentationTreeNodeSchema,
)
from src.utils.path_security import (
    PathValidationError,
    is_sensitive_filename,
    validate_project_directory,
)

DEFAULT_IGNORED_DIRS: Set[str] = {
    ".git",
    "node_modules",
    "venv",
    ".venv",
    "env",
    "dist",
    "build",
    "__pycache__",
    ".pytest_cache",
    "target",
    ".next",
    ".nuxt",
    "vendor",
    "coverage",
    ".idea",
    ".vscode",
}

_BINARY_EXTS: Set[str] = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp",
    ".exe", ".dll", ".so", ".dylib", ".bin", ".pyc", ".pyo",
    ".zip", ".tar", ".gz", ".7z", ".rar", ".pdf", ".woff", ".woff2", ".ttf",
    ".mp3", ".mp4", ".wav", ".sqlite", ".db",
}

_SPECIAL_REF_PREFIXES = (
    "readme",
    "contributing",
    "changelog",
    "license",
    "security",
    "code_of_conduct",
)

_CONFIG_FILES: Set[str] = {
    ".env.example",
    ".env.sample",
    ".env.template",
    "package.json",
    "pyproject.toml",
    "requirements.txt",
    "requirements-dev.txt",
    "tsconfig.json",
    "vite.config.js",
    "vite.config.ts",
    "compose.yaml",
    "compose.yml",
    "docker-compose.yaml",
    "docker-compose.yml",
}

_MAX_INDEX_FILE_BYTES = 256 * 1024
_MAX_SCANNED_ENTRIES = 3000


def resolve_doc_project_root(db: Session, project_id: int) -> Tuple[Project, Path]:
    project = db.query(Project).filter(Project.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found.")
    try:
        root, _ = validate_project_directory(project.path)
    except PathValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return project, root


def _classify_file(rel_posix: str, filename: str, head_text: str) -> Optional[str]:
    low_name = filename.lower()
    low_rel = rel_posix.lower()

    if is_sensitive_filename(filename):
        return None
    if any(low_name.endswith(ext) for ext in _BINARY_EXTS):
        return None

    if low_name in _CONFIG_FILES:
        return "config"

    if low_name.endswith((".yaml", ".yml", ".json")):
        if (
            "openapi" in low_name
            or "swagger" in low_name
            or '"openapi"' in head_text
            or "openapi:" in head_text
            or '"swagger"' in head_text
            or "swagger:" in head_text
        ):
            return "openapi"
        if low_rel.startswith(("docs/", "documentation/")):
            return "reference"
        return None

    if low_name.endswith((".md", ".mdx", ".rst", ".txt")):
        if any(low_name.startswith(p) for p in _SPECIAL_REF_PREFIXES):
            return "reference"
        if low_name.endswith((".md", ".mdx")) or low_rel.startswith(("docs/", "documentation/")):
            return "markdown"
        return None

    if any(low_name == p or low_name.startswith(f"{p}.") for p in _SPECIAL_REF_PREFIXES):
        return "reference"

    return None


def _looks_binary(raw: bytes) -> bool:
    return b"\x00" in raw[:2048]


def _walk_project_docs(
    root: Path,
    ignored_dirs: Set[str],
) -> List[Tuple[str, Path, str, bytes]]:
    discovered: List[Tuple[str, Path, str, bytes]] = []
    scanned = 0

    for current_dir, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames if d not in ignored_dirs and not d.startswith(".git")
        )
        cur_path = Path(current_dir)
        for fname in sorted(filenames):
            scanned += 1
            if scanned > _MAX_SCANNED_ENTRIES:
                return discovered
            full = cur_path / fname
            if is_sensitive_filename(fname):
                continue
            if any(fname.lower().endswith(ext) for ext in _BINARY_EXTS):
                continue
            try:
                rel = str(full.relative_to(root)).replace("\\", "/")
                stat = full.stat()
                if stat.st_size > _MAX_INDEX_FILE_BYTES:
                    # Inspect header only for classification without indexing huge content
                    with full.open("rb") as fh:
                        sample = fh.read(4096)
                else:
                    sample = full.read_bytes()
            except OSError:
                continue

            if _looks_binary(sample):
                continue
            head_text = sample[:2048].decode("utf-8", errors="ignore")
            category = _classify_file(rel, fname, head_text)
            if category is not None:
                discovered.append((rel, full, category, sample))

    return discovered


def upsert_index_entry(
    db: Session,
    project_id: int,
    rel_path: str,
    category: str,
    text_content: str,
) -> Tuple[Optional[str], List[str]]:
    """Incrementally update search index metadata (no secrets or full files stored)."""
    digest = hashlib.sha256(text_content.encode("utf-8", errors="ignore")).hexdigest()
    existing = (
        db.query(DocumentationIndex)
        .filter(
            DocumentationIndex.project_id == project_id,
            DocumentationIndex.file_path == rel_path,
        )
        .first()
    )
    if existing is not None and existing.content_hash == digest:
        return existing.title, list(existing.headings or [])

    if category in ("markdown", "reference"):
        title, headings, excerpt = extract_markdown_metadata(text_content)
    elif category == "config":
        title = Path(rel_path).name
        headings = []
        excerpt = ""  # Do not index arbitrary config body content into search excerpts
    else:
        title = Path(rel_path).name
        headings = []
        excerpt = text_content[:400]

    if existing is None:
        db.add(
            DocumentationIndex(
                project_id=project_id,
                file_path=rel_path,
                file_type=category,
                title=title,
                headings=headings,
                search_excerpt=excerpt,
                content_hash=digest,
            )
        )
    else:
        existing.file_type = category
        existing.title = title
        existing.headings = headings
        existing.search_excerpt = excerpt
        existing.content_hash = digest
        existing.indexed_at = datetime.now(timezone.utc)

    return title, headings


def discover_project_documentation(
    db: Session,
    project_id: int,
    extra_ignored_dirs: Optional[Iterable[str]] = None,
) -> DocumentationDiscoveryResponse:
    """Scan a registered project cleanly for docs, OpenAPI specs, and safe config files."""
    project, root = resolve_doc_project_root(db, project_id)
    ignored = set(DEFAULT_IGNORED_DIRS)
    if extra_ignored_dirs:
        ignored.update(d.strip() for d in extra_ignored_dirs if d and d.strip())

    raw_items = _walk_project_docs(root, ignored)
    entries: List[DocumentationFileEntrySchema] = []
    found_paths: Set[str] = set()

    for rel, full, category, sample in raw_items:
        found_paths.add(rel)
        text = sample.decode("utf-8", errors="ignore")
        title, headings = upsert_index_entry(db, project.id, rel, category, text)
        stat = full.stat()
        entries.append(
            DocumentationFileEntrySchema(
                project_id=project.id,
                file_path=rel,
                name=full.name,
                category=category,
                size_bytes=stat.st_size,
                modified_at=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
                title=title,
                headings=headings,
            )
        )

    # Remove stale index rows for files that no longer exist
    existing_rows = (
        db.query(DocumentationIndex)
        .filter(DocumentationIndex.project_id == project.id)
        .all()
    )
    for row in existing_rows:
        if row.file_path not in found_paths:
            db.delete(row)

    db.commit()

    return DocumentationDiscoveryResponse(
        project_id=project.id,
        project_name=project.name,
        project_path=str(root),
        ignored_dirs=sorted(ignored),
        total_files=len(entries),
        markdown_count=sum(1 for e in entries if e.category in ("markdown", "reference")),
        openapi_count=sum(1 for e in entries if e.category == "openapi"),
        config_count=sum(1 for e in entries if e.category == "config"),
        files=entries,
    )


def build_documentation_tree(files: List[DocumentationFileEntrySchema]) -> List[DocumentationTreeNodeSchema]:
    """Convert flat relative file entries into a sorted directory/file hierarchy."""
    root_map: Dict[str, dict] = {}

    for item in files:
        parts = item.file_path.split("/")
        cursor = root_map
        for idx, part in enumerate(parts):
            is_last = idx == len(parts) - 1
            if part not in cursor:
                cursor[part] = {
                    "name": part,
                    "path": "/".join(parts[: idx + 1]),
                    "node_type": "file" if is_last else "directory",
                    "category": item.category if is_last else None,
                    "children": {},
                }
            cursor = cursor[part]["children"]

    def _convert(node_map: Dict[str, dict]) -> List[DocumentationTreeNodeSchema]:
        out: List[DocumentationTreeNodeSchema] = []
        for key in sorted(node_map.keys(), key=lambda k: (node_map[k]["node_type"] != "directory", k.lower())):
            node = node_map[key]
            out.append(
                DocumentationTreeNodeSchema(
                    name=node["name"],
                    path=node["path"],
                    node_type=node["node_type"],
                    category=node["category"],
                    children=_convert(node["children"]),
                )
            )
        return out

    return _convert(root_map)
