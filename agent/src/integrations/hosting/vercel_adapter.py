"""Vercel REST API hosting provider adapter."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import httpx

from src.integrations.hosting.base import (
    MAX_LOG_LINES,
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

_VERCEL_API = "https://api.vercel.com"


class VercelAdapter(BaseHostingAdapter):
    capabilities = ProviderCapabilities(
        provider="vercel",
        display_name="Vercel",
        token_help="Create a Personal Access Token in Vercel Account Settings -> Tokens.",
        required_scopes="Projects, Deployments, and Environment Variables access",
        can_trigger_deployment=True,
        can_deploy_branch=True,
        can_cancel_deployment=True,
        can_view_logs=True,
        can_edit_config=True,
        can_manage_env_vars=True,
        editable_config_fields=[
            "framework",
            "build_command",
            "install_command",
            "output_directory",
            "root_directory",
        ],
        supported_environments=["production", "preview", "development"],
    )

    @staticmethod
    def _team_params(account_metadata: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        team_id = (account_metadata or {}).get("team_id")
        return {"teamId": str(team_id).strip()} if team_id else {}

    def authenticate(
        self,
        token: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> ProviderAccountInfo:
        data = execute_provider_request(
            "GET",
            f"{_VERCEL_API}/v2/user",
            token=token,
            params=self._team_params(account_metadata),
            transport=transport,
        )
        user = (data or {}).get("user") or data or {}
        acct_id = str(user.get("id") or user.get("uid") or "")
        acct_name = str(user.get("username") or user.get("name") or user.get("email") or "Vercel User")
        if not acct_id:
            raise HostingProviderError("Unexpected Vercel /v2/user response.", status_code=502)
        return ProviderAccountInfo(
            account_id=acct_id,
            account_name=acct_name,
            account_metadata={
                **(account_metadata or {}),
                "email": user.get("email"),
                "username": user.get("username"),
            },
        )

    def _map_project(self, p: Dict[str, Any]) -> RemoteProjectInfo:
        link = p.get("link") if isinstance(p.get("link"), dict) else {}
        targets = p.get("targets") if isinstance(p.get("targets"), dict) else {}
        prod_target = targets.get("production") if isinstance(targets.get("production"), dict) else {}

        repo_url = None
        if link.get("org") and link.get("repo"):
            link_type = link.get("type", "github")
            host = "github.com" if link_type == "github" else "gitlab.com"
            repo_url = f"https://{host}/{link['org']}/{link['repo']}"

        prod_alias = prod_target.get("url")
        if not prod_alias and isinstance(prod_target.get("alias"), list) and prod_target["alias"]:
            prod_alias = prod_target["alias"][0]

        latest_deploys = p.get("latestDeployments") if isinstance(p.get("latestDeployments"), list) else []
        if not prod_alias and latest_deploys:
            first_alias = latest_deploys[0].get("alias")
            if isinstance(first_alias, list) and first_alias:
                prod_alias = first_alias[0]
            elif latest_deploys[0].get("url"):
                prod_alias = latest_deploys[0]["url"]

        return RemoteProjectInfo(
            provider_project_id=str(p["id"]),
            name=str(p.get("name") or p["id"]),
            repository_url=sanitize_external_url(repo_url),
            production_url=sanitize_external_url(prod_alias),
            framework=p.get("framework"),
            production_branch=link.get("productionBranch") or "main",
            configuration_metadata={
                "build_command": p.get("buildCommand"),
                "install_command": p.get("installCommand"),
                "output_directory": p.get("outputDirectory"),
                "root_directory": p.get("rootDirectory"),
                "node_version": p.get("nodeVersion"),
                "link_type": link.get("type"),
                "repo_id": link.get("repoId"),
                "org": link.get("org"),
                "repo": link.get("repo"),
                "latest_deployment_id": latest_deploys[0].get("id") if latest_deploys else None,
            },
        )

    def list_projects(
        self,
        token: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> List[RemoteProjectInfo]:
        data = execute_provider_request(
            "GET",
            f"{_VERCEL_API}/v9/projects",
            token=token,
            params={**self._team_params(account_metadata), "limit": 50},
            transport=transport,
        )
        projects = (data or {}).get("projects") or []
        return [self._map_project(p) for p in projects]

    def get_project(
        self,
        token: str,
        provider_project_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> RemoteProjectInfo:
        pid = validate_provider_identifier(provider_project_id, "project_id")
        data = execute_provider_request(
            "GET",
            f"{_VERCEL_API}/v9/projects/{pid}",
            token=token,
            params=self._team_params(account_metadata),
            transport=transport,
        )
        return self._map_project(data)

    def update_project_config(
        self,
        token: str,
        provider_project_id: str,
        config_patch: Dict[str, Any],
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> RemoteProjectInfo:
        pid = validate_provider_identifier(provider_project_id, "project_id")
        field_map = {
            "framework": "framework",
            "build_command": "buildCommand",
            "install_command": "installCommand",
            "output_directory": "outputDirectory",
            "root_directory": "rootDirectory",
        }
        payload = {
            vercel_key: config_patch[py_key]
            for py_key, vercel_key in field_map.items()
            if py_key in config_patch
        }
        if not payload:
            raise HostingProviderError("No Vercel-editable configuration fields supplied.")
        data = execute_provider_request(
            "PATCH",
            f"{_VERCEL_API}/v9/projects/{pid}",
            token=token,
            params=self._team_params(account_metadata),
            json_body=payload,
            transport=transport,
        )
        return self._map_project(data)

    def _map_deployment(self, d: Dict[str, Any]) -> RemoteDeploymentInfo:
        meta = d.get("meta") if isinstance(d.get("meta"), dict) else {}
        raw_state = str(d.get("readyState") or d.get("state") or "UNKNOWN")
        branch = (
            meta.get("githubCommitRef")
            or meta.get("gitlabCommitRef")
            or meta.get("bitbucketCommitRef")
        )
        commit = (
            meta.get("githubCommitSha")
            or meta.get("gitlabCommitSha")
            or meta.get("bitbucketCommitSha")
        )
        target = d.get("target") or "preview"
        dep_id = str(d.get("uid") or d.get("id") or "")
        return RemoteDeploymentInfo(
            provider_deployment_id=dep_id,
            branch=branch,
            commit_reference=commit[:12] if isinstance(commit, str) and commit else None,
            environment="production" if target == "production" else "preview",
            deployment_status=normalize_deployment_status("vercel", raw_state),
            provider_status=raw_state,
            deployment_url=sanitize_external_url(d.get("url")),
            trigger_type="git" if branch else "manual",
            started_at=parse_timestamp(d.get("buildingAt") or d.get("createdAt") or d.get("created")),
            completed_at=parse_timestamp(d.get("ready")),
            log_endpoint=f"/v2/deployments/{dep_id}/events",
        )

    def list_deployments(
        self,
        token: str,
        provider_project_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> List[RemoteDeploymentInfo]:
        pid = validate_provider_identifier(provider_project_id, "project_id")
        data = execute_provider_request(
            "GET",
            f"{_VERCEL_API}/v6/deployments",
            token=token,
            params={**self._team_params(account_metadata), "projectId": pid, "limit": 20},
            transport=transport,
        )
        items = (data or {}).get("deployments") or []
        return [self._map_deployment(d) for d in items]

    def get_deployment(
        self,
        token: str,
        provider_project_id: str,
        provider_deployment_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> RemoteDeploymentInfo:
        did = validate_provider_identifier(provider_deployment_id, "deployment_id")
        data = execute_provider_request(
            "GET",
            f"{_VERCEL_API}/v13/deployments/{did}",
            token=token,
            params=self._team_params(account_metadata),
            transport=transport,
        )
        return self._map_deployment(data)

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
        pid = validate_provider_identifier(provider_project_id, "project_id")
        meta = project_metadata or {}
        body: Dict[str, Any] = {
            "name": project_name,
            "project": pid,
            "target": "production" if environment == "production" else None,
        }
        if body["target"] is None:
            body.pop("target")

        if meta.get("repo_id") and meta.get("link_type"):
            body["gitSource"] = {
                "type": meta["link_type"],
                "repoId": meta["repo_id"],
                "ref": branch or meta.get("production_branch") or "main",
            }
        elif meta.get("org") and meta.get("repo"):
            body["gitSource"] = {
                "type": meta.get("link_type") or "github",
                "org": meta["org"],
                "repo": meta["repo"],
                "ref": branch or meta.get("production_branch") or "main",
            }
        elif meta.get("latest_deployment_id"):
            body["deploymentId"] = meta["latest_deployment_id"]
        else:
            raise HostingProviderError(
                "Vercel project has no linked Git repository or previous deployment to redeploy.",
                status_code=400,
            )

        data = execute_provider_request(
            "POST",
            f"{_VERCEL_API}/v13/deployments",
            token=token,
            params=self._team_params(account_metadata),
            json_body=body,
            transport=transport,
        )
        return self._map_deployment(data)

    def cancel_deployment(
        self,
        token: str,
        provider_project_id: str,
        provider_deployment_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> RemoteDeploymentInfo:
        did = validate_provider_identifier(provider_deployment_id, "deployment_id")
        data = execute_provider_request(
            "PATCH",
            f"{_VERCEL_API}/v12/deployments/{did}/cancel",
            token=token,
            params=self._team_params(account_metadata),
            transport=transport,
        )
        return self._map_deployment(data)

    def get_deployment_logs(
        self,
        token: str,
        provider_project_id: str,
        provider_deployment_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> List[str]:
        did = validate_provider_identifier(provider_deployment_id, "deployment_id")
        data = execute_provider_request(
            "GET",
            f"{_VERCEL_API}/v2/deployments/{did}/events",
            token=token,
            params={**self._team_params(account_metadata), "limit": MAX_LOG_LINES},
            transport=transport,
        )
        if not isinstance(data, list):
            return []
        lines: List[str] = []
        for evt in data[:MAX_LOG_LINES]:
            if not isinstance(evt, dict):
                continue
            payload = evt.get("payload") if isinstance(evt.get("payload"), dict) else {}
            text = evt.get("text") or payload.get("text") or ""
            if text:
                lines.append(str(text))
        return lines

    def list_env_vars(
        self,
        token: str,
        provider_project_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> List[RemoteEnvVarInfo]:
        pid = validate_provider_identifier(provider_project_id, "project_id")
        data = execute_provider_request(
            "GET",
            f"{_VERCEL_API}/v9/projects/{pid}/env",
            token=token,
            params=self._team_params(account_metadata),
            transport=transport,
        )
        envs = (data or {}).get("envs") or []
        out: List[RemoteEnvVarInfo] = []
        for item in envs:
            targets = item.get("target") or ["production"]
            env_name = targets[0] if isinstance(targets, list) and targets else str(targets)
            var_type = str(item.get("type") or "encrypted").lower()
            is_secret = var_type in {"secret", "encrypted", "sensitive"}
            out.append(
                RemoteEnvVarInfo(
                    provider_variable_id=str(item.get("id") or ""),
                    variable_name=str(item.get("key") or ""),
                    environment=str(env_name),
                    is_secret=is_secret,
                    masked_value="••••••••" if is_secret else str(item.get("value") or ""),
                )
            )
        return out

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
        pid = validate_provider_identifier(provider_project_id, "project_id")
        target = environment if environment in {"production", "preview", "development"} else "production"
        data = execute_provider_request(
            "POST",
            f"{_VERCEL_API}/v10/projects/{pid}/env",
            token=token,
            params=self._team_params(account_metadata),
            json_body={
                "key": key,
                "value": value,
                "type": "encrypted" if is_secret else "plain",
                "target": [target],
            },
            transport=transport,
        )
        created = (data or {}).get("created") or data or {}
        if isinstance(created, list) and created:
            created = created[0]
        return RemoteEnvVarInfo(
            provider_variable_id=str(created.get("id") or ""),
            variable_name=key,
            environment=target,
            is_secret=is_secret,
            masked_value="••••••••" if is_secret else value,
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
        pid = validate_provider_identifier(provider_project_id, "project_id")
        vid = validate_provider_identifier(provider_variable_id, "variable_id")
        body: Dict[str, Any] = {"key": key}
        if value is not None:
            body["value"] = value
        if environment:
            body["target"] = [environment]
        if is_secret is not None:
            body["type"] = "encrypted" if is_secret else "plain"
        data = execute_provider_request(
            "PATCH",
            f"{_VERCEL_API}/v9/projects/{pid}/env/{vid}",
            token=token,
            params=self._team_params(account_metadata),
            json_body=body,
            transport=transport,
        )
        secret_flag = bool(is_secret if is_secret is not None else True)
        return RemoteEnvVarInfo(
            provider_variable_id=str((data or {}).get("id") or vid),
            variable_name=key,
            environment=environment or "production",
            is_secret=secret_flag,
            masked_value="••••••••" if secret_flag else value,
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
        pid = validate_provider_identifier(provider_project_id, "project_id")
        vid = validate_provider_identifier(provider_variable_id, "variable_id")
        execute_provider_request(
            "DELETE",
            f"{_VERCEL_API}/v9/projects/{pid}/env/{vid}",
            token=token,
            params=self._team_params(account_metadata),
            transport=transport,
        )
