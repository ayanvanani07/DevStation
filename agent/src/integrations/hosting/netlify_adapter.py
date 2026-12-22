"""Netlify REST API v1 hosting provider adapter."""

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

_NETLIFY_API = "https://api.netlify.com/api/v1"


class NetlifyAdapter(BaseHostingAdapter):
    capabilities = ProviderCapabilities(
        provider="netlify",
        display_name="Netlify",
        token_help="Generate a Personal Access Token under Netlify User Settings -> Applications -> Personal access tokens.",
        required_scopes="Sites, Deploys, Builds, and Account Environment Variables",
        can_trigger_deployment=True,
        can_deploy_branch=True,
        can_cancel_deployment=True,
        can_view_logs=True,
        can_edit_config=True,
        can_manage_env_vars=True,
        editable_config_fields=[
            "build_command",
            "output_directory",
            "production_branch",
            "root_directory",
        ],
        supported_environments=["production", "deploy-preview", "branch-deploy"],
    )

    def authenticate(
        self,
        token: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> ProviderAccountInfo:
        data = execute_provider_request(
            "GET",
            f"{_NETLIFY_API}/user",
            token=token,
            transport=transport,
        )
        acct_id = str((data or {}).get("id") or "")
        acct_name = str(
            (data or {}).get("full_name") or (data or {}).get("email") or "Netlify User"
        )
        if not acct_id:
            raise HostingProviderError("Unexpected Netlify /user response.", status_code=502)
        return ProviderAccountInfo(
            account_id=acct_id,
            account_name=acct_name,
            account_metadata={
                **(account_metadata or {}),
                "email": (data or {}).get("email"),
                "slug": (data or {}).get("slug"),
            },
        )

    def _map_site(self, s: Dict[str, Any]) -> RemoteProjectInfo:
        bs = s.get("build_settings") if isinstance(s.get("build_settings"), dict) else {}
        return RemoteProjectInfo(
            provider_project_id=str(s["id"]),
            name=str(s.get("name") or s["id"]),
            repository_url=sanitize_external_url(bs.get("repo_url")),
            production_url=sanitize_external_url(s.get("ssl_url") or s.get("url")),
            framework=s.get("framework") or bs.get("framework"),
            production_branch=bs.get("repo_branch") or s.get("default_domain"),
            configuration_metadata={
                "build_command": bs.get("cmd"),
                "output_directory": bs.get("dir"),
                "root_directory": bs.get("base"),
                "account_slug": s.get("account_slug"),
                "account_id": s.get("account_id"),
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
            f"{_NETLIFY_API}/sites",
            token=token,
            params={"per_page": 50},
            transport=transport,
        )
        return [self._map_site(s) for s in (data or []) if isinstance(s, dict)]

    def get_project(
        self,
        token: str,
        provider_project_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> RemoteProjectInfo:
        sid = validate_provider_identifier(provider_project_id, "site_id")
        data = execute_provider_request(
            "GET",
            f"{_NETLIFY_API}/sites/{sid}",
            token=token,
            transport=transport,
        )
        return self._map_site(data)

    def update_project_config(
        self,
        token: str,
        provider_project_id: str,
        config_patch: Dict[str, Any],
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> RemoteProjectInfo:
        sid = validate_provider_identifier(provider_project_id, "site_id")
        field_map = {
            "build_command": "cmd",
            "output_directory": "dir",
            "production_branch": "repo_branch",
            "root_directory": "base",
        }
        bs = {
            netlify_key: config_patch[py_key]
            for py_key, netlify_key in field_map.items()
            if py_key in config_patch
        }
        if not bs:
            raise HostingProviderError("No Netlify-editable configuration fields supplied.")
        data = execute_provider_request(
            "PATCH",
            f"{_NETLIFY_API}/sites/{sid}",
            token=token,
            json_body={"build_settings": bs},
            transport=transport,
        )
        return self._map_site(data)

    def _map_deploy(self, d: Dict[str, Any]) -> RemoteDeploymentInfo:
        raw_state = str(d.get("state") or "unknown")
        ctx = str(d.get("context") or "production")
        env = "production" if ctx == "production" else "preview"
        commit = d.get("commit_ref")
        dep_id = str(d.get("deploy_id") or d.get("id") or "")
        return RemoteDeploymentInfo(
            provider_deployment_id=dep_id,
            branch=d.get("branch"),
            commit_reference=commit[:12] if isinstance(commit, str) and commit else None,
            environment=env,
            deployment_status=normalize_deployment_status("netlify", raw_state),
            provider_status=raw_state,
            deployment_url=sanitize_external_url(d.get("deploy_ssl_url") or d.get("deploy_url") or d.get("ssl_url")),
            trigger_type="git" if commit else "manual",
            started_at=parse_timestamp(d.get("created_at")),
            completed_at=parse_timestamp(d.get("published_at") or d.get("updated_at")) if raw_state == "ready" else None,
            log_endpoint=f"/deploys/{dep_id}",
        )

    def list_deployments(
        self,
        token: str,
        provider_project_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> List[RemoteDeploymentInfo]:
        sid = validate_provider_identifier(provider_project_id, "site_id")
        data = execute_provider_request(
            "GET",
            f"{_NETLIFY_API}/sites/{sid}/deploys",
            token=token,
            params={"per_page": 20},
            transport=transport,
        )
        return [self._map_deploy(d) for d in (data or []) if isinstance(d, dict)]

    def get_deployment(
        self,
        token: str,
        provider_project_id: str,
        provider_deployment_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> RemoteDeploymentInfo:
        did = validate_provider_identifier(provider_deployment_id, "deploy_id")
        data = execute_provider_request(
            "GET",
            f"{_NETLIFY_API}/deploys/{did}",
            token=token,
            transport=transport,
        )
        return self._map_deploy(data)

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
        sid = validate_provider_identifier(provider_project_id, "site_id")
        payload: Dict[str, Any] = {}
        if branch:
            payload["branch"] = branch
        data = execute_provider_request(
            "POST",
            f"{_NETLIFY_API}/sites/{sid}/builds",
            token=token,
            json_body=payload or None,
            transport=transport,
        )
        # /builds returns a build object with deploy_id and sha/done/error fields
        deploy_id = str((data or {}).get("deploy_id") or (data or {}).get("id") or "")
        if deploy_id and not (data or {}).get("state"):
            return self.get_deployment(token, sid, deploy_id, transport=transport)
        return self._map_deploy(data)

    def cancel_deployment(
        self,
        token: str,
        provider_project_id: str,
        provider_deployment_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> RemoteDeploymentInfo:
        did = validate_provider_identifier(provider_deployment_id, "deploy_id")
        data = execute_provider_request(
            "POST",
            f"{_NETLIFY_API}/deploys/{did}/cancel",
            token=token,
            transport=transport,
        )
        return self._map_deploy(data)

    def get_deployment_logs(
        self,
        token: str,
        provider_project_id: str,
        provider_deployment_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> List[str]:
        did = validate_provider_identifier(provider_deployment_id, "deploy_id")
        data = execute_provider_request(
            "GET",
            f"{_NETLIFY_API}/deploys/{did}",
            token=token,
            transport=transport,
        )
        lines: List[str] = []
        summary = (data or {}).get("summary") if isinstance((data or {}).get("summary"), dict) else {}
        for msg in (summary.get("messages") or [])[:MAX_LOG_LINES]:
            if isinstance(msg, dict):
                title = msg.get("title") or ""
                desc = msg.get("description") or ""
                lines.append(f"{title}: {desc}".strip(": "))
        if (data or {}).get("error_message"):
            lines.append(f"ERROR: {data['error_message']}")
        if not lines:
            lines.append(
                f"Deploy state: {(data or {}).get('state', 'unknown')} "
                "(Netlify full streaming build logs require interactive WebSocket log_access_attributes)."
            )
        return lines

    @staticmethod
    def _resolve_account_slug(account_metadata: Optional[Dict[str, Any]], token: str, transport) -> str:
        slug = (account_metadata or {}).get("slug") or (account_metadata or {}).get("account_slug")
        if slug:
            return str(slug)
        acct = NetlifyAdapter().authenticate(token, transport=transport)
        resolved = acct.account_metadata.get("slug")
        if not resolved:
            raise HostingProviderError(
                "Unable to determine Netlify account slug required for environment variables API."
            )
        return str(resolved)

    def list_env_vars(
        self,
        token: str,
        provider_project_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> List[RemoteEnvVarInfo]:
        sid = validate_provider_identifier(provider_project_id, "site_id")
        slug = self._resolve_account_slug(account_metadata, token, transport)
        data = execute_provider_request(
            "GET",
            f"{_NETLIFY_API}/accounts/{slug}/env",
            token=token,
            params={"site_id": sid},
            transport=transport,
        )
        out: List[RemoteEnvVarInfo] = []
        for item in (data or []):
            if not isinstance(item, dict):
                continue
            key = str(item.get("key") or "")
            is_secret = bool(item.get("is_secret", True))
            values = item.get("values") or []
            context = values[0].get("context", "all") if values and isinstance(values[0], dict) else "all"
            out.append(
                RemoteEnvVarInfo(
                    provider_variable_id=key,
                    variable_name=key,
                    environment=str(context),
                    is_secret=is_secret,
                    masked_value="••••••••" if is_secret else (values[0].get("value") if values else ""),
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
        sid = validate_provider_identifier(provider_project_id, "site_id")
        slug = self._resolve_account_slug(account_metadata, token, transport)
        ctx = environment if environment in {"production", "deploy-preview", "branch-deploy", "all"} else "production"
        execute_provider_request(
            "POST",
            f"{_NETLIFY_API}/accounts/{slug}/env",
            token=token,
            params={"site_id": sid},
            json_body=[
                {
                    "key": key,
                    "is_secret": is_secret,
                    "values": [{"value": value, "context": ctx}],
                }
            ],
            transport=transport,
        )
        return RemoteEnvVarInfo(
            provider_variable_id=key,
            variable_name=key,
            environment=ctx,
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
        sid = validate_provider_identifier(provider_project_id, "site_id")
        slug = self._resolve_account_slug(account_metadata, token, transport)
        ctx = environment or "production"
        payload: Dict[str, Any] = {"key": key}
        if value is not None:
            payload["value"] = value
            payload["context"] = ctx
        execute_provider_request(
            "PATCH",
            f"{_NETLIFY_API}/accounts/{slug}/env/{validate_provider_identifier(provider_variable_id, 'key')}",
            token=token,
            params={"site_id": sid},
            json_body=payload,
            transport=transport,
        )
        secret_flag = bool(is_secret if is_secret is not None else True)
        return RemoteEnvVarInfo(
            provider_variable_id=key,
            variable_name=key,
            environment=ctx,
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
        sid = validate_provider_identifier(provider_project_id, "site_id")
        slug = self._resolve_account_slug(account_metadata, token, transport)
        key = validate_provider_identifier(provider_variable_id, "key")
        execute_provider_request(
            "DELETE",
            f"{_NETLIFY_API}/accounts/{slug}/env/{key}",
            token=token,
            params={"site_id": sid},
            transport=transport,
        )
