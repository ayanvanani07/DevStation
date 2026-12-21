"""Git repository validation, discovery across approved project roots, and provider detection."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple
from urllib.parse import urlparse

from src.integrations.git.git_errors import InvalidRepositoryError, redact_git_url
from src.integrations.git.git_runner import run_git
from src.utils.path_security import PathValidationError, normalize_path_key, validate_project_directory

_IGNORED_DISCOVERY_DIRS: Set[str] = {
    ".git",
    "node_modules",
    "venv",
    ".venv",
    "__pycache__",
    "dist",
    "build",
    "target",
}


def validate_git_repository(raw_path: str) -> Tuple[Path, str]:
    """Validate an existing directory is inside a real Git work tree and return its toplevel root."""
    try:
        resolved_dir, _ = validate_project_directory(raw_path)
    except PathValidationError as exc:
        raise InvalidRepositoryError(str(exc)) from exc

    res = run_git(resolved_dir, ["rev-parse", "--show-toplevel"], timeout=5.0)
    if not res.ok or not res.stdout.strip():
        raise InvalidRepositoryError(
            f"Directory is not a Git repository: {resolved_dir}"
        )

    repo_root = Path(res.stdout.strip()).resolve()
    return repo_root, normalize_path_key(repo_root)


def discover_default_branch(repo_root: Path) -> Optional[str]:
    """Discover default branch via origin/HEAD symbolic-ref or common branch names."""
    sym = run_git(repo_root, ["symbolic-ref", "refs/remotes/origin/HEAD"], timeout=4.0)
    if sym.ok and sym.stdout.strip():
        ref = sym.stdout.strip()
        if "/" in ref:
            return ref.rsplit("/", 1)[-1]

    for candidate in ("main", "master"):
        check = run_git(repo_root, ["show-ref", "--verify", f"refs/heads/{candidate}"], timeout=3.0)
        if check.ok:
            return candidate
    return None


def detect_remote_provider(url: str) -> str:
    """Identify hosting provider type from remote URL without assuming GitHub."""
    cleaned = redact_git_url(url).lower()
    if "github.com" in cleaned:
        return "github"
    if "gitlab" in cleaned:
        return "gitlab"
    if "bitbucket.org" in cleaned or "bitbucket" in cleaned:
        return "bitbucket"
    try:
        parsed = urlparse(cleaned)
        if parsed.hostname:
            return "generic"
    except ValueError:
        pass
    return "generic"


def discover_repositories_in_projects(project_rows: Sequence[Tuple[int, str]]) -> List[Dict[str, object]]:
    """Discover unique Git repository roots inside registered DevStation project directories."""
    found: List[Dict[str, object]] = []
    seen_norm: Set[str] = set()

    def _try_candidate(candidate_dir: Path, project_id: int) -> None:
        if not candidate_dir.is_dir() or not (candidate_dir / ".git").exists():
            return
        try:
            repo_root, norm_key = validate_git_repository(str(candidate_dir))
        except Exception:
            return
        if norm_key in seen_norm:
            return
        seen_norm.add(norm_key)
        found.append(
            {
                "project_id": project_id,
                "repository_path": str(repo_root),
                "normalized_path": norm_key,
                "repository_name": repo_root.name,
            }
        )

    for project_id, raw_path in project_rows:
        root = Path(raw_path)
        if not root.is_dir():
            continue
        _try_candidate(root, project_id)
        try:
            for child in sorted(root.iterdir(), key=lambda p: p.name.lower()):
                if (
                    child.is_dir()
                    and child.name not in _IGNORED_DISCOVERY_DIRS
                    and not child.name.startswith(".")
                ):
                    _try_candidate(child, project_id)
        except OSError:
            continue

    return found
