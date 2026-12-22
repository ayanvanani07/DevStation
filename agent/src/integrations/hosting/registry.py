"""Hosting provider adapter registry and capability metadata lookup."""

from __future__ import annotations

from dataclasses import asdict
from typing import Dict, List

from src.integrations.hosting.base import (
    SUPPORTED_PROVIDERS,
    BaseHostingAdapter,
    HostingProviderError,
    ProviderCapabilities,
)
from src.integrations.hosting.github_pages_adapter import GitHubPagesAdapter
from src.integrations.hosting.netlify_adapter import NetlifyAdapter
from src.integrations.hosting.vercel_adapter import VercelAdapter

_ADAPTERS: Dict[str, BaseHostingAdapter] = {
    "vercel": VercelAdapter(),
    "netlify": NetlifyAdapter(),
    "github_pages": GitHubPagesAdapter(),
}


def get_hosting_adapter(provider: str) -> BaseHostingAdapter:
    key = (provider or "").strip().lower()
    if key not in SUPPORTED_PROVIDERS or key not in _ADAPTERS:
        raise HostingProviderError(
            f"Unsupported hosting provider '{provider}'. Supported providers: vercel, netlify, github_pages.",
            status_code=400,
        )
    return _ADAPTERS[key]


def get_provider_capabilities(provider: str) -> ProviderCapabilities:
    return get_hosting_adapter(provider).capabilities


def list_provider_capabilities() -> List[Dict[str, object]]:
    return [asdict(_ADAPTERS[k].capabilities) for k in ("vercel", "netlify", "github_pages")]
