"""FastAPI routes for Phase 5 Git & Version Control Management (/api/v1/git)."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from database.connection import get_db
from src.schema.git_schema import (
    BranchListResponse,
    CheckoutBranchRequest,
    CommitCompareResponse,
    CommitDetailResponse,
    CommitListResponse,
    CreateBranchRequest,
    CreateCommitRequest,
    CreateRemoteRequest,
    CreateTagRequest,
    DiscardChangesRequest,
    FetchRequest,
    GitCommitSummarySchema,
    GitDiffResponse,
    GitRemoteInfoSchema,
    GitStatusDetailSchema,
    GitSyncResultResponse,
    GitTagSchema,
    GitUtilitiesResponse,
    PullRequest,
    PushRequest,
    PushTagRequest,
    RenameBranchRequest,
    RepositoryDiscoverResponse,
    RepositoryListResponse,
    RepositoryOverviewResponse,
    RepositoryRegisterRequest,
    RepositorySummarySchema,
    StageFilesRequest,
    UpdateRemoteRequest,
)
from src.services import git_service

router = APIRouter(prefix="/git", tags=["git"])


@router.get("/repositories", response_model=RepositoryListResponse, summary="List registered Git repositories")
async def list_repositories(
    project_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> RepositoryListResponse:
    return git_service.list_repositories(db, project_id=project_id)


@router.post(
    "/repositories/discover",
    response_model=RepositoryDiscoverResponse,
    summary="Discover Git repositories inside registered DevStation projects",
)
async def discover_repositories(db: Session = Depends(get_db)) -> RepositoryDiscoverResponse:
    return git_service.discover_and_register_repositories(db)


@router.post(
    "/repositories",
    response_model=RepositorySummarySchema,
    status_code=status.HTTP_201_CREATED,
    summary="Register an existing local Git repository",
)
async def register_repository(
    payload: RepositoryRegisterRequest,
    db: Session = Depends(get_db),
) -> RepositorySummarySchema:
    return git_service.register_repository(db, payload)


@router.get(
    "/repositories/{repository_id}",
    response_model=RepositoryOverviewResponse,
    summary="Get repository overview, status, and activity",
)
async def get_repository(
    repository_id: int,
    db: Session = Depends(get_db),
) -> RepositoryOverviewResponse:
    return git_service.get_repository_overview(db, repository_id)


@router.delete("/repositories/{repository_id}", summary="Unregister Git repository without deleting files")
async def delete_repository(repository_id: int, db: Session = Depends(get_db)) -> dict:
    return git_service.unregister_repository(db, repository_id)


@router.post(
    "/repositories/{repository_id}/refresh",
    response_model=RepositoryOverviewResponse,
    summary="Refresh repository metadata and working tree status",
)
async def refresh_repository(
    repository_id: int,
    db: Session = Depends(get_db),
) -> RepositoryOverviewResponse:
    return git_service.refresh_repository(db, repository_id)


@router.post("/repositories/{repository_id}/open-folder", summary="Open repository root in OS explorer")
async def open_repository_folder(repository_id: int, db: Session = Depends(get_db)) -> dict:
    return git_service.open_repository_folder(db, repository_id)


@router.get(
    "/repositories/{repository_id}/status",
    response_model=GitStatusDetailSchema,
    summary="Inspect repository working tree status",
)
async def get_repository_status(
    repository_id: int, db: Session = Depends(get_db)
) -> GitStatusDetailSchema:
    return git_service.get_repository_status(db, repository_id)


@router.get(
    "/repositories/{repository_id}/changes",
    response_model=GitStatusDetailSchema,
    summary="List staged, unstaged, untracked, and conflicted changes",
)
async def get_repository_changes(
    repository_id: int, db: Session = Depends(get_db)
) -> GitStatusDetailSchema:
    return git_service.get_repository_status(db, repository_id)


@router.get(
    "/repositories/{repository_id}/diff",
    response_model=GitDiffResponse,
    summary="Get unified diff for staged, unstaged, or commit changes",
)
async def get_repository_diff(
    repository_id: int,
    path: Optional[str] = Query(default=None),
    staged: bool = Query(default=False),
    commit_hash: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> GitDiffResponse:
    return git_service.get_repository_diff(
        db, repository_id, path=path, staged=staged, commit_hash=commit_hash
    )


@router.post(
    "/repositories/{repository_id}/stage",
    response_model=GitStatusDetailSchema,
    summary="Stage individual files or all working tree changes",
)
async def stage_files(
    repository_id: int,
    payload: StageFilesRequest,
    db: Session = Depends(get_db),
) -> GitStatusDetailSchema:
    return git_service.stage_changes(db, repository_id, payload.paths, payload.all)


@router.post(
    "/repositories/{repository_id}/unstage",
    response_model=GitStatusDetailSchema,
    summary="Unstage individual files or all staged changes",
)
async def unstage_files(
    repository_id: int,
    payload: StageFilesRequest,
    db: Session = Depends(get_db),
) -> GitStatusDetailSchema:
    return git_service.unstage_changes(db, repository_id, payload.paths, payload.all)


@router.post(
    "/repositories/{repository_id}/discard",
    response_model=GitStatusDetailSchema,
    summary="Discard local changes after explicit confirmation",
)
async def discard_files(
    repository_id: int,
    payload: DiscardChangesRequest,
    db: Session = Depends(get_db),
) -> GitStatusDetailSchema:
    return git_service.discard_changes(db, repository_id, payload)


@router.get(
    "/repositories/{repository_id}/commits",
    response_model=CommitListResponse,
    summary="List paginated commit history",
)
async def list_commits(
    repository_id: int,
    search: Optional[str] = Query(default=None),
    branch: Optional[str] = Query(default=None),
    author: Optional[str] = Query(default=None),
    since: Optional[str] = Query(default=None),
    until: Optional[str] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> CommitListResponse:
    return git_service.list_commits(
        db,
        repository_id,
        search=search,
        branch=branch,
        author=author,
        since=since,
        until=until,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/repositories/{repository_id}/commits/compare",
    response_model=CommitCompareResponse,
    summary="Compare two commits or references",
)
async def compare_commits(
    repository_id: int,
    base: str = Query(..., min_length=1),
    target: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
) -> CommitCompareResponse:
    return git_service.compare_commits(db, repository_id, base, target)


@router.get(
    "/repositories/{repository_id}/commits/{commit_hash}",
    response_model=CommitDetailResponse,
    summary="Get commit metadata, changed files, and diff",
)
async def get_commit(
    repository_id: int, commit_hash: str, db: Session = Depends(get_db)
) -> CommitDetailResponse:
    return git_service.get_commit_detail(db, repository_id, commit_hash)


@router.post(
    "/repositories/{repository_id}/commits",
    response_model=GitCommitSummarySchema,
    status_code=status.HTTP_201_CREATED,
    summary="Create a commit from staged changes",
)
async def create_commit(
    repository_id: int,
    payload: CreateCommitRequest,
    db: Session = Depends(get_db),
) -> GitCommitSummarySchema:
    return git_service.create_commit(db, repository_id, payload)


@router.get(
    "/repositories/{repository_id}/branches",
    response_model=BranchListResponse,
    summary="List local and remote branches with optional comparison",
)
async def list_branches(
    repository_id: int,
    compare_base: Optional[str] = Query(default=None),
    compare_target: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> BranchListResponse:
    return git_service.list_branches(
        db, repository_id, compare_base=compare_base, compare_target=compare_target
    )


@router.post(
    "/repositories/{repository_id}/branches",
    response_model=BranchListResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new local branch",
)
async def create_branch(
    repository_id: int,
    payload: CreateBranchRequest,
    db: Session = Depends(get_db),
) -> BranchListResponse:
    return git_service.create_branch(db, repository_id, payload)


@router.post(
    "/repositories/{repository_id}/checkout",
    response_model=BranchListResponse,
    summary="Switch active branch",
)
async def checkout_branch(
    repository_id: int,
    payload: CheckoutBranchRequest,
    db: Session = Depends(get_db),
) -> BranchListResponse:
    return git_service.checkout_branch(db, repository_id, payload.branch_name, track=payload.track)


@router.patch(
    "/repositories/{repository_id}/branches/{branch_name:path}",
    response_model=BranchListResponse,
    summary="Rename a local branch",
)
async def rename_branch(
    repository_id: int,
    branch_name: str,
    payload: RenameBranchRequest,
    db: Session = Depends(get_db),
) -> BranchListResponse:
    return git_service.rename_branch(db, repository_id, branch_name, payload.new_name)


@router.delete(
    "/repositories/{repository_id}/branches/{branch_name:path}",
    response_model=BranchListResponse,
    summary="Delete a local branch",
)
async def delete_branch(
    repository_id: int,
    branch_name: str,
    force: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> BranchListResponse:
    return git_service.delete_branch(db, repository_id, branch_name, force=force)


@router.get(
    "/repositories/{repository_id}/remotes",
    response_model=List[GitRemoteInfoSchema],
    summary="List repository remotes",
)
async def list_remotes(
    repository_id: int, db: Session = Depends(get_db)
) -> List[GitRemoteInfoSchema]:
    return git_service.list_remotes(db, repository_id)


@router.post(
    "/repositories/{repository_id}/remotes",
    response_model=List[GitRemoteInfoSchema],
    status_code=status.HTTP_201_CREATED,
    summary="Add a remote repository",
)
async def add_remote(
    repository_id: int,
    payload: CreateRemoteRequest,
    db: Session = Depends(get_db),
) -> List[GitRemoteInfoSchema]:
    return git_service.add_remote(db, repository_id, payload)


@router.patch(
    "/repositories/{repository_id}/remotes/{remote_name}",
    response_model=List[GitRemoteInfoSchema],
    summary="Edit remote URL",
)
async def update_remote(
    repository_id: int,
    remote_name: str,
    payload: UpdateRemoteRequest,
    db: Session = Depends(get_db),
) -> List[GitRemoteInfoSchema]:
    return git_service.update_remote(db, repository_id, remote_name, payload.url)


@router.delete(
    "/repositories/{repository_id}/remotes/{remote_name}",
    response_model=List[GitRemoteInfoSchema],
    summary="Remove a remote repository",
)
async def remove_remote(
    repository_id: int, remote_name: str, db: Session = Depends(get_db)
) -> List[GitRemoteInfoSchema]:
    return git_service.remove_remote(db, repository_id, remote_name)


@router.post(
    "/repositories/{repository_id}/fetch",
    response_model=GitSyncResultResponse,
    summary="Fetch updates from remotes",
)
async def fetch_repository(
    repository_id: int, payload: FetchRequest, db: Session = Depends(get_db)
) -> GitSyncResultResponse:
    return git_service.fetch_repository(db, repository_id, payload)


@router.post(
    "/repositories/{repository_id}/pull",
    response_model=GitSyncResultResponse,
    summary="Pull updates from remote branch",
)
async def pull_repository(
    repository_id: int, payload: PullRequest, db: Session = Depends(get_db)
) -> GitSyncResultResponse:
    return git_service.pull_repository(db, repository_id, payload)


@router.post(
    "/repositories/{repository_id}/push",
    response_model=GitSyncResultResponse,
    summary="Push commits to remote branch",
)
async def push_repository(
    repository_id: int, payload: PushRequest, db: Session = Depends(get_db)
) -> GitSyncResultResponse:
    return git_service.push_repository(db, repository_id, payload)


@router.get(
    "/repositories/{repository_id}/tags",
    response_model=List[GitTagSchema],
    summary="List repository tags",
)
async def list_tags(repository_id: int, db: Session = Depends(get_db)) -> List[GitTagSchema]:
    return git_service.list_tags(db, repository_id)


@router.post(
    "/repositories/{repository_id}/tags",
    response_model=List[GitTagSchema],
    status_code=status.HTTP_201_CREATED,
    summary="Create a local tag",
)
async def create_tag(
    repository_id: int, payload: CreateTagRequest, db: Session = Depends(get_db)
) -> List[GitTagSchema]:
    return git_service.create_tag(db, repository_id, payload)


@router.delete(
    "/repositories/{repository_id}/tags/{tag_name:path}",
    response_model=List[GitTagSchema],
    summary="Delete a local tag",
)
async def delete_tag(
    repository_id: int, tag_name: str, db: Session = Depends(get_db)
) -> List[GitTagSchema]:
    return git_service.delete_tag(db, repository_id, tag_name)


@router.post(
    "/repositories/{repository_id}/tags/{tag_name:path}/push",
    response_model=GitSyncResultResponse,
    summary="Push a tag to a remote repository",
)
async def push_tag(
    repository_id: int,
    tag_name: str,
    payload: PushTagRequest,
    db: Session = Depends(get_db),
) -> GitSyncResultResponse:
    return git_service.push_tag(db, repository_id, tag_name, payload)


@router.get(
    "/repositories/{repository_id}/utilities",
    response_model=GitUtilitiesResponse,
    summary="Inspect .gitignore, tracked/ignored counts, local config, and repo health",
)
async def get_repository_utilities(
    repository_id: int,
    db: Session = Depends(get_db),
) -> GitUtilitiesResponse:
    return git_service.get_repository_utilities(db, repository_id)
