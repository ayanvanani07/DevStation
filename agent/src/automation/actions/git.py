"""Git workflow actions reusing Phase 5 git_service cleanly."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.automation.actions.base import ActionExecutionResult, ActionMetadata, WorkflowAction
from src.automation.context import ExecutionContext
from src.models.repository import Repository
from src.schema.git_schema import CreateCommitRequest, FetchRequest, PullRequest
from src.services import git_service


def _resolve_repo_id(db: Session, config: Dict[str, Any], ctx: ExecutionContext) -> Optional[int]:
    if config.get("repository_id"):
        return int(config["repository_id"])
    if ctx.project_id:
        repo = db.query(Repository).filter(Repository.project_id == ctx.project_id).first()
        if repo is not None:
            return repo.id
    return None


class GitStatusAction(WorkflowAction):
    metadata = ActionMetadata(
        action_type="git.status",
        category="git",
        display_name="Inspect Git Status",
        description="Read current branch, ahead/behind counts, and working tree status via Phase 5 Git service.",
        sensitive=False,
        retryable=True,
        required_integrations=["git"],
        config_schema={
            "type": "object",
            "properties": {"repository_id": {"type": "integer"}},
        },
    )

    def execute(self, db: Session, config: Dict[str, Any], ctx: ExecutionContext, approved: bool = False) -> ActionExecutionResult:
        repo_id = _resolve_repo_id(db, config, ctx)
        if not repo_id:
            return ActionExecutionResult(success=False, exit_code=1, error_message="No registered Git repository resolved for this step.")
        try:
            st = git_service.get_repository_status(db, repo_id)
        except HTTPException as exc:
            return ActionExecutionResult(success=False, exit_code=1, error_message=str(exc.detail))
        clean_state = "Clean" if st.is_clean else f"{st.changed_count} changed files"
        return ActionExecutionResult(
            success=True,
            exit_code=0,
            output_text=f"Branch: {st.current_branch or '(detached)'} | {clean_state} | ahead={st.ahead} behind={st.behind}",
            output_data={
                "repository_id": repo_id,
                "branch": st.current_branch,
                "is_clean": st.is_clean,
                "changed_count": st.changed_count,
                "ahead": st.ahead,
                "behind": st.behind,
            },
        )


class GitFetchAction(WorkflowAction):
    metadata = ActionMetadata(
        action_type="git.fetch",
        category="git",
        display_name="Git Fetch",
        description="Fetch remote updates safely without altering local working tree files.",
        sensitive=False,
        retryable=True,
        required_integrations=["git"],
        config_schema={
            "type": "object",
            "properties": {
                "repository_id": {"type": "integer"},
                "remote": {"type": "string"},
                "all_remotes": {"type": "boolean", "default": True},
            },
        },
    )

    def execute(self, db: Session, config: Dict[str, Any], ctx: ExecutionContext, approved: bool = False) -> ActionExecutionResult:
        repo_id = _resolve_repo_id(db, config, ctx)
        if not repo_id:
            return ActionExecutionResult(success=False, exit_code=1, error_message="No registered Git repository resolved.")
        try:
            res = git_service.fetch_repository(
                db,
                repo_id,
                FetchRequest(remote=config.get("remote"), all_remotes=bool(config.get("all_remotes", True))),
            )
            return ActionExecutionResult(
                success=res.success,
                exit_code=0 if res.success else 1,
                output_text=res.output or res.summary,
                output_data={"summary": res.summary},
                error_message=None if res.success else res.summary,
            )
        except HTTPException as exc:
            return ActionExecutionResult(success=False, exit_code=1, error_message=str(exc.detail))


class GitPullAction(WorkflowAction):
    metadata = ActionMetadata(
        action_type="git.pull",
        category="git",
        display_name="Git Pull",
        description="Pull updates from configured remote into current branch (non-retryable).",
        sensitive=False,
        retryable=False,
        required_integrations=["git"],
        config_schema={
            "type": "object",
            "properties": {
                "repository_id": {"type": "integer"},
                "remote": {"type": "string"},
                "branch": {"type": "string"},
            },
        },
    )

    def execute(self, db: Session, config: Dict[str, Any], ctx: ExecutionContext, approved: bool = False) -> ActionExecutionResult:
        repo_id = _resolve_repo_id(db, config, ctx)
        if not repo_id:
            return ActionExecutionResult(success=False, exit_code=1, error_message="No registered Git repository resolved.")
        try:
            res = git_service.pull_repository(
                db,
                repo_id,
                PullRequest(remote=config.get("remote"), branch=config.get("branch")),
            )
            return ActionExecutionResult(
                success=res.success,
                exit_code=0 if res.success else 1,
                output_text=res.output or res.summary,
                output_data={"summary": res.summary, "conflicts": res.conflicts},
                error_message=None if res.success else res.summary,
            )
        except HTTPException as exc:
            return ActionExecutionResult(success=False, exit_code=1, error_message=str(exc.detail))


class GitCommitAction(WorkflowAction):
    metadata = ActionMetadata(
        action_type="git.commit",
        category="git",
        display_name="Git Commit Staged Changes",
        description="Commit already-staged repository changes (irreversible history write: ALWAYS requires explicit approval).",
        sensitive=True,
        retryable=False,
        required_integrations=["git"],
        config_schema={
            "type": "object",
            "properties": {
                "repository_id": {"type": "integer"},
                "message": {"type": "string"},
            },
            "required": ["message"],
        },
    )

    def execute(self, db: Session, config: Dict[str, Any], ctx: ExecutionContext, approved: bool = False) -> ActionExecutionResult:
        if not approved:
            return ActionExecutionResult(
                success=False,
                exit_code=1,
                error_message="git.commit requires explicit user approval.",
            )
        repo_id = _resolve_repo_id(db, config, ctx)
        msg = (config.get("message") or "").strip()
        if not repo_id or not msg:
            return ActionExecutionResult(success=False, exit_code=1, error_message="repository_id and non-empty commit message are required.")
        try:
            commit = git_service.create_commit(db, repo_id, CreateCommitRequest(message=msg, amend=False))
            return ActionExecutionResult(
                success=True,
                exit_code=0,
                output_text=f"Created commit {commit.short_hash}: {commit.message}",
                output_data={"commit_hash": commit.commit_hash, "short_hash": commit.short_hash},
            )
        except HTTPException as exc:
            return ActionExecutionResult(success=False, exit_code=1, error_message=str(exc.detail))
