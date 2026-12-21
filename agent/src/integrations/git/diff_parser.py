"""Unified diff parser with binary and oversized diff protections."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

_HUNK_HEADER_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)$")
MAX_DIFF_CHARS = 240_000
MAX_UNTRACKED_BYTES = 64 * 1024


@dataclass
class DiffLine:
    type: str  # context | add | remove | header
    content: str
    old_line: Optional[int] = None
    new_line: Optional[int] = None


@dataclass
class DiffHunk:
    header: str
    old_start: int
    new_start: int
    lines: List[DiffLine] = field(default_factory=list)


@dataclass
class FileDiff:
    file_path: str
    old_path: Optional[str] = None
    is_binary: bool = False
    is_new_file: bool = False
    is_deleted_file: bool = False
    additions: int = 0
    deletions: int = 0
    hunks: List[DiffHunk] = field(default_factory=list)


@dataclass
class ParsedDiffResult:
    files: List[FileDiff] = field(default_factory=list)
    raw_diff: str = ""
    truncated: bool = False
    notice: Optional[str] = None


def parse_unified_diff(raw_diff: str, truncated: bool = False) -> ParsedDiffResult:
    """Parse standard `git diff` unified output into structured files and hunks."""
    if not raw_diff.strip():
        return ParsedDiffResult(files=[], raw_diff="", truncated=truncated)

    files: List[FileDiff] = []
    current_file: Optional[FileDiff] = None
    current_hunk: Optional[DiffHunk] = None
    old_ln = 0
    new_ln = 0

    for line in raw_diff.splitlines():
        if line.startswith("diff --git "):
            parts = line.split(" ")
            b_path = parts[-1][2:] if len(parts) >= 4 and parts[-1].startswith("b/") else parts[-1]
            a_path = parts[2][2:] if len(parts) >= 4 and parts[2].startswith("a/") else None
            current_file = FileDiff(file_path=b_path, old_path=a_path)
            files.append(current_file)
            current_hunk = None
            continue

        if current_file is None:
            continue

        if line.startswith("new file mode"):
            current_file.is_new_file = True
            continue
        if line.startswith("deleted file mode"):
            current_file.is_deleted_file = True
            continue
        if line.startswith("Binary files ") or line.startswith("GIT binary patch"):
            current_file.is_binary = True
            continue
        if line.startswith("--- ") or line.startswith("+++ "):
            if line.startswith("+++ b/"):
                current_file.file_path = line[6:]
            continue

        hunk_match = _HUNK_HEADER_RE.match(line)
        if hunk_match:
            old_ln = int(hunk_match.group(1))
            new_ln = int(hunk_match.group(3))
            current_hunk = DiffHunk(header=line, old_start=old_ln, new_start=new_ln)
            current_file.hunks.append(current_hunk)
            continue

        if current_hunk is None:
            continue

        if line.startswith("+"):
            current_file.additions += 1
            current_hunk.lines.append(
                DiffLine(type="add", content=line[1:], old_line=None, new_line=new_ln)
            )
            new_ln += 1
        elif line.startswith("-"):
            current_file.deletions += 1
            current_hunk.lines.append(
                DiffLine(type="remove", content=line[1:], old_line=old_ln, new_line=None)
            )
            old_ln += 1
        elif line.startswith("\\"):
            current_hunk.lines.append(DiffLine(type="header", content=line))
        else:
            content = line[1:] if line.startswith(" ") else line
            current_hunk.lines.append(
                DiffLine(type="context", content=content, old_line=old_ln, new_line=new_ln)
            )
            old_ln += 1
            new_ln += 1

    notice = (
        f"Diff output exceeded {MAX_DIFF_CHARS // 1024} KB and was truncated."
        if truncated
        else None
    )
    return ParsedDiffResult(
        files=files,
        raw_diff=raw_diff,
        truncated=truncated,
        notice=notice,
    )


def build_untracked_file_diff(repo_root: Path, rel_path: str) -> ParsedDiffResult:
    """Safely render an untracked text file as an added-lines diff preview."""
    target = (repo_root / rel_path).resolve()
    if not target.is_file():
        return ParsedDiffResult(notice="Untracked file is no longer present on disk.")

    size = target.stat().st_size
    if size > MAX_UNTRACKED_BYTES:
        return ParsedDiffResult(
            files=[FileDiff(file_path=rel_path, is_new_file=True)],
            truncated=True,
            notice=f"Untracked file is {size // 1024} KB and exceeds the {MAX_UNTRACKED_BYTES // 1024} KB diff preview limit.",
        )

    raw_bytes = target.read_bytes()
    if b"\x00" in raw_bytes:
        return ParsedDiffResult(
            files=[FileDiff(file_path=rel_path, is_new_file=True, is_binary=True)],
            notice="Binary untracked file diff is omitted.",
        )

    text = raw_bytes.decode("utf-8", errors="replace")
    text_lines = text.splitlines()
    hunk = DiffHunk(
        header=f"@@ -0,0 +1,{len(text_lines)} @@ (untracked file)",
        old_start=0,
        new_start=1,
        lines=[
            DiffLine(type="add", content=ln, old_line=None, new_line=idx + 1)
            for idx, ln in enumerate(text_lines)
        ],
    )
    return ParsedDiffResult(
        files=[
            FileDiff(
                file_path=rel_path,
                is_new_file=True,
                additions=len(text_lines),
                hunks=[hunk],
            )
        ],
        raw_diff="\n".join(f"+{ln}" for ln in text_lines),
    )
