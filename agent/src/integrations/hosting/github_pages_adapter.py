"""GitHub Pages REST API hosting provider adapter."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import httpx

from src.integrations.hosting.base import (
    BaseHostingAdapter,
    HostingProviderError,
    ProviderAccountInfo,
    ProviderCapabilities,
    RemoteDeploymentInfo,
    RemoteEnvVarInfo,
    RemoteProjectInfo,
    execute_provider_request,
    normalize_deployment_status,
    parse_timestamp,
    sanitize_external_url,
    validate_provider_identifier,
)

_GITHUB_API = "https://api.github.com"
_GITHUB_HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
}


class GitHubPagesAdapter(BaseHostingAdapter):
    capabilities = ProviderCapabilities(
        provider="github_pages",
        display_name="GitHub Pages",
        token_help="Create a Personal Access Token with repo / pages & metadata permissions in GitHub Developer Settings.",
        required_scopes="repo (or Pages read/write + metadata:read)",
        can_trigger_deployment=True,
        can_deploy_branch=False,
        can_cancel_deployment=False,
        can_view_logs=False,
        can_edit_config=True,
        can_manage_env_vars=False,
        editable_config_fields=["production_branch", "output_directory"],
        supported_environments=["production"],
    )

    @staticmethod
    def _validate_owner_repo(provider_project_id: str) -> str:
        cleaned = validate_provider_identifier(provider_project_id, "repository (owner/repo)")
        parts = cleaned.split("/")
        if len(parts) != 2 or not parts[0] or not parts[1]:
            raise HostingProviderError(
                "GitHub Pages project identifier must be formatted as 'owner/repo'.",
                status_code=400,
            )
        return f"{parts[0]}/{parts[1]}"

    def authenticate(
        self,
        token: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> ProviderAccountInfo:
        data = execute_provider_request(
            "GET",
            f"{_GITHUB_API}/user",
            token=token,
            headers=_GITHUB_HEADERS,
            transport=transport,
        )
        acct_id = str((data or {}).get("id") or "")
        login = str((data or {}).get("login") or "")
        if not acct_id or not login:
            raise HostingProviderError("Unexpected GitHub /user response.", status_code=502)
        return ProviderAccountInfo(
            account_id=acct_id,
            account_name=str((data or {}).get("name") or login),
            account_metadata={
                **(account_metadata or {}),
                "login": login,
            },
        )

    def _map_pages_site(
        self, repo_data: Optional[Dict[str, Any]], pages_data: Dict[str, Any], owner_repo: str
    ) -> RemoteProjectInfo:
        source = pages_data.get("source") if isinstance(pages_data.get("source"), dict) else {}
        branch = source.get("branch")
        path = source.get("path")
        repo_url = (repo_data or {}).get("html_url") or f"https://github.com/{owner_repo}"
        return RemoteProjectInfo(
            provider_project_id=owner_repo,
            name=(repo_data or {}).get("name") or owner_repo.split("/", 1)[1],
            repository_url=sanitize_external_url(repo_url),
            production_url=sanitize_external_url(pages_data.get("html_url")),
            framework="github-pages",
            production_branch=branch,
            configuration_metadata={
                "build_type": pages_data.get("build_type") or "legacy",
                "output_directory": path or "/",
                "cname": pages_data.get("cname"),
                "https_enforced": pages_data.get("https_enforced"),
                "full_name": owner_repo,
            },
        )

    def list_projects(
        self,
        token: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> List[RemoteProjectInfo]:
        repos = execute_provider_request(
            "GET",
            f"{_GITHUB_API}/user/repos",
            token=token,
            headers=_GITHUB_HEADERS,
            params={"per_page": 50, "sort": "updated"},
            transport=transport,
        )
        results: List[RemoteProjectInfo] = []
        for repo in (repos or []):
            if not isinstance(repo, dict) or not repo.get("has_pages"):
                continue
            full_name = str(repo.get("full_name") or "")
            if not full_name:
                continue
            try:
                pages_data = execute_provider_request(
                    "GET",
                    f"{_GITHUB_API}/repos/{full_name}/pages",
                    token=token,
                    headers=_GITHUB_HEADERS,
                    transport=transport,
                )
                if isinstance(pages_data, dict):
                    results.append(self._map_pages_site(repo, pages_data, full_name))
            except HostingProviderError:
                continue
        return results

    def get_project(
        self,
        token: str,
        provider_project_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> RemoteProjectInfo:
        owner_repo = self._validate_owner_repo(provider_project_id)
        pages_data = execute_provider_request(
            "GET",
            f"{_GITHUB_API}/repos/{owner_repo}/pages",
            token=token,
            headers=_GITHUB_HEADERS,
            transport=transport,
        )
        return self._map_pages_site(None, pages_data or {}, owner_repo)

    def update_project_config(
        self,
        token: str,
        provider_project_id: str,
        config_patch: Dict[str, Any],
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> RemoteProjectInfo:
        owner_repo = self._validate_owner_repo(provider_project_id)
        current = execute_provider_request(
            "GET",
            f"{_GITHUB_API}/repos/{owner_repo}/pages",
            token=token,
            headers=_GITHUB_HEADERS,
            transport=transport,
        )
        cur_src = (current or {}).get("source") if isinstance((current or {}).get("source"), dict) else {}
        branch = config_patch.get("production_branch") or cur_src.get("branch") or "main"
        path = config_patch.get("output_directory") or cur_src.get("path") or "/"
        if path not in {"/", "/docs"}:
            raise HostingProviderError(
                "GitHub Pages output directory only supports '/' or '/docs'."
            )
        execute_provider_request(
            "PUT",
            f"{_GITHUB_API}/repos/{owner_repo}/pages",
            token=token,
            headers=_GITHUB_HEADERS,
            json_body={"source": {"branch": branch, "path": path}},
            transport=transport,
        )
        return self.get_project(token, owner_repo, transport=transport)

    def _map_build(self, b: Dict[str, Any], owner_repo: str) -> RemoteDeploymentInfo:
        raw_status = str(b.get("status") or "unknown")
        commit = b.get("commit")
        created_at = b.get("created_at")
        url_str = str(b.get("url") or "")
        # Extract build numeric suffix or fallback to commit+timestamp
        build_id = url_str.rstrip("/").split("/")[-1] if url_str else f"{commit or 'build'}-{created_at or ''}"
        return RemoteDeploymentInfo(
            provider_deployment_id=str(build_id),
            branch=None,
            commit_reference=commit[:12] if isinstance(commit, str) and commit else None,
            environment="production",
            deployment_status=normalize_deployment_status("github_pages", raw_status),
            provider_status=raw_status,
            deployment_url=None,
            trigger_type="pages_build",
            started_at=parse_timestamp(created_at),
            completed_at=parse_timestamp(b.get("updated_at")) if raw_status in {"built", "errored"} else None,
            log_endpoint=None,
        )

    def list_deployments(
        self,
        token: str,
        provider_project_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> List[RemoteDeploymentInfo]:
        owner_repo = self._validate_owner_repo(provider_project_id)
        builds = execute_provider_request(
            "GET",
            f"{_GITHUB_API}/repos/{owner_repo}/pages/builds",
            token=token,
            headers=_GITHUB_HEADERS,
            params={"per_page": 20},
            transport=transport,
        )
        return [self._map_build(b, owner_repo) for b in (builds or []) if isinstance(b, dict)]

    def get_deployment(
        self,
        token: str,
        provider_project_id: str,
        provider_deployment_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> RemoteDeploymentInfo:
        owner_repo = self._validate_owner_repo(provider_project_id)
        did = validate_provider_identifier(provider_deployment_id, "build_id")
        data = execute_provider_request(
            "GET",
            f"{_GITHUB_API}/repos/{owner_repo}/pages/builds/{did}",
            token=token,
            headers=_GITHUB_HEADERS,
            transport=transport,
        )
        return self._map_build(data or {}, owner_repo)

    def trigger_deployment(
        self,
        token: str,
        provider_project_id: str,
        *,
        project_name: str,
        branch: Optional[str] = None,
        environment: str = "production",
        project_metadata: Optional[Dict[str, Any]] = None,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> RemoteDeploymentInfo:
        owner_repo = self._validate_owner_repo(provider_project_id)
        data = execute_provider_request(
            "POST",
            f"{_GITHUB_API}/repos/{owner_repo}/pages/builds",
            token=token,
            headers=_GITHUB_HEADERS,
            transport=transport,
        )
        return self._map_build(data or {"status": "queued"}, owner_repo)

    def cancel_deployment(
        self,
        token: str,
        provider_project_id: str,
        provider_deployment_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> RemoteDeploymentInfo:
        raise HostingProviderError(
            "GitHub Pages REST API does not support cancelling an in-progress Pages build.",
            status_code=501,
        )

    def get_deployment_logs(
        self,
        token: str,
        provider_project_id: str,
        provider_deployment_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> List[str]:
        raise HostingProviderError(
            "GitHub Pages REST API does not expose streaming build log output for Pages builds.",
            status_code=501,
        )

    def list_env_vars(
        self,
        token: str,
        provider_project_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> List[RemoteEnvVarInfo]:
        raise HostingProviderError(
            "GitHub Pages is a static hosting target and does not support runtime hosting environment variables.",
            status_code=501,
        )

    def create_env_var(
        self,
        token: str,
        provider_project_id: str,
        *,
        key: str,
        value: str,
        environment: str,
        is_secret: bool = True,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> RemoteEnvVarInfo:
        raise HostingProviderError(
            "GitHub Pages does not support hosting environment variables.",
            status_code=501,
        )

    def update_env_var(
        self,
        token: str,
        provider_project_id: str,
        provider_variable_id: str,
        *,
        key: str,
        value: Optional[str] = None,
        environment: Optional[str] = None,
        is_secret: Optional[bool] = None,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> RemoteEnvVarInfo:
        raise HostingProviderError(
            "GitHub Pages does not support hosting environment variables.",
            status_code=501,
        )

    def delete_env_var(
        self,
        token: str,
        provider_project_id: str,
        provider_variable_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        raise HostingProviderError(
            "GitHub Pages does not support hosting environment variables.",
            status_code=501,
        )
