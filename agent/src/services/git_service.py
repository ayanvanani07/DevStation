"""Git management service layer (plus Phase 2 read-only project Git helper)."""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session, selectinload

from database.base import utc_now
from src.integrations.git.diff_parser import (
    MAX_DIFF_CHARS,
    ParsedDiffResult,
    build_untracked_file_diff,
    parse_unified_diff,
)
from src.integrations.git.git_errors import (
    GitCommandError,
    GitIntegrationError,
    GitUnavailableError,
    InvalidRepositoryError,
    redact_git_text,
    redact_git_url,
    validate_commit_ref,
    validate_git_ref_name,
    validate_remote_name,
    validate_remote_url,
    validate_repo_relative_path,
)
from src.integrations.git.git_runner import check_git_cli, run_git
from src.integrations.git.repository_detector import (
    detect_remote_provider,
    discover_default_branch,
    discover_repositories_in_projects,
    validate_git_repository,
)
from src.integrations.git.status_parser import ParsedGitStatus, parse_porcelain_v2_z
from src.models.activity import Activity
from src.models.project import Project
from src.models.repository import Repository
from src.schema.git_schema import (
    BranchCompareSchema,
    BranchListResponse,
    CommitCompareResponse,
    CommitDetailResponse,
    CommitFileChangeSchema,
    CommitListResponse,
    CreateBranchRequest,
    CreateCommitRequest,
    CreateRemoteRequest,
    CreateTagRequest,
    DiffHunkSchema,
    DiffLineSchema,
    DiscardChangesRequest,
    FetchRequest,
    FileDiffSchema,
    GitActivitySchema,
    GitAvailabilitySchema,
    GitBranchSchema,
    GitChangedFileSchema,
    GitCommitSummarySchema,
    GitConfigEntrySchema,
    GitDiffResponse,
    GitRemoteInfoSchema,
    GitRepositoryHealthSchema,
    GitStatusDetailSchema,
    GitSyncResultResponse,
    GitTagSchema,
    GitUtilitiesResponse,
    PullRequest,
    PushRequest,
    PushTagRequest,
    RepositoryDiscoverResponse,
    RepositoryListResponse,
    RepositoryOverviewResponse,
    RepositoryRegisterRequest,
    RepositorySummarySchema,
)
from src.services.system_actions import ActionUnavailableError, open_project_folder

logger = logging.getLogger("devstation.git")


def inspect_project_git(project_root: Path) -> Dict[str, object]:
    """Read-only Git CLI inspection retained for Phase 2 Project Details compatibility."""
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

    cli = check_git_cli()
    if not cli["available"]:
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

    try:
        inside = run_git(project_root, ["rev-parse", "--is-inside-work-tree"], timeout=5.0)
        if not inside.ok:
            return {
                "is_git_repo": False,
                "branch": None,
                "is_dirty": False,
                "changed_files_count": 0,
                "staged_count": 0,
                "untracked_count": 0,
                "remotes": [],
                "last_commit": None,
                "error": inside.error_message,
            }
        parsed = _read_status(project_root)
        remotes = [
            {"name": r.name, "url": r.fetch_url}
            for r in _read_remotes(project_root)
        ]
        latest = _read_latest_commit(project_root)
        last_commit = (
            {
                "hash": latest.hash,
                "short_hash": latest.short_hash,
                "message": latest.message,
                "author": latest.author,
                "date": latest.date,
            }
            if latest
            else None
        )
        return {
            "is_git_repo": True,
            "branch": parsed.branch,
            "is_dirty": parsed.is_dirty,
            "changed_files_count": len(parsed.changes),
            "staged_count": parsed.staged_count,
            "untracked_count": parsed.untracked_count,
            "remotes": remotes,
            "last_commit": last_commit,
            "error": None,
        }
    except GitIntegrationError as exc:
        return {
            "is_git_repo": True,
            "branch": None,
            "is_dirty": False,
            "changed_files_count": 0,
            "staged_count": 0,
            "untracked_count": 0,
            "remotes": [],
            "last_commit": None,
            "error": exc.message,
        }


def _record_git_activity(
    db: Session, repo: Repository, action: str, message: str
) -> None:
    db.add(
        Activity(
            entity_type="repository",
            entity_id=repo.id,
            project_id=repo.project_id,
            action=action,
            message=message,
        )
    )


def _to_http(exc: GitIntegrationError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.message)


def _get_repo_or_404(db: Session, repository_id: int) -> Repository:
    repo = (
        db.query(Repository)
        .options(selectinload(Repository.project))
        .filter(Repository.id == repository_id)
        .first()
    )
    if repo is None:
        raise HTTPException(status_code=404, detail=f"Repository {repository_id} not found.")
    return repo


def _validate_live_repo(repo: Repository) -> Path:
    try:
        root, _ = validate_git_repository(repo.repository_path)
        return root
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def _detect_operation_state(repo_root: Path) -> tuple[str, List[str]]:
    """Inspect .git metadata files read-only to report active merge/rebase/cherry-pick/revert states."""
    res = run_git(repo_root, ["rev-parse", "--git-dir"], timeout=4.0)
    if not res.ok or not res.stdout.strip():
        return "clean", []
    raw_dir = Path(res.stdout.strip())
    git_dir = raw_dir if raw_dir.is_absolute() else (repo_root / raw_dir).resolve()

    if (git_dir / "MERGE_HEAD").exists():
        return "merge", [
            "Resolve conflicted files in your editor, then stage them in Changes.",
            "Run 'git merge --continue' (commit staged fixes) or 'git merge --abort' in the repository terminal to cancel the merge.",
        ]
    if (git_dir / "rebase-merge").exists() or (git_dir / "rebase-apply").exists() or (git_dir / "REBASE_HEAD").exists():
        return "rebase", [
            "Resolve conflicts, stage modified files, then continue with 'git rebase --continue'.",
            "Or run 'git rebase --abort' in the repository terminal to restore your branch.",
        ]
    if (git_dir / "CHERRY_PICK_HEAD").exists():
        return "cherry_pick", [
            "Resolve conflicted files and stage them before committing or running 'git cherry-pick --continue'.",
            "Or run 'git cherry-pick --abort' in the repository terminal to cancel.",
        ]
    if (git_dir / "REVERT_HEAD").exists():
        return "revert", [
            "Resolve conflicts and stage fixes before continuing with 'git revert --continue'.",
            "Or run 'git revert --abort' in the repository terminal.",
        ]
    return "clean", []


