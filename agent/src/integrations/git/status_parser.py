"""Machine-readable `git status --porcelain=v2 --branch -z` parser."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class ChangedFileEntry:
    """Single changed, untracked, or conflicted file in the working tree."""

    path: str
    orig_path: Optional[str] = None
    staged_status: str = "."
    unstaged_status: str = "."
    change_type: str = "modified"  # modified | added | deleted | renamed | untracked | conflicted
    is_staged: bool = False
    is_unstaged: bool = False
    is_untracked: bool = False
    is_conflicted: bool = False


@dataclass
class ParsedGitStatus:
    """Structured working tree & branch tracking status."""

    branch: str = "HEAD"
    head_oid: Optional[str] = None
    upstream: Optional[str] = None
    ahead: int = 0
    behind: int = 0
    is_detached: bool = False
    is_dirty: bool = False
    has_conflicts: bool = False
    operation_state: str = "clean"
    recovery_hints: List[str] = field(default_factory=list)
    staged_count: int = 0
    unstaged_count: int = 0
    untracked_count: int = 0
    conflicted_count: int = 0
    changes: List[ChangedFileEntry] = field(default_factory=list)


def _status_code_to_type(code: str) -> str:
    if code == "A":
        return "added"
    if code == "D":
        return "deleted"
    if code in ("R", "C"):
        return "renamed"
    return "modified"


def parse_porcelain_v2_z(raw_stdout: str) -> ParsedGitStatus:
    """Parse NUL-delimited `git status --porcelain=v2 --branch -z` output."""
    result = ParsedGitStatus()
    if not raw_stdout:
        return result

    tokens = raw_stdout.split("\0")
    i = 0
    while i < len(tokens):
        entry = tokens[i]
        i += 1
        if not entry:
            continue

        if entry.startswith("# "):
            if entry.startswith("# branch.oid "):
                oid = entry[len("# branch.oid ") :].strip()
                result.head_oid = None if oid == "(initial)" else oid
            elif entry.startswith("# branch.head "):
                head = entry[len("# branch.head ") :].strip()
                if head == "(detached)":
                    result.is_detached = True
                    result.branch = "HEAD (detached)"
                else:
                    result.branch = head
            elif entry.startswith("# branch.upstream "):
                result.upstream = entry[len("# branch.upstream ") :].strip()
            elif entry.startswith("# branch.ab "):
                ab_parts = entry[len("# branch.ab ") :].strip().split()
                for part in ab_parts:
                    if part.startswith("+"):
                        try:
                            result.ahead = int(part[1:])
                        except ValueError:
                            pass
                    elif part.startswith("-"):
                        try:
                            result.behind = abs(int(part[1:]))
                        except ValueError:
                            pass
            continue

        if entry.startswith("1 "):
            # Format: 1 <XY> <sub> <mH> <mI> <mW> <hH> <hI> <path>
            parts = entry.split(" ", 8)
            if len(parts) < 9:
                continue
            xy = parts[1]
            path = parts[8]
            x, y = xy[0], xy[1]
            is_staged = x != "."
            is_unstaged = y != "."
            primary_code = x if is_staged else y
            result.changes.append(
                ChangedFileEntry(
                    path=path,
                    staged_status=x,
                    unstaged_status=y,
                    change_type=_status_code_to_type(primary_code),
                    is_staged=is_staged,
                    is_unstaged=is_unstaged,
                )
            )
            continue

        if entry.startswith("2 "):
            # Format: 2 <XY> <sub> <mH> <mI> <mW> <hH> <hI> <X><score> <path>\0<origPath>
            parts = entry.split(" ", 9)
            if len(parts) < 10:
                continue
            xy = parts[1]
            path = parts[9]
            orig_path = tokens[i] if i < len(tokens) else None
            i += 1
            x, y = xy[0], xy[1]
            result.changes.append(
                ChangedFileEntry(
                    path=path,
                    orig_path=orig_path,
                    staged_status=x,
                    unstaged_status=y,
                    change_type="renamed",
                    is_staged=(x != "."),
                    is_unstaged=(y != "."),
                )
            )
            continue

        if entry.startswith("u "):
            # Unmerged / conflict: u <XY> <sub> <m1> <m2> <m3> <mW> <h1> <h2> <h3> <path>
            parts = entry.split(" ", 10)
            if len(parts) < 11:
                continue
            xy = parts[1]
            path = parts[10]
            result.changes.append(
                ChangedFileEntry(
                    path=path,
                    staged_status=xy[0],
                    unstaged_status=xy[1],
                    change_type="conflicted",
                    is_conflicted=True,
                )
            )
            continue

        if entry.startswith("? "):
            path = entry[2:]
            result.changes.append(
                ChangedFileEntry(
                    path=path,
                    staged_status="?",
                    unstaged_status="?",
                    change_type="untracked",
                    is_untracked=True,
                )
            )
            continue

    result.staged_count = sum(1 for c in result.changes if c.is_staged)
    result.unstaged_count = sum(1 for c in result.changes if c.is_unstaged)
    result.untracked_count = sum(1 for c in result.changes if c.is_untracked)
    result.conflicted_count = sum(1 for c in result.changes if c.is_conflicted)
    result.has_conflicts = result.conflicted_count > 0
    result.is_dirty = len(result.changes) > 0
    return result
