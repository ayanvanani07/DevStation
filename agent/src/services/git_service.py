"""Read-only Git CLI inspection service for registered project directories."""

import subprocess
from pathlib import Path
from typing import Dict, List, Optional


def _run_git(project_root: Path, args: List[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(project_root), *args],
        capture_output=True,
        text=True,
        timeout=5,
        shell=False,
    )


def inspect_project_git(project_root: Path) -> Dict[str, object]:
    """Inspect working tree, remotes, and latest commit for a project directory."""
    if not (project_root / ".git").exists():
        return {
            "is_git_repo": False,
            "branch": None,
            "is_dirty": False,
            "changed_files_count": 0,
            "staged_count": 0,
            "untracked_count": 0,
            "remotes": [],
            "last_commit": None,
            "error": None,
        }

    try:
        inside = _run_git(project_root, ["rev-parse", "--is-inside-work-tree"])
        if inside.returncode != 0:
            return {
                "is_git_repo": False,
                "branch": None,
                "is_dirty": False,
                "changed_files_count": 0,
                "staged_count": 0,
                "untracked_count": 0,
                "remotes": [],
                "last_commit": None,
                "error": inside.stderr.strip() or "Not a valid Git work tree.",
            }
    except FileNotFoundError:
        return {
            "is_git_repo": True,
            "branch": None,
            "is_dirty": False,
            "changed_files_count": 0,
            "staged_count": 0,
            "untracked_count": 0,
            "remotes": [],
            "last_commit": None,
            "error": "Git CLI executable was not found on PATH.",
        }
    except subprocess.SubprocessError as exc:
        return {
            "is_git_repo": True,
            "branch": None,
            "is_dirty": False,
            "changed_files_count": 0,
            "staged_count": 0,
            "untracked_count": 0,
            "remotes": [],
            "last_commit": None,
            "error": f"Git inspection failed: {exc}",
        }

    branch: Optional[str] = None
    branch_res = _run_git(project_root, ["rev-parse", "--abbrev-ref", "HEAD"])
    if branch_res.returncode == 0:
        branch = branch_res.stdout.strip() or None

    status_res = _run_git(project_root, ["status", "--porcelain"])
    changed_count = 0
    staged_count = 0
    untracked_count = 0
    if status_res.returncode == 0:
        for line in status_res.stdout.splitlines():
            if not line:
                continue
            changed_count += 1
            if line.startswith("??"):
                untracked_count += 1
            elif len(line) >= 2 and line[0] not in (" ", "?"):
                staged_count += 1

    remotes: List[Dict[str, str]] = []
    remote_res = _run_git(project_root, ["remote", "-v"])
    if remote_res.returncode == 0:
        seen_remotes = set()
        for line in remote_res.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 2:
                name, url = parts[0], parts[1]
                if (name, url) not in seen_remotes:
                    seen_remotes.add((name, url))
                    remotes.append({"name": name, "url": url})

    last_commit: Optional[Dict[str, str]] = None
    log_res = _run_git(project_root, ["log", "-n", "1", "--format=%H|%s|%an|%aI"])
    if log_res.returncode == 0 and log_res.stdout.strip():
        pieces = log_res.stdout.strip().split("|", 3)
        if len(pieces) == 4:
            last_commit = {
                "hash": pieces[0],
                "short_hash": pieces[0][:7],
                "message": pieces[1],
                "author": pieces[2],
                "date": pieces[3],
            }

    return {
        "is_git_repo": True,
        "branch": branch,
        "is_dirty": changed_count > 0,
        "changed_files_count": changed_count,
        "staged_count": staged_count,
        "untracked_count": untracked_count,
        "remotes": remotes,
        "last_commit": last_commit,
        "error": None,
    }
