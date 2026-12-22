"""Pydantic schemas for Phase 5 Git & Version Control Management endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class GitAvailabilitySchema(BaseModel):
    available: bool
    executable: Optional[str] = None
    version: Optional[str] = None


class RepositoryRegisterRequest(BaseModel):
    path: str = Field(..., min_length=1, max_length=1024)
    project_id: Optional[int] = None
    repository_name: Optional[str] = Field(default=None, max_length=160)


class RepositorySummarySchema(BaseModel):
    id: int
    project_id: Optional[int] = None
    project_name: Optional[str] = None
    repository_path: str
    repository_name: str
    current_branch: Optional[str] = None
    default_branch: Optional[str] = None
    latest_commit_hash: Optional[str] = None
    latest_commit_message: Optional[str] = None
    last_scanned_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class RepositoryListResponse(BaseModel):
    git_cli: GitAvailabilitySchema
    repositories: List[RepositorySummarySchema]


class RepositoryDiscoverResponse(BaseModel):
    discovered_count: int
    registered_count: int
    repositories: List[RepositorySummarySchema]


class GitChangedFileSchema(BaseModel):
    path: str
    orig_path: Optional[str] = None
    staged_status: str
    unstaged_status: str
    change_type: str
    is_staged: bool
    is_unstaged: bool
    is_untracked: bool
    is_conflicted: bool


class GitStatusDetailSchema(BaseModel):
    branch: str
    head_oid: Optional[str] = None
    upstream: Optional[str] = None
    ahead: int = 0
    behind: int = 0
    is_detached: bool = False
    is_dirty: bool = False
    has_conflicts: bool = False
    operation_state: str = "clean"
    recovery_hints: List[str] = Field(default_factory=list)
    staged_count: int = 0
    unstaged_count: int = 0
    untracked_count: int = 0
    conflicted_count: int = 0
    changes: List[GitChangedFileSchema] = Field(default_factory=list)


class GitActivitySchema(BaseModel):
    id: int
    action: str
    message: str
    created_at: datetime


class GitCommitSummarySchema(BaseModel):
    hash: str
    short_hash: str
    message: str
    author: str
    author_email: Optional[str] = None
    date: str
    refs: Optional[str] = None
    parents: List[str] = Field(default_factory=list)
    changed_files_count: Optional[int] = None


class RepositoryOverviewResponse(BaseModel):
    repository: RepositorySummarySchema
    git_cli: GitAvailabilitySchema
    status: GitStatusDetailSchema
    remote_count: int
    latest_commit: Optional[GitCommitSummarySchema] = None
    activities: List[GitActivitySchema] = Field(default_factory=list)


class DiffLineSchema(BaseModel):
    type: str
    content: str
    old_line: Optional[int] = None
    new_line: Optional[int] = None


class DiffHunkSchema(BaseModel):
    header: str
    old_start: int
    new_start: int
    lines: List[DiffLineSchema]


class FileDiffSchema(BaseModel):
    file_path: str
    old_path: Optional[str] = None
    is_binary: bool = False
    is_new_file: bool = False
    is_deleted_file: bool = False
    additions: int = 0
    deletions: int = 0
    hunks: List[DiffHunkSchema] = Field(default_factory=list)


class GitDiffResponse(BaseModel):
    files: List[FileDiffSchema] = Field(default_factory=list)
    raw_diff: str = ""
    truncated: bool = False
    notice: Optional[str] = None


class StageFilesRequest(BaseModel):
    paths: List[str] = Field(default_factory=list)
    all: bool = False


class DiscardChangesRequest(BaseModel):
    paths: List[str] = Field(default_factory=list)
    include_untracked: bool = False
    confirmed: bool = False


class CreateCommitRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    description: Optional[str] = Field(default=None, max_length=8000)
    amend: bool = False
    confirm_amend: bool = False


class CommitFileChangeSchema(BaseModel):
    status: str
    path: str


class CommitDetailResponse(BaseModel):
    commit: GitCommitSummarySchema
    files: List[CommitFileChangeSchema]
    diff: GitDiffResponse


class CommitListResponse(BaseModel):
    commits: List[GitCommitSummarySchema]
    has_more: bool


class CommitCompareResponse(BaseModel):
    base: str
    target: str
    commits: List[GitCommitSummarySchema] = Field(default_factory=list)
    diff_stat: str = ""
    diff: GitDiffResponse


class GitBranchSchema(BaseModel):
    name: str
    is_current: bool
    is_remote: bool
    upstream: Optional[str] = None
    commit_hash: Optional[str] = None
    subject: Optional[str] = None


class BranchCompareSchema(BaseModel):
    base: str
    target: str
    ahead_commits: List[GitCommitSummarySchema] = Field(default_factory=list)
    diff_stat: str = ""


class BranchListResponse(BaseModel):
    current_branch: str
    branches: List[GitBranchSchema]
    comparison: Optional[BranchCompareSchema] = None


class CreateBranchRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    start_point: Optional[str] = Field(default=None, max_length=200)
    checkout: bool = True


class CheckoutBranchRequest(BaseModel):
    branch_name: str = Field(..., min_length=1, max_length=200)
    track: bool = False


class RenameBranchRequest(BaseModel):
    new_name: str = Field(..., min_length=1, max_length=200)


class GitRemoteInfoSchema(BaseModel):
    name: str
    fetch_url: str
    push_url: str
    provider: str


class CreateRemoteRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    url: str = Field(..., min_length=1, max_length=1024)


class UpdateRemoteRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=1024)


class FetchRequest(BaseModel):
    remote: Optional[str] = None
    all_remotes: bool = False
    prune: bool = False
    tags: bool = False


class PullRequest(BaseModel):
    remote: Optional[str] = None
    branch: Optional[str] = None
    rebase: bool = False


class PushRequest(BaseModel):
    remote: Optional[str] = None
    branch: Optional[str] = None
    set_upstream: bool = False
    force_with_lease: bool = False
    confirm_force: bool = False


class PushTagRequest(BaseModel):
    remote: str = Field(default="origin", min_length=1, max_length=100)
    confirm: bool = False


class GitSyncResultResponse(BaseModel):
    success: bool
    operation: str
    output: str
    has_conflicts: bool = False
    warnings: List[str] = Field(default_factory=list)


class GitTagSchema(BaseModel):
    name: str
    target_hash: Optional[str] = None
    is_annotated: bool = False
    tagger: Optional[str] = None
    date: Optional[str] = None
    message: Optional[str] = None


class CreateTagRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    target: Optional[str] = Field(default=None, max_length=200)
    message: Optional[str] = Field(default=None, max_length=1000)
    annotated: bool = True


class GitConfigEntrySchema(BaseModel):
    key: str
    value: str


class GitRepositoryHealthSchema(BaseModel):
    healthy: bool
    operation_state: str
    head_valid: bool
    issues: List[str] = Field(default_factory=list)


class GitUtilitiesResponse(BaseModel):
    git_cli: GitAvailabilitySchema
    gitignore_exists: bool
    gitignore_content: Optional[str] = None
    gitignore_truncated: bool = False
    tracked_count: int = 0
    tracked_files: List[str] = Field(default_factory=list)
    ignored_count: int = 0
    ignored_files: List[str] = Field(default_factory=list)
    gpg_signing_enabled: bool = False
    config_entries: List[GitConfigEntrySchema] = Field(default_factory=list)
    health: GitRepositoryHealthSchema
