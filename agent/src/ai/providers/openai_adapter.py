"""OpenAI & OpenAI-compatible API adapter."""

from __future__ import annotations

import asyncio
import json
from typing import AsyncIterator, List, Optional

import httpx

from src.ai.providers.base import (
    AIProviderAdapterError,
    BaseAIProviderAdapter,
    ProviderChatRequest,
    ProviderChatResponse,
    ProviderStreamChunk,
    redact_provider_error,
)


class OpenAIAdapter(BaseAIProviderAdapter):
    provider_type = "openai"
    is_local = False
    default_base_url = "https://api.openai.com/v1"

    def __init__(self, *, provider_type: str = "openai", is_local: bool = False) -> None:
        self.provider_type = provider_type
        self.is_local = is_local

    @staticmethod
    def _headers(api_key: Optional[str]) -> dict:
        hdrs = {"Content-Type": "application/json"}
        if api_key:
            hdrs["Authorization"] = f"Bearer {api_key.strip()}"
        return hdrs

    async def test_connection(
        self,
        *,
        base_url: str,
        api_key: Optional[str] = None,
        timeout_seconds: float = 10.0,
    ) -> List[str]:
        root = (base_url or self.default_base_url).rstrip("/")
        if self.provider_type == "openai" and not api_key:
            raise AIProviderAdapterError("OpenAI API key is required.", status_code=400)
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                resp = await client.get(f"{root}/models", headers=self._headers(api_key))
            if resp.status_code in (401, 403):
                raise AIProviderAdapterError("Authentication failed with provider API key.", status_code=401)
            if resp.status_code == 429:
                raise AIProviderAdapterError("Provider rate limit exceeded during connection test.", status_code=429)
            if resp.status_code >= 400:
                raise AIProviderAdapterError(
                    f"Provider returned HTTP {resp.status_code}: {redact_provider_error(resp.text, api_key)}",
                    status_code=502,
                )
            data = resp.json()
            raw_list = data.get("data", []) if isinstance(data, dict) else []
            models = [str(m.get("id")) for m in raw_list if isinstance(m, dict) and m.get("id")]
            return sorted(models)[:200]
        except AIProviderAdapterError:
            raise
        except httpx.HTTPError as exc:
            raise AIProviderAdapterError(
                f"Cannot connect to {root}: {redact_provider_error(str(exc), api_key)}",
                status_code=503,
            ) from exc

    async def chat(
        self,
        request: ProviderChatRequest,
        *,
        base_url: str,
        api_key: Optional[str] = None,
        cancel_event: Optional[asyncio.Event] = None,
    ) -> ProviderChatResponse:
        root = (base_url or self.default_base_url).rstrip("/")
        msgs = []
        if request.system_prompt:
            msgs.append({"role": "system", "content": request.system_prompt})
        for m in request.messages:
            msgs.append({"role": m.role, "content": m.content})

        payload = {
            "model": request.model,
            "messages": msgs,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "stream": False,
        }
        try:
            async with httpx.AsyncClient(timeout=request.timeout_seconds) as client:
                resp = await client.post(
                    f"{root}/chat/completions",
                    headers=self._headers(api_key),
                    json=payload,
                )
            if resp.status_code == 429:
                raise AIProviderAdapterError("Provider rate limit exceeded. Please retry later.", status_code=429)
            if resp.status_code >= 400:
                raise AIProviderAdapterError(
                    f"Provider error ({resp.status_code}): {redact_provider_error(resp.text, api_key)}",
                    status_code=resp.status_code if resp.status_code < 500 else 502,
                )
            body = resp.json()
            choices = body.get("choices") or []
            content = str(((choices[0].get("message") or {}).get("content") or "")) if choices else ""
            usage = body.get("usage") or {}
            in_tok = usage.get("prompt_tokens")
            out_tok = usage.get("completion_tokens")
            return ProviderChatResponse(
                content=content,
                model=str(body.get("model") or request.model),
                input_tokens=in_tok,
                output_tokens=out_tok,
                tokens_estimated=(in_tok is None or out_tok is None),
                estimated_cost_usd=None,
                finish_reason=(choices[0].get("finish_reason") if choices else None),
            )
        except AIProviderAdapterError:
            raise
        except httpx.HTTPError as exc:
            raise AIProviderAdapterError(
                f"Provider request failed: {redact_provider_error(str(exc), api_key)}",
                status_code=503,
            ) from exc

    async def stream_chat(
        self,
        request: ProviderChatRequest,
        *,
        base_url: str,
        api_key: Optional[str] = None,
        cancel_event: Optional[asyncio.Event] = None,
    ) -> AsyncIterator[ProviderStreamChunk]:
        root = (base_url or self.default_base_url).rstrip("/")
        msgs = []
        if request.system_prompt:
            msgs.append({"role": "system", "content": request.system_prompt})
        for m in request.messages:
            msgs.append({"role": m.role, "content": m.content})

        payload = {
            "model": request.model,
            "messages": msgs,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "stream": True,
        }
        try:
            async with httpx.AsyncClient(timeout=request.timeout_seconds) as client:
                async with client.stream(
                    "POST",
                    f"{root}/chat/completions",
                    headers=self._headers(api_key),
                    json=payload,
                ) as resp:
                    if resp.status_code == 429:
                        raise AIProviderAdapterError("Provider rate limit exceeded.", status_code=429)
                    if resp.status_code >= 400:
                        raw = (await resp.aread()).decode("utf-8", errors="replace")
                        raise AIProviderAdapterError(
                            f"Streaming error ({resp.status_code}): {redact_provider_error(raw, api_key)}",
                            status_code=resp.status_code if resp.status_code < 500 else 502,
                        )
                    async for raw_line in resp.aiter_lines():
                        if cancel_event is not None and cancel_event.is_set():
                            break
                        line = raw_line.strip()
                        if not line or not line.startswith("data:"):
                            continue
                        data_part = line[5:].strip()
                        if data_part == "[DONE]":
                            yield ProviderStreamChunk(delta="", done=True)
                            break
                        obj = json.loads(data_part)
                        usage = obj.get("usage") or {}
                        choices = obj.get("choices") or []
                        delta = ""
                        if choices:
                            delta = str(((choices[0].get("delta") or {}).get("content") or ""))
                        if delta or usage:
                            yield ProviderStreamChunk(
                                delta=delta,
                                done=False,
                                input_tokens=usage.get("prompt_tokens"),
                                output_tokens=usage.get("completion_tokens"),
                                tokens_estimated=(usage.get("completion_tokens") is None),
                            )
        except AIProviderAdapterError:
            raise
        except httpx.HTTPError as exc:
            raise AIProviderAdapterError(
                f"Provider streaming failed: {redact_provider_error(str(exc), api_key)}",
                status_code=503,
            ) from exc
