"""Shared abstractions, HTTP client helper, status normalization, and error handling for hosting adapters."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx

from config import settings

SUPPORTED_PROVIDERS = {"vercel", "netlify", "github_pages"}
CANONICAL_STATUSES = {
    "Queued",
    "Building",
    "Deploying",
    "Ready",
    "Failed",
    "Canceled",
    "Unknown",
}

DEFAULT_PROVIDER_TIMEOUT = 15.0
MAX_LOG_LINES = 400


class HostingProviderError(RuntimeError):
    """Structured error raised by hosting provider adapters."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 400,
        auth_expired: bool = False,
        rate_limited: bool = False,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.auth_expired = auth_expired
        self.rate_limited = rate_limited


@dataclass
class ProviderCapabilities:
    provider: str
    display_name: str
    token_help: str
    required_scopes: str
    can_trigger_deployment: bool
    can_deploy_branch: bool
    can_cancel_deployment: bool
    can_view_logs: bool
    can_edit_config: bool
    can_manage_env_vars: bool
    editable_config_fields: List[str] = field(default_factory=list)
    supported_environments: List[str] = field(default_factory=list)


@dataclass
class ProviderAccountInfo:
    account_id: str
    account_name: str
    account_metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RemoteProjectInfo:
    provider_project_id: str
    name: str
    repository_url: Optional[str] = None
    production_url: Optional[str] = None
    framework: Optional[str] = None
    production_branch: Optional[str] = None
    configuration_metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RemoteDeploymentInfo:
    provider_deployment_id: str
    branch: Optional[str] = None
    commit_reference: Optional[str] = None
    environment: str = "production"
    deployment_status: str = "Unknown"
    provider_status: Optional[str] = None
    deployment_url: Optional[str] = None
    trigger_type: str = "manual"
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    log_endpoint: Optional[str] = None


@dataclass
class RemoteEnvVarInfo:
    provider_variable_id: Optional[str]
    variable_name: str
    environment: str
    is_secret: bool = True
    masked_value: Optional[str] = None


# ---------------------------------------------------------------------------
# Security & formatting utilities
# ---------------------------------------------------------------------------


def redact_hosting_error(text: str, token: Optional[str] = None) -> str:
    cleaned = str(text or "")
    if token and len(token) >= 4:
        cleaned = cleaned.replace(token, "[REDACTED]")
    cleaned = re.sub(r"(?i)(Bearer\s+)[A-Za-z0-9._\-]+", r"\1[REDACTED]", cleaned)
    return cleaned


def validate_provider_identifier(value: str, label: str = "identifier") -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise HostingProviderError(f"Provider {label} cannot be empty.", status_code=400)
    if ".." in cleaned or "\\" in cleaned or any(ord(c) < 32 for c in cleaned):
        raise HostingProviderError(f"Invalid provider {label}.", status_code=400)
    return cleaned