def _read_status(repo_root: Path) -> ParsedGitStatus:
    res = run_git(repo_root, ["status", "--porcelain=v2", "--branch", "-z"], timeout=8.0)
    if not res.ok:
        raise GitCommandError(res.error_message, returncode=res.returncode)
    parsed = parse_porcelain_v2_z(res.stdout)
    op_state, hints = _detect_operation_state(repo_root)
    parsed.operation_state = op_state
    parsed.recovery_hints = hints
    return parsed


def _has_head_commit(repo_root: Path) -> bool:
    res = run_git(repo_root, ["rev-parse", "--verify", "HEAD"], timeout=4.0)
    return res.ok


def _read_latest_commit(repo_root: Path) -> Optional[GitCommitSummarySchema]:
    if not _has_head_commit(repo_root):
        return None
    sep = "\x1f"
    res = run_git(
        repo_root,
        ["log", "-n", "1", f"--format=%H{sep}%h{sep}%s{sep}%an{sep}%ae{sep}%aI{sep}%D"],
        timeout=5.0,
    )
    if not res.ok or not res.stdout.strip():
        return None
    parts = res.stdout.strip().split(sep)
    if len(parts) < 6:
        return None
    return GitCommitSummarySchema(
        hash=parts[0],
        short_hash=parts[1],
        message=parts[2],
        author=parts[3],
        author_email=parts[4] or None,
        date=parts[5],
        refs=parts[6] if len(parts) > 6 and parts[6] else None,
    )


def _read_remotes(repo_root: Path) -> List[GitRemoteInfoSchema]:
    res = run_git(repo_root, ["remote", "-v"], timeout=5.0)
    if not res.ok:
        raise GitCommandError(res.error_message, returncode=res.returncode)
    by_name: Dict[str, Dict[str, str]] = {}
    for line in res.stdout.splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        name, url, direction = parts[0], redact_git_url(parts[1]), parts[2].strip("()")
        entry = by_name.setdefault(name, {"fetch": url, "push": url})
        if direction == "fetch":
            entry["fetch"] = url
        elif direction == "push":
            entry["push"] = url

    return [
        GitRemoteInfoSchema(
            name=name,
            fetch_url=urls["fetch"],
            push_url=urls["push"],
            provider=detect_remote_provider(urls["fetch"]),
        )
        for name, urls in sorted(by_name.items())
    ]


def _to_repo_summary(repo: Repository) -> RepositorySummarySchema:
    return RepositorySummarySchema(
        id=repo.id,
        project_id=repo.project_id,
        project_name=repo.project.name if repo.project else None,
        repository_path=repo.repository_path,
        repository_name=repo.repository_name,
        current_branch=repo.current_branch,
        default_branch=repo.default_branch,
        latest_commit_hash=repo.latest_commit_hash,
        latest_commit_message=repo.latest_commit_message,
        last_scanned_at=repo.last_scanned_at,
        created_at=repo.created_at,
        updated_at=repo.updated_at,
    )


def _sync_repo_metadata(repo: Repository, repo_root: Path) -> None:
    parsed = _read_status(repo_root)
    latest = _read_latest_commit(repo_root)
    repo.current_branch = parsed.branch
    repo.default_branch = discover_default_branch(repo_root)
    repo.latest_commit_hash = latest.hash if latest else None
    repo.latest_commit_message = latest.message[:512] if latest else None
    repo.last_scanned_at = utc_now()


def _to_diff_response(parsed: ParsedDiffResult) -> GitDiffResponse:
    return GitDiffResponse(
        files=[
            FileDiffSchema(
                file_path=f.file_path,
                old_path=f.old_path,
                is_binary=f.is_binary,
                is_new_file=f.is_new_file,
                is_deleted_file=f.is_deleted_file,
                additions=f.additions,
                deletions=f.deletions,
                hunks=[
                    DiffHunkSchema(
                        header=h.header,
                        old_start=h.old_start,
                        new_start=h.new_start,
                        lines=[
                            DiffLineSchema(
                                type=ln.type,
                                content=ln.content,
                                old_line=ln.old_line,
                                new_line=ln.new_line,
                            )
                            for ln in h.lines
                        ],
                    )
                    for h in f.hunks
                ],
            )
            for f in parsed.files
        ],
        raw_diff=parsed.raw_diff,
        truncated=parsed.truncated,
        notice=parsed.notice,
    )


def _to_status_schema(parsed: ParsedGitStatus) -> GitStatusDetailSchema:
    return GitStatusDetailSchema(
        branch=parsed.branch,
        head_oid=parsed.head_oid,
        upstream=parsed.upstream,
        ahead=parsed.ahead,
        behind=parsed.behind,
        is_detached=parsed.is_detached,
        is_dirty=parsed.is_dirty,
        has_conflicts=parsed.has_conflicts,
        operation_state=getattr(parsed, "operation_state", "clean"),
        recovery_hints=list(getattr(parsed, "recovery_hints", [])),
        staged_count=parsed.staged_count,
        unstaged_count=parsed.unstaged_count,
        untracked_count=parsed.untracked_count,
        conflicted_count=parsed.conflicted_count,
        changes=[
            GitChangedFileSchema(
                path=c.path,
                orig_path=c.orig_path,
                staged_status=c.staged_status,
                unstaged_status=c.unstaged_status,
                change_type=c.change_type,
                is_staged=c.is_staged,
                is_unstaged=c.is_unstaged,
                is_untracked=c.is_untracked,
                is_conflicted=c.is_conflicted,
            )
            for c in parsed.changes
        ],
    )


