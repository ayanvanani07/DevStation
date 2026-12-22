"""Modular AI Provider Adapter Interfaces & Normalized Contracts."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import AsyncIterator, Dict, List, Optional

from src.monitoring.event_registry import redact_text


def redact_provider_error(message: str, api_key: Optional[str] = None) -> str:
    text = redact_text(str(message or "Provider request failed."))
    if api_key and api_key.strip():
        text = text.replace(api_key.strip(), "[REDACTED]")
    return text[:1500]


@dataclass
class ProviderChatMessage:
    role: str
    content: str


@dataclass
class ProviderChatRequest:
    model: str
    messages: List[ProviderChatMessage]
    system_prompt: Optional[str] = None
    temperature: float = 0.3
    max_tokens: int = 2048
    timeout_seconds: float = 45.0


@dataclass
class ProviderChatResponse:
    content: str
    model: str
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    tokens_estimated: bool = False
    estimated_cost_usd: Optional[float] = None
    finish_reason: Optional[str] = None


@dataclass
class ProviderStreamChunk:
    delta: str = ""
    done: bool = False
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    tokens_estimated: bool = False


class AIProviderAdapterError(RuntimeError):
    """Normalized provider adapter error with HTTP status hint."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class BaseAIProviderAdapter:
    """Common async contract implemented by all DevStation AI provider adapters."""

    provider_type: str = "base"
    is_local: bool = False
    default_base_url: str = ""

    async def test_connection(
        self,
        *,
        base_url: str,
        api_key: Optional[str] = None,
        timeout_seconds: float = 10.0,
    ) -> List[str]:
        """Verify connectivity + credentials and return discovered model IDs."""
        raise NotImplementedError

    async def list_models(
        self,
        *,
        base_url: str,
        api_key: Optional[str] = None,
        timeout_seconds: float = 10.0,
    ) -> List[str]:
        return await self.test_connection(
            base_url=base_url,
            api_key=api_key,
            timeout_seconds=timeout_seconds,
        )

    async def chat(
        self,
        request: ProviderChatRequest,
        *,
        base_url: str,
        api_key: Optional[str] = None,
        cancel_event: Optional[asyncio.Event] = None,
    ) -> ProviderChatResponse:
        raise NotImplementedError

    async def stream_chat(
        self,
        request: ProviderChatRequest,
        *,
        base_url: str,
        api_key: Optional[str] = None,
        cancel_event: Optional[asyncio.Event] = None,
    ) -> AsyncIterator[ProviderStreamChunk]:
        raise NotImplementedError
        yield  # pragma: no cover