def sanitize_external_url(url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    cleaned = url.strip()
    if not cleaned:
        return None
    if not cleaned.startswith(("https://", "http://")):
        cleaned = f"https://{cleaned.lstrip('/')}"
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in {"https", "http"} or not parsed.netloc:
        return None
    return cleaned


def parse_timestamp(raw: Any) -> Optional[datetime]:
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        # Vercel returns epoch milliseconds
        sec = raw / 1000.0 if raw > 1e11 else float(raw)
        try:
            return datetime.fromtimestamp(sec, tz=timezone.utc)
        except (OSError, OverflowError, ValueError):
            return None
    if isinstance(raw, str) and raw.strip():
        text = raw.strip()
        if text.endswith("Z"):
            text = f"{text[:-1]}+00:00"
        try:
            dt = datetime.fromisoformat(text)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            return None
    return None


def normalize_deployment_status(provider: str, raw_status: Optional[str]) -> str:
    """Normalize provider status strings into DevStation canonical states."""
    if not raw_status:
        return "Unknown"
    upper = raw_status.strip().upper()
    mapping = {
        # Vercel
        "QUEUED": "Queued",
        "INITIALIZING": "Building",
        "BUILDING": "Building",
        "READY": "Ready",
        "ERROR": "Failed",
        "CANCELED": "Canceled",
        "CANCELLED": "Canceled",
        # Netlify
        "NEW": "Queued",
        "ENQUEUED": "Queued",
        "PENDING_REVIEW": "Queued",
        "PROCESSING": "Building",
        "PREPARING": "Deploying",
        "UPLOADING": "Deploying",
        "UPLOADED": "Deploying",
        "SKIPPED": "Canceled",
        # GitHub Pages
        "BUILT": "Ready",
        "ERRORED": "Failed",
    }
    return mapping.get(upper, "Unknown")


def execute_provider_request(
    method: str,
    url: str,
    *,
    token: str,
    headers: Optional[Dict[str, str]] = None,
    params: Optional[Dict[str, Any]] = None,
    json_body: Any = None,
    transport: Optional[httpx.BaseTransport] = None,
    timeout_seconds: float = DEFAULT_PROVIDER_TIMEOUT,
) -> Any:
    """Perform an HTTPS API request with strict scheme validation, redaction, and error normalization."""
    parsed = urlparse(url)
    if parsed.scheme.lower() != "https" or not parsed.netloc:
        raise HostingProviderError("Provider API requests must use HTTPS URLs.", status_code=400)

    req_headers: Dict[str, str] = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "User-Agent": f"DevStation/{settings.app_version}",
    }
    if headers:
        req_headers.update(headers)

    client_kwargs: Dict[str, Any] = {"timeout": timeout_seconds}
    if transport is not None:
        client_kwargs["transport"] = transport

    try:
        with httpx.Client(**client_kwargs) as client:
            response = client.request(
                method.upper(),
                url,
                headers=req_headers,
                params=params,
                json=json_body,
            )
    except httpx.TimeoutException as exc:
        raise HostingProviderError(
            f"Provider request timed out after {timeout_seconds:.0f}s.",
            status_code=504,
        ) from exc
    except httpx.RequestError as exc:
        raise HostingProviderError(
            redact_hosting_error(f"Network error contacting provider API: {exc}", token),
            status_code=502,
        ) from exc

    if response.status_code in {401, 403}:
        detail = _extract_error_detail(response)
        raise HostingProviderError(
            redact_hosting_error(
                f"Authentication or permission error ({response.status_code}): {detail}",
                token,
            ),
            status_code=401 if response.status_code == 401 else 403,
            auth_expired=(response.status_code == 401),
        )

    if response.status_code == 429:
        retry_after = response.headers.get("Retry-After")
        suffix = f" Retry after {retry_after}s." if retry_after else ""
        raise HostingProviderError(
            f"Provider API rate limit exceeded (HTTP 429).{suffix}",
            status_code=429,
            rate_limited=True,
        )

    if response.status_code == 404:
        detail = _extract_error_detail(response)
        raise HostingProviderError(
            redact_hosting_error(f"Provider resource not found: {detail}", token),
            status_code=404,
        )

    if response.status_code >= 500:
        raise HostingProviderError(
            f"Hosting provider service returned HTTP {response.status_code}.",
            status_code=502,
        )

    if response.status_code >= 400:
        detail = _extract_error_detail(response)
        raise HostingProviderError(
            redact_hosting_error(
                f"Provider rejected request (HTTP {response.status_code}): {detail}",
                token,
            ),
            status_code=400,
        )

    if response.status_code == 204 or not response.content:
        return None

    try:
        return response.json()
    except ValueError:
        return response.text


def _extract_error_detail(response: httpx.Response) -> str:
    try:
        data = response.json()
        if isinstance(data, dict):
            if isinstance(data.get("error"), dict) and data["error"].get("message"):
                return str(data["error"]["message"])
            if data.get("message"):
                return str(data["message"])
            if data.get("error"):
                return str(data["error"])
        return response.text[:300]
    except ValueError:
        return response.text[:300] or response.reason_phrase or "Unknown error"


# ---------------------------------------------------------------------------
# Abstract Provider Adapter
# ---------------------------------------------------------------------------


class BaseHostingAdapter(ABC):
    """Contract implemented by each external hosting provider adapter."""

    capabilities: ProviderCapabilities

    @abstractmethod
    def authenticate(
        self,
        token: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> ProviderAccountInfo:
        """Validate credentials and retrieve account details."""

    @abstractmethod
    def list_projects(
        self,
        token: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> List[RemoteProjectInfo]:
        """List accessible projects or sites from the provider."""

    @abstractmethod
    def get_project(
        self,
        token: str,
        provider_project_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> RemoteProjectInfo:
        """Retrieve metadata and configuration for a single project."""

    @abstractmethod
    def update_project_config(
        self,
        token: str,
        provider_project_id: str,
        config_patch: Dict[str, Any],
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> RemoteProjectInfo:
        """Update supported build/branch configuration fields on the provider."""

    @abstractmethod
    def list_deployments(
        self,
        token: str,
        provider_project_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> List[RemoteDeploymentInfo]:
        """Fetch recent deployments for a hosted project."""

    @abstractmethod
    def get_deployment(
        self,
        token: str,
        provider_project_id: str,
        provider_deployment_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> RemoteDeploymentInfo:
        """Fetch latest deployment status."""

    @abstractmethod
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
        """Trigger a deployment on the provider when supported."""

    @abstractmethod
    def cancel_deployment(
        self,
        token: str,
        provider_project_id: str,
        provider_deployment_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> RemoteDeploymentInfo:
        """Cancel an active deployment when supported."""

    @abstractmethod
    def get_deployment_logs(
        self,
        token: str,
        provider_project_id: str,
        provider_deployment_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> List[str]:
        """Fetch build/deployment log lines when supported."""

    @abstractmethod
    def list_env_vars(
        self,
        token: str,
        provider_project_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> List[RemoteEnvVarInfo]:
        """List project environment variable metadata (values masked)."""

    @abstractmethod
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
        """Create a provider environment variable."""

    @abstractmethod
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
        """Update an existing provider environment variable."""

    @abstractmethod
    def delete_env_var(
        self,
        token: str,
        provider_project_id: str,
        provider_variable_id: str,
        *,
        account_metadata: Optional[Dict[str, Any]] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        """Delete an environment variable on the provider."""