def list_repositories(
    db: Session, project_id: Optional[int] = None
) -> RepositoryListResponse:
    cli = check_git_cli()
    query = db.query(Repository).options(selectinload(Repository.project))
    if project_id is not None:
        query = query.filter(Repository.project_id == project_id)
    rows = query.order_by(asc(Repository.repository_name)).all()
    return RepositoryListResponse(
        git_cli=GitAvailabilitySchema(**cli),
        repositories=[_to_repo_summary(r) for r in rows],
    )


def register_repository(
    db: Session, payload: RepositoryRegisterRequest
) -> RepositorySummarySchema:
    try:
        repo_root, norm_key = validate_git_repository(payload.path)
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc

    existing = db.query(Repository).filter(Repository.normalized_path == norm_key).first()
    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Repository is already registered as '{existing.repository_name}'.",
        )

    project = None
    if payload.project_id is not None:
        project = db.query(Project).filter(Project.id == payload.project_id).first()
        if project is None:
            raise HTTPException(status_code=404, detail=f"Project {payload.project_id} not found.")
    else:
        # Auto-match registered project if path matches.
        for candidate in db.query(Project).all():
            if candidate.normalized_path == norm_key:
                project = candidate
                break

    repo = Repository(
        project_id=project.id if project else None,
        repository_path=str(repo_root),
        normalized_path=norm_key,
        repository_name=(payload.repository_name or "").strip() or repo_root.name,
    )
    try:
        _sync_repo_metadata(repo, repo_root)
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc

    db.add(repo)
    db.flush()
    _record_git_activity(
        db,
        repo,
        "git.repository_registered",
        f"Registered Git repository '{repo.repository_name}' ({repo.repository_path}).",
    )
    db.commit()
    return _to_repo_summary(_get_repo_or_404(db, repo.id))


def discover_and_register_repositories(db: Session) -> RepositoryDiscoverResponse:
    """Scan registered DevStation project roots for Git repositories and register new ones."""
    cli = check_git_cli()
    if not cli["available"]:
        raise HTTPException(status_code=503, detail="Git CLI is not installed or unavailable on PATH.")

    projects = db.query(Project).all()
    candidates = discover_repositories_in_projects([(p.id, p.path) for p in projects])

    registered_new = 0
    for item in candidates:
        existing = (
            db.query(Repository)
            .filter(Repository.normalized_path == item["normalized_path"])
            .first()
        )
        if existing is not None:
            continue
        repo_root = Path(str(item["repository_path"]))
        repo = Repository(
            project_id=int(item["project_id"]),  # type: ignore[arg-type]
            repository_path=str(repo_root),
            normalized_path=str(item["normalized_path"]),
            repository_name=str(item["repository_name"]),
        )
        try:
            _sync_repo_metadata(repo, repo_root)
        except GitIntegrationError:
            continue
        db.add(repo)
        db.flush()
        _record_git_activity(
            db,
            repo,
            "git.repository_discovered",
            f"Discovered and registered Git repository '{repo.repository_name}'.",
        )
        registered_new += 1

    db.commit()
    all_repos = (
        db.query(Repository)
        .options(selectinload(Repository.project))
        .order_by(asc(Repository.repository_name))
        .all()
    )
    return RepositoryDiscoverResponse(
        discovered_count=len(candidates),
        registered_count=registered_new,
        repositories=[_to_repo_summary(r) for r in all_repos],
    )


def get_repository_overview(db: Session, repository_id: int) -> RepositoryOverviewResponse:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    cli = check_git_cli()

    try:
        parsed_status = _read_status(repo_root)
        latest = _read_latest_commit(repo_root)
        remotes = _read_remotes(repo_root)
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc

    activities = (
        db.query(Activity)
        .filter(Activity.entity_type == "repository", Activity.entity_id == repo.id)
        .order_by(desc(Activity.created_at), desc(Activity.id))
        .limit(20)
        .all()
    )

    return RepositoryOverviewResponse(
        repository=_to_repo_summary(repo),
        git_cli=GitAvailabilitySchema(**cli),
        status=_to_status_schema(parsed_status),
        remote_count=len(remotes),
        latest_commit=latest,
        activities=[
            GitActivitySchema(
                id=a.id,
                action=a.action,
                message=a.message,
                created_at=a.created_at,
            )
            for a in activities
        ],
    )


def unregister_repository(db: Session, repository_id: int) -> dict:
    repo = _get_repo_or_404(db, repository_id)
    name = repo.repository_name
    path = repo.repository_path
    db.delete(repo)
    db.commit()
    return {
        "removed": True,
        "repository_id": repository_id,
        "message": f"Unregistered repository '{name}' ({path}). Local files were preserved.",
    }


def refresh_repository(db: Session, repository_id: int) -> RepositoryOverviewResponse:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        _sync_repo_metadata(repo, repo_root)
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc
    _record_git_activity(db, repo, "git.refreshed", f"Refreshed repository '{repo.repository_name}'.")
    db.commit()
    return get_repository_overview(db, repository_id)


def open_repository_folder(db: Session, repository_id: int) -> dict:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        open_project_folder(repo_root)
    except ActionUnavailableError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"success": True, "message": f"Opened repository directory: {repo_root}"}


