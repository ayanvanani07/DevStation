"""External hosting provider integration adapters (Vercel, Netlify, GitHub Pages)."""

from src.integrations.hosting.base import (
    CANONICAL_STATUSES,
    SUPPORTED_PROVIDERS,
    BaseHostingAdapter,
    HostingProviderError,
    ProviderAccountInfo,
    ProviderCapabilities,
    RemoteDeploymentInfo,
    RemoteEnvVarInfo,
    RemoteProjectInfo,
    normalize_deployment_status,
    redact_hosting_error,
)
from src.integrations.hosting.registry import (
    get_hosting_adapter,
    get_provider_capabilities,
    list_provider_capabilities,
)

__all__ = [
    "BaseHostingAdapter",
    "CANONICAL_STATUSES",
    "HostingProviderError",
    "ProviderAccountInfo",
    "ProviderCapabilities",
    "RemoteDeploymentInfo",
    "RemoteEnvVarInfo",
    "RemoteProjectInfo",
    "SUPPORTED_PROVIDERS",
    "get_hosting_adapter",
    "get_provider_capabilities",
    "list_provider_capabilities",
    "normalize_deployment_status",
    "redact_hosting_error",
]