def get_repository_status(db: Session, repository_id: int) -> GitStatusDetailSchema:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        return _to_status_schema(_read_status(repo_root))
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def get_repository_diff(
    db: Session,
    repository_id: int,
    path: Optional[str] = None,
    staged: bool = False,
    commit_hash: Optional[str] = None,
) -> GitDiffResponse:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)

    rel_path: Optional[str] = None
    if path:
        try:
            rel_path = validate_repo_relative_path(repo_root, path)
        except GitIntegrationError as exc:
            raise _to_http(exc) from exc

    try:
        if commit_hash:
            ref = validate_commit_ref(commit_hash)
            args = ["show", "--format=", "--patch", ref]
            if rel_path:
                args.extend(["--", rel_path])
            res = run_git(repo_root, args, timeout=10.0, max_output_chars=MAX_DIFF_CHARS)
            if not res.ok:
                raise GitCommandError(res.error_message, returncode=res.returncode)
            return _to_diff_response(parse_unified_diff(res.stdout, truncated=res.truncated))

        if rel_path and not staged:
            status = _read_status(repo_root)
            untracked = any(c.path == rel_path and c.is_untracked for c in status.changes)
            if untracked:
                return _to_diff_response(build_untracked_file_diff(repo_root, rel_path))

        args = ["diff"]
        if staged:
            args.append("--cached")
        if rel_path:
            args.extend(["--", rel_path])
        res = run_git(repo_root, args, timeout=10.0, max_output_chars=MAX_DIFF_CHARS)
        if not res.ok:
            raise GitCommandError(res.error_message, returncode=res.returncode)
        return _to_diff_response(parse_unified_diff(res.stdout, truncated=res.truncated))
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def stage_changes(db: Session, repository_id: int, paths: List[str], stage_all: bool) -> GitStatusDetailSchema:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        if stage_all:
            res = run_git(repo_root, ["add", "-A"], timeout=10.0)
        else:
            if not paths:
                raise GitIntegrationError("Provide at least one file path or set all=true.")
            safe_paths = [validate_repo_relative_path(repo_root, p) for p in paths]
            res = run_git(repo_root, ["add", "--", *safe_paths], timeout=10.0)
        if not res.ok:
            raise GitCommandError(res.error_message, returncode=res.returncode)
        return _to_status_schema(_read_status(repo_root))
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def unstage_changes(db: Session, repository_id: int, paths: List[str], unstage_all: bool) -> GitStatusDetailSchema:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        has_head = _has_head_commit(repo_root)
        if unstage_all:
            args = ["reset", "HEAD", "--"] if has_head else ["rm", "--cached", "-r", "--", "."]
            res = run_git(repo_root, args, timeout=10.0)
        else:
            if not paths:
                raise GitIntegrationError("Provide at least one file path or set all=true.")
            safe_paths = [validate_repo_relative_path(repo_root, p) for p in paths]
            args = ["reset", "HEAD", "--", *safe_paths] if has_head else ["rm", "--cached", "--", *safe_paths]
            res = run_git(repo_root, args, timeout=10.0)
        if not res.ok:
            raise GitCommandError(res.error_message, returncode=res.returncode)
        return _to_status_schema(_read_status(repo_root))
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def discard_changes(
    db: Session, repository_id: int, payload: DiscardChangesRequest
) -> GitStatusDetailSchema:
    if not payload.confirmed:
        raise HTTPException(
            status_code=400,
            detail="Discarding working tree changes requires explicit user confirmation.",
        )
    if not payload.paths:
        raise HTTPException(status_code=400, detail="Select at least one file path to discard.")

    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)

    try:
        safe_paths = [validate_repo_relative_path(repo_root, p) for p in payload.paths]
        status = _read_status(repo_root)
        untracked_set = {c.path for c in status.changes if c.is_untracked}
        tracked_targets = [p for p in safe_paths if p not in untracked_set]
        untracked_targets = [p for p in safe_paths if p in untracked_set]

        if tracked_targets:
            res = run_git(repo_root, ["checkout", "--", *tracked_targets], timeout=10.0)
            if not res.ok:
                raise GitCommandError(res.error_message, returncode=res.returncode)

        if untracked_targets:
            if not payload.include_untracked:
                raise GitIntegrationError(
                    "Untracked files require include_untracked=true to remove."
                )
            clean_res = run_git(repo_root, ["clean", "-f", "--", *untracked_targets], timeout=10.0)
            if not clean_res.ok:
                raise GitCommandError(clean_res.error_message, returncode=clean_res.returncode)

        _record_git_activity(
            db,
            repo,
            "git.discarded",
            f"Discarded local changes for {len(safe_paths)} file(s).",
        )
        db.commit()
        return _to_status_schema(_read_status(repo_root))
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def list_commits(
    db: Session,
    repository_id: int,
    search: Optional[str] = None,
    branch: Optional[str] = None,
    author: Optional[str] = None,
    since: Optional[str] = None,
    until: Optional[str] = None,
    limit: int = 30,
    offset: int = 0,
) -> CommitListResponse:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    if not _has_head_commit(repo_root):
        return CommitListResponse(commits=[], has_more=False)

    bounded_limit = max(1, min(limit, 100))
    bounded_offset = max(0, offset)
    sep = "\x1f"
    args = [
        "log",
        f"--max-count={bounded_limit + 1}",
        f"--skip={bounded_offset}",
        f"--format=%H{sep}%h{sep}%s{sep}%an{sep}%ae{sep}%aI{sep}%D{sep}%P",
    ]
    if search and search.strip():
        args.extend(["--grep", search.strip(), "-i"])
    if author and author.strip():
        args.extend(["--author", author.strip()])
    if since and since.strip():
        args.extend(["--since", since.strip()])
    if until and until.strip():
        args.extend(["--until", until.strip()])
    if branch and branch.strip():
        try:
            ref = validate_commit_ref(branch)
        except GitIntegrationError as exc:
            raise _to_http(exc) from exc
        args.append(ref)

    res = run_git(repo_root, args, timeout=8.0)
    if not res.ok:
        raise HTTPException(status_code=400, detail=res.error_message)

    commits: List[GitCommitSummarySchema] = []
    for line in res.stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split(sep)
        if len(parts) < 6:
            continue
        parents = parts[7].split() if len(parts) > 7 and parts[7] else []
        commits.append(
            GitCommitSummarySchema(
                hash=parts[0],
                short_hash=parts[1],
                message=parts[2],
                author=parts[3],
                author_email=parts[4] or None,
                date=parts[5],
                refs=parts[6] if len(parts) > 6 and parts[6] else None,
                parents=parents,
            )
        )

    has_more = len(commits) > bounded_limit
    return CommitListResponse(commits=commits[:bounded_limit], has_more=has_more)


def compare_commits(
    db: Session, repository_id: int, base_ref: str, target_ref: str
) -> CommitCompareResponse:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        base = validate_commit_ref(base_ref)
        target = validate_commit_ref(target_ref)
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc

    sep = "\x1f"
    log_res = run_git(
        repo_root,
        [
            "log",
            "--max-count=30",
            f"--format=%H{sep}%h{sep}%s{sep}%an{sep}%ae{sep}%aI{sep}%D{sep}%P",
            f"{base}..{target}",
        ],
        timeout=8.0,
    )
    if not log_res.ok:
        raise HTTPException(status_code=400, detail=log_res.error_message)

    commits: List[GitCommitSummarySchema] = []
    for line in log_res.stdout.splitlines():
        parts = line.split(sep)
        if len(parts) >= 6:
            parents = parts[7].split() if len(parts) > 7 and parts[7] else []
            commits.append(
                GitCommitSummarySchema(
                    hash=parts[0],
                    short_hash=parts[1],
                    message=parts[2],
                    author=parts[3],
                    author_email=parts[4] or None,
                    date=parts[5],
                    refs=parts[6] if len(parts) > 6 and parts[6] else None,
                    parents=parents,
                )
            )

    stat_res = run_git(repo_root, ["diff", "--stat", f"{base}..{target}"], timeout=8.0)
    patch_res = run_git(
        repo_root,
        ["diff", f"{base}..{target}"],
        timeout=10.0,
        max_output_chars=MAX_DIFF_CHARS,
    )
    parsed_diff = parse_unified_diff(patch_res.stdout, truncated=patch_res.truncated)
    return CommitCompareResponse(
        base=base,
        target=target,
        commits=commits,
        diff_stat=stat_res.stdout.strip() if stat_res.ok else "",
        diff=_to_diff_response(parsed_diff),
    )


def get_commit_detail(db: Session, repository_id: int, commit_hash: str) -> CommitDetailResponse:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        ref = validate_commit_ref(commit_hash)
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc

    sep = "\x1f"
    meta_res = run_git(
        repo_root,
        ["show", "-s", f"--format=%H{sep}%h{sep}%s{sep}%an{sep}%ae{sep}%aI{sep}%D{sep}%P", ref],
        timeout=6.0,
    )
    if not meta_res.ok or not meta_res.stdout.strip():
        raise HTTPException(status_code=404, detail=f"Commit '{commit_hash}' not found.")

    parts = meta_res.stdout.strip().splitlines()[0].split(sep)
    parents = parts[7].split() if len(parts) > 7 and parts[7] else []
    files_res = run_git(repo_root, ["show", "--name-status", "--format=", ref], timeout=6.0)
    files: List[CommitFileChangeSchema] = []
    if files_res.ok:
        for line in files_res.stdout.splitlines():
            if not line.strip():
                continue
            cols = line.split("\t", 1)
            if len(cols) == 2:
                files.append(CommitFileChangeSchema(status=cols[0], path=cols[1]))

    commit_summary = GitCommitSummarySchema(
        hash=parts[0],
        short_hash=parts[1],
        message=parts[2],
        author=parts[3],
        author_email=parts[4] or None,
        date=parts[5],
        refs=parts[6] if len(parts) > 6 and parts[6] else None,
        parents=parents,
        changed_files_count=len(files),
    )

    diff_res = run_git(
        repo_root,
        ["show", "--format=", "--patch", ref],
        timeout=10.0,
        max_output_chars=MAX_DIFF_CHARS,
    )
    parsed_diff = parse_unified_diff(diff_res.stdout, truncated=diff_res.truncated)
    return CommitDetailResponse(
        commit=commit_summary,
        files=files,
        diff=_to_diff_response(parsed_diff),
    )


def create_commit(
    db: Session, repository_id: int, payload: CreateCommitRequest
) -> GitCommitSummarySchema:
    summary = (payload.message or "").strip()
    if not summary:
        raise HTTPException(status_code=400, detail="Commit message cannot be empty.")
    description = (payload.description or "").strip()
    full_message = f"{summary}\n\n{description}" if description else summary

    if payload.amend and not payload.confirm_amend:
        raise HTTPException(
            status_code=400,
            detail="Amending commits rewrites history and requires explicit confirmation.",
        )

    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)

    try:
        status = _read_status(repo_root)
        if status.has_conflicts:
            raise GitIntegrationError(
                "Resolve merge conflicts and stage affected files before committing."
            )
        if status.staged_count == 0 and not payload.amend:
            raise GitIntegrationError("No staged changes to commit. Stage files first.")

        args = ["commit", "-m", full_message]
        if payload.amend:
            args.append("--amend")

        res = run_git(repo_root, args, timeout=15.0)
        if not res.ok:
            raise GitCommandError(res.error_message, returncode=res.returncode)

        _sync_repo_metadata(repo, repo_root)
        latest = _read_latest_commit(repo_root)
        if latest is None:
            raise GitCommandError("Commit succeeded but latest commit could not be read.")

        _record_git_activity(
            db,
            repo,
            "git.commit_created",
            f"Created commit {latest.short_hash}: {latest.message}",
        )
        db.commit()
        return latest
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def list_branches(
    db: Session,
    repository_id: int,
    compare_base: Optional[str] = None,
    compare_target: Optional[str] = None,
) -> BranchListResponse:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        status = _read_status(repo_root)
        sep = "\x1f"
        res = run_git(
            repo_root,
            [
                "for-each-ref",
                f"--format=%(refname){sep}%(refname:short){sep}%(HEAD){sep}%(upstream:short){sep}%(objectname:short){sep}%(subject)",
                "refs/heads",
                "refs/remotes",
            ],
            timeout=6.0,
        )
        if not res.ok:
            raise GitCommandError(res.error_message, returncode=res.returncode)

        branches: List[GitBranchSchema] = []
        for line in res.stdout.splitlines():
            if not line.strip():
                continue
            parts = line.split(sep)
            if len(parts) < 5:
                continue
            full_ref, short_name, head_marker, upstream, commit_hash = parts[:5]
            subject = parts[5] if len(parts) > 5 else None
            if short_name.endswith("/HEAD"):
                continue
            branches.append(
                GitBranchSchema(
                    name=short_name,
                    is_current=(head_marker == "*"),
                    is_remote=full_ref.startswith("refs/remotes/"),
                    upstream=upstream or None,
                    commit_hash=commit_hash or None,
                    subject=subject or None,
                )
            )

        comparison: Optional[BranchCompareSchema] = None
        if compare_base and compare_target:
            base_ref = validate_commit_ref(compare_base)
            target_ref = validate_commit_ref(compare_target)
            log_sep = "\x1f"
            cmp_log = run_git(
                repo_root,
                [
                    "log",
                    f"{base_ref}..{target_ref}",
                    "-n",
                    "30",
                    f"--format=%H{log_sep}%h{log_sep}%s{log_sep}%an{log_sep}%ae{log_sep}%aI",
                ],
                timeout=6.0,
            )
            ahead_commits: List[GitCommitSummarySchema] = []
            if cmp_log.ok:
                for line in cmp_log.stdout.splitlines():
                    c_parts = line.split(log_sep)
                    if len(c_parts) >= 6:
                        ahead_commits.append(
                            GitCommitSummarySchema(
                                hash=c_parts[0],
                                short_hash=c_parts[1],
                                message=c_parts[2],
                                author=c_parts[3],
                                author_email=c_parts[4] or None,
                                date=c_parts[5],
                            )
                        )
            stat_res = run_git(
                repo_root, ["diff", "--stat", f"{base_ref}..{target_ref}"], timeout=6.0
            )
            comparison = BranchCompareSchema(
                base=base_ref,
                target=target_ref,
                ahead_commits=ahead_commits,
                diff_stat=stat_res.stdout.strip() if stat_res.ok else "",
            )

        return BranchListResponse(
            current_branch=status.branch,
            branches=branches,
            comparison=comparison,
        )
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def create_branch(
    db: Session, repository_id: int, payload: CreateBranchRequest
) -> BranchListResponse:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        name = validate_git_ref_name(payload.name, label="branch")
        start = validate_commit_ref(payload.start_point) if payload.start_point else None
        if payload.checkout:
            args = ["checkout", "-b", name]
        else:
            args = ["branch", name]
        if start:
            args.append(start)

        res = run_git(repo_root, args, timeout=8.0)
        if not res.ok:
            raise GitCommandError(res.error_message, returncode=res.returncode)

        _sync_repo_metadata(repo, repo_root)
        _record_git_activity(db, repo, "git.branch_created", f"Created branch '{name}'.")
        db.commit()
        return list_branches(db, repository_id)
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def checkout_branch(
    db: Session, repository_id: int, branch_name: str, track: bool = False
) -> BranchListResponse:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        target = validate_git_ref_name(branch_name, label="branch")
        status = _read_status(repo_root)
        if status.has_conflicts:
            raise GitIntegrationError("Cannot switch branches while unresolved conflicts exist.")

        args = ["checkout", "--track", target] if track else ["checkout", target]
        res = run_git(repo_root, args, timeout=10.0)
        if not res.ok:
            raise GitCommandError(res.error_message, returncode=res.returncode)

        _sync_repo_metadata(repo, repo_root)
        _record_git_activity(db, repo, "git.branch_checked_out", f"Switched branch to '{target}'.")
        db.commit()
        return list_branches(db, repository_id)
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def rename_branch(
    db: Session, repository_id: int, old_name: str, new_name: str
) -> BranchListResponse:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        src = validate_git_ref_name(old_name, label="branch")
        dst = validate_git_ref_name(new_name, label="branch")
        res = run_git(repo_root, ["branch", "-m", src, dst], timeout=6.0)
        if not res.ok:
            raise GitCommandError(res.error_message, returncode=res.returncode)
        _sync_repo_metadata(repo, repo_root)
        _record_git_activity(
            db, repo, "git.branch_renamed", f"Renamed branch '{src}' to '{dst}'."
        )
        db.commit()
        return list_branches(db, repository_id)
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def delete_branch(
    db: Session, repository_id: int, branch_name: str, force: bool = False
) -> BranchListResponse:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        target = validate_git_ref_name(branch_name, label="branch")
        status = _read_status(repo_root)
        if status.branch == target:
            raise GitIntegrationError(
                f"Cannot delete the currently checked-out branch '{target}'."
            )
        flag = "-D" if force else "-d"
        res = run_git(repo_root, ["branch", flag, target], timeout=6.0)
        if not res.ok:
            raise GitCommandError(res.error_message, returncode=res.returncode)
        _record_git_activity(db, repo, "git.branch_deleted", f"Deleted local branch '{target}'.")
        db.commit()
        return list_branches(db, repository_id)
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def list_remotes(db: Session, repository_id: int) -> List[GitRemoteInfoSchema]:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        return _read_remotes(repo_root)
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def add_remote(
    db: Session, repository_id: int, payload: CreateRemoteRequest
) -> List[GitRemoteInfoSchema]:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        name = validate_remote_name(payload.name)
        url = validate_remote_url(payload.url)
        res = run_git(repo_root, ["remote", "add", name, url], timeout=5.0)
        if not res.ok:
            raise GitCommandError(res.error_message, returncode=res.returncode)
        _record_git_activity(
            db, repo, "git.remote_added", f"Added remote '{name}' ({redact_git_url(url)})."
        )
        db.commit()
        return _read_remotes(repo_root)
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def update_remote(
    db: Session, repository_id: int, remote_name: str, url: str
) -> List[GitRemoteInfoSchema]:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        name = validate_remote_name(remote_name)
        clean_url = validate_remote_url(url)
        res = run_git(repo_root, ["remote", "set-url", name, clean_url], timeout=5.0)
        if not res.ok:
            raise GitCommandError(res.error_message, returncode=res.returncode)
        _record_git_activity(
            db,
            repo,
            "git.remote_updated",
            f"Updated remote '{name}' URL to {redact_git_url(clean_url)}.",
        )
        db.commit()
        return _read_remotes(repo_root)
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def remove_remote(db: Session, repository_id: int, remote_name: str) -> List[GitRemoteInfoSchema]:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        name = validate_remote_name(remote_name)
        res = run_git(repo_root, ["remote", "remove", name], timeout=5.0)
        if not res.ok:
            raise GitCommandError(res.error_message, returncode=res.returncode)
        _record_git_activity(db, repo, "git.remote_removed", f"Removed remote '{name}'.")
        db.commit()
        return _read_remotes(repo_root)
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def fetch_repository(
    db: Session, repository_id: int, payload: FetchRequest
) -> GitSyncResultResponse:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        args = ["fetch"]
        if payload.prune:
            args.append("--prune")
        if payload.tags:
            args.append("--tags")
        if payload.all_remotes:
            args.append("--all")
        elif payload.remote:
            args.append(validate_remote_name(payload.remote))

        res = run_git(repo_root, args, timeout=30.0)
        if not res.ok:
            raise GitCommandError(res.error_message, returncode=res.returncode)

        _sync_repo_metadata(repo, repo_root)
        _record_git_activity(db, repo, "git.fetched", "Fetched remote updates.")
        db.commit()
        output = redact_git_text((res.stdout + "\n" + res.stderr).strip()) or "Fetch completed."
        return GitSyncResultResponse(success=True, operation="fetch", output=output)
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def pull_repository(
    db: Session, repository_id: int, payload: PullRequest
) -> GitSyncResultResponse:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        pre_status = _read_status(repo_root)
        warnings: List[str] = []
        if pre_status.is_dirty:
            warnings.append("Working tree had uncommitted changes prior to pull.")

        args = ["pull"]
        if payload.rebase:
            args.append("--rebase")
        if payload.remote:
            args.append(validate_remote_name(payload.remote))
            if payload.branch:
                args.append(validate_git_ref_name(payload.branch, label="branch"))

        res = run_git(repo_root, args, timeout=30.0)
        post_status = _read_status(repo_root)
        _sync_repo_metadata(repo, repo_root)
        db.commit()

        combined = redact_git_text((res.stdout + "\n" + res.stderr).strip())
        if post_status.has_conflicts:
            _record_git_activity(db, repo, "git.pull_conflict", "Pull resulted in merge conflicts.")
            db.commit()
            return GitSyncResultResponse(
                success=False,
                operation="pull",
                output=combined or "Pull paused due to merge conflicts.",
                has_conflicts=True,
                warnings=warnings,
            )

        if not res.ok:
            raise GitCommandError(res.error_message, returncode=res.returncode)

        _record_git_activity(db, repo, "git.pulled", "Pulled remote changes.")
        db.commit()
        return GitSyncResultResponse(
            success=True,
            operation="pull",
            output=combined or "Pull completed.",
            has_conflicts=False,
            warnings=warnings,
        )
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def push_repository(
    db: Session, repository_id: int, payload: PushRequest
) -> GitSyncResultResponse:
    if payload.force_with_lease and not payload.confirm_force:
        raise HTTPException(
            status_code=400,
            detail="Force push (--force-with-lease) requires explicit confirmation.",
        )

    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        pre_status = _read_status(repo_root)
        warnings: List[str] = []
        if pre_status.is_dirty:
            warnings.append("Uncommitted local changes exist in the working tree (not pushed).")

        args = ["push"]
        if payload.set_upstream:
            args.append("-u")
        if payload.force_with_lease:
            args.append("--force-with-lease")

        remote_name = validate_remote_name(payload.remote) if payload.remote else "origin"
        args.append(remote_name)
        if payload.branch:
            args.append(validate_git_ref_name(payload.branch, label="branch"))
        elif not pre_status.is_detached:
            args.append(pre_status.branch)

        res = run_git(repo_root, args, timeout=30.0)
        if not res.ok:
            raise GitCommandError(res.error_message, returncode=res.returncode)

        _sync_repo_metadata(repo, repo_root)
        _record_git_activity(db, repo, "git.pushed", f"Pushed commits to '{remote_name}'.")
        db.commit()
        combined = redact_git_text((res.stdout + "\n" + res.stderr).strip())
        return GitSyncResultResponse(
            success=True,
            operation="push",
            output=combined or "Push completed.",
            warnings=warnings,
        )
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def list_tags(db: Session, repository_id: int) -> List[GitTagSchema]:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        sep = "\x1f"
        res = run_git(
            repo_root,
            [
                "for-each-ref",
                "--sort=-creatordate",
                f"--format=%(refname:short){sep}%(objecttype){sep}%(*objectname:short){sep}%(objectname:short){sep}%(taggername){sep}%(creatordate:iso8601){sep}%(contents:subject)",
                "refs/tags",
            ],
            timeout=6.0,
        )
        if not res.ok:
            raise GitCommandError(res.error_message, returncode=res.returncode)

        tags: List[GitTagSchema] = []
        for line in res.stdout.splitlines():
            if not line.strip():
                continue
            parts = line.split(sep)
            if len(parts) < 4:
                continue
            name, obj_type, peeled_hash, obj_hash = parts[:4]
            tagger = parts[4] if len(parts) > 4 and parts[4] else None
            date = parts[5] if len(parts) > 5 and parts[5] else None
            message = parts[6] if len(parts) > 6 and parts[6] else None
            is_annotated = obj_type == "tag"
            tags.append(
                GitTagSchema(
                    name=name,
                    target_hash=peeled_hash or obj_hash or None,
                    is_annotated=is_annotated,
                    tagger=tagger,
                    date=date,
                    message=message,
                )
            )
        return tags
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def create_tag(
    db: Session, repository_id: int, payload: CreateTagRequest
) -> List[GitTagSchema]:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        name = validate_git_ref_name(payload.name, label="tag")
        args = ["tag"]
        if payload.annotated:
            msg = (payload.message or "").strip() or f"Tag {name}"
            args.extend(["-a", name, "-m", msg])
        else:
            args.append(name)

        if payload.target:
            args.append(validate_commit_ref(payload.target))

        res = run_git(repo_root, args, timeout=6.0)
        if not res.ok:
            raise GitCommandError(res.error_message, returncode=res.returncode)

        _record_git_activity(db, repo, "git.tag_created", f"Created tag '{name}' locally.")
        db.commit()
        return list_tags(db, repository_id)
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def delete_tag(db: Session, repository_id: int, tag_name: str) -> List[GitTagSchema]:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        name = validate_git_ref_name(tag_name, label="tag")
        res = run_git(repo_root, ["tag", "-d", name], timeout=6.0)
        if not res.ok:
            raise GitCommandError(res.error_message, returncode=res.returncode)
        _record_git_activity(db, repo, "git.tag_deleted", f"Deleted local tag '{name}'.")
        db.commit()
        return list_tags(db, repository_id)
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def push_tag(
    db: Session, repository_id: int, tag_name: str, payload: PushTagRequest
) -> GitSyncResultResponse:
    if not payload.confirm:
        raise HTTPException(
            status_code=400,
            detail="Pushing a tag to a remote repository requires explicit confirmation.",
        )
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    try:
        name = validate_git_ref_name(tag_name, label="tag")
        remote = validate_remote_name(payload.remote)
        res = run_git(repo_root, ["push", remote, f"refs/tags/{name}"], timeout=30.0)
        if not res.ok:
            raise GitCommandError(res.error_message, returncode=res.returncode)
        _record_git_activity(db, repo, "git.tag_pushed", f"Pushed tag '{name}' to '{remote}'.")
        db.commit()
        combined = redact_git_text((res.stdout + "\n" + res.stderr).strip())
        return GitSyncResultResponse(
            success=True,
            operation="push_tag",
            output=combined or f"Pushed tag '{name}' to '{remote}'.",
        )
    except GitIntegrationError as exc:
        raise _to_http(exc) from exc


def get_repository_utilities(db: Session, repository_id: int) -> GitUtilitiesResponse:
    repo = _get_repo_or_404(db, repository_id)
    repo_root = _validate_live_repo(repo)
    git_cli = GitAvailabilitySchema(**check_git_cli())

    gitignore_path = repo_root / ".gitignore"
    gitignore_exists = gitignore_path.is_file()
    gitignore_content: Optional[str] = None
    gitignore_truncated = False
    if gitignore_exists:
        try:
            raw = gitignore_path.read_text(encoding="utf-8", errors="replace")
            if len(raw) > 65536:
                gitignore_content = raw[:65536]
                gitignore_truncated = True
            else:
                gitignore_content = raw
        except OSError:
            gitignore_content = None

    tracked_res = run_git(repo_root, ["ls-files"], timeout=8.0)
    tracked_all = [line for line in tracked_res.stdout.splitlines() if line] if tracked_res.ok else []

    ignored_res = run_git(
        repo_root, ["ls-files", "--others", "-i", "--exclude-standard"], timeout=8.0
    )
    ignored_all = [line for line in ignored_res.stdout.splitlines() if line] if ignored_res.ok else []

    cfg_res = run_git(repo_root, ["config", "--list", "--local"], timeout=5.0)
    config_entries: List[GitConfigEntrySchema] = []
    gpg_enabled = False
    if cfg_res.ok:
        for line in cfg_res.stdout.splitlines():
            if "=" not in line:
                continue
            k, v = line.split("=", 1)
            lower_k = k.strip().lower()
            if lower_k == "commit.gpgsign":
                gpg_enabled = v.strip().lower() == "true"
            if any(tok in lower_k for tok in ("token", "password", "passwd", "secret", "credential")):
                safe_v = "[REDACTED]"
            else:
                safe_v = redact_git_text(v.strip())
            config_entries.append(GitConfigEntrySchema(key=k.strip(), value=safe_v))

    op_state, _ = _detect_operation_state(repo_root)
    head_valid = _has_head_commit(repo_root)
    issues: List[str] = []
    if not git_cli.available:
        issues.append("Git CLI executable is unavailable.")
    if not head_valid:
        issues.append("Repository has no commits yet (unborn HEAD).")
    if op_state != "clean":
        issues.append(f"Active Git operation in progress: {op_state}.")

    return GitUtilitiesResponse(
        git_cli=git_cli,
        gitignore_exists=gitignore_exists,
        gitignore_content=gitignore_content,
        gitignore_truncated=gitignore_truncated,
        tracked_count=len(tracked_all),
        tracked_files=tracked_all[:200],
        ignored_count=len(ignored_all),
        ignored_files=ignored_all[:100],
        gpg_signing_enabled=gpg_enabled,
        config_entries=config_entries[:120],
        health=GitRepositoryHealthSchema(
            healthy=git_cli.available and op_state == "clean",
            operation_state=op_state,
            head_valid=head_valid,
            issues=issues,
        ),
    )
