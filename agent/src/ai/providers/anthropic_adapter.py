"""Anthropic Claude Messages API adapter."""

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


class AnthropicAdapter(BaseAIProviderAdapter):
    provider_type = "anthropic"
    is_local = False
    default_base_url = "https://api.anthropic.com/v1"

    @staticmethod
    def _headers(api_key: Optional[str]) -> dict:
        hdrs = {
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01",
        }
        if api_key:
            hdrs["x-api-key"] = api_key.strip()
        return hdrs

    async def test_connection(
        self,
        *,
        base_url: str,
        api_key: Optional[str] = None,
        timeout_seconds: float = 10.0,
    ) -> List[str]:
        root = (base_url or self.default_base_url).rstrip("/")
        if not api_key:
            raise AIProviderAdapterError("Anthropic API key is required.", status_code=400)
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                resp = await client.get(f"{root}/models", headers=self._headers(api_key))
            if resp.status_code in (401, 403):
                raise AIProviderAdapterError("Anthropic authentication failed.", status_code=401)
            if resp.status_code == 429:
                raise AIProviderAdapterError("Anthropic rate limit exceeded.", status_code=429)
            if resp.status_code >= 400:
                raise AIProviderAdapterError(
                    f"Anthropic error ({resp.status_code}): {redact_provider_error(resp.text, api_key)}",
                    status_code=502,
                )
            data = resp.json()
            return [str(m.get("id")) for m in data.get("data", []) if isinstance(m, dict) and m.get("id")]
        except AIProviderAdapterError:
            raise
        except httpx.HTTPError as exc:
            raise AIProviderAdapterError(
                f"Cannot reach Anthropic API: {redact_provider_error(str(exc), api_key)}",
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
        if not api_key:
            raise AIProviderAdapterError("Anthropic API key is required.", status_code=400)
        msgs = [
            {"role": "assistant" if m.role == "assistant" else "user", "content": m.content}
            for m in request.messages
            if m.role != "system"
        ]
        payload = {
            "model": request.model,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "messages": msgs,
        }
        if request.system_prompt:
            payload["system"] = request.system_prompt
        try:
            async with httpx.AsyncClient(timeout=request.timeout_seconds) as client:
                resp = await client.post(
                    f"{root}/messages",
                    headers=self._headers(api_key),
                    json=payload,
                )
            if resp.status_code == 429:
                raise AIProviderAdapterError("Anthropic rate limit exceeded.", status_code=429)
            if resp.status_code >= 400:
                raise AIProviderAdapterError(
                    f"Anthropic request failed ({resp.status_code}): {redact_provider_error(resp.text, api_key)}",
                    status_code=resp.status_code if resp.status_code < 500 else 502,
                )
            body = resp.json()
            text_blocks = [
                str(b.get("text") or "")
                for b in body.get("content", [])
                if isinstance(b, dict) and b.get("type") == "text"
            ]
            content = "".join(text_blocks)
            usage = body.get("usage") or {}
            return ProviderChatResponse(
                content=content,
                model=str(body.get("model") or request.model),
                input_tokens=usage.get("input_tokens"),
                output_tokens=usage.get("output_tokens"),
                tokens_estimated=(usage.get("input_tokens") is None),
                estimated_cost_usd=None,
                finish_reason=body.get("stop_reason"),
            )
        except AIProviderAdapterError:
            raise
        except httpx.HTTPError as exc:
            raise AIProviderAdapterError(
                f"Anthropic request error: {redact_provider_error(str(exc), api_key)}",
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
        if not api_key:
            raise AIProviderAdapterError("Anthropic API key is required.", status_code=400)
        msgs = [
            {"role": "assistant" if m.role == "assistant" else "user", "content": m.content}
            for m in request.messages
            if m.role != "system"
        ]
        payload = {
            "model": request.model,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "messages": msgs,
            "stream": True,
        }
        if request.system_prompt:
            payload["system"] = request.system_prompt
        try:
            async with httpx.AsyncClient(timeout=request.timeout_seconds) as client:
                async with client.stream(
                    "POST",
                    f"{root}/messages",
                    headers=self._headers(api_key),
                    json=payload,
                ) as resp:
                    if resp.status_code >= 400:
                        raw = (await resp.aread()).decode("utf-8", errors="replace")
                        raise AIProviderAdapterError(
                            f"Anthropic stream failed ({resp.status_code}): {redact_provider_error(raw, api_key)}",
                            status_code=resp.status_code if resp.status_code < 500 else 502,
                        )
                    in_tokens: Optional[int] = None
                    out_tokens: Optional[int] = None
                    async for raw_line in resp.aiter_lines():
                        if cancel_event is not None and cancel_event.is_set():
                            break
                        line = raw_line.strip()
                        if not line.startswith("data:"):
                            continue
                        obj = json.loads(line[5:].strip())
                        etype = obj.get("type")
                        if etype == "message_start":
                            in_tokens = (obj.get("message") or {}).get("usage", {}).get("input_tokens")
                        elif etype == "content_block_delta":
                            delta = str((obj.get("delta") or {}).get("text") or "")
                            if delta:
                                yield ProviderStreamChunk(delta=delta, done=False)
                        elif etype == "message_delta":
                            out_tokens = (obj.get("usage") or {}).get("output_tokens")
                        elif etype == "message_stop":
                            yield ProviderStreamChunk(
                                delta="",
                                done=True,
                                input_tokens=in_tokens,
                                output_tokens=out_tokens,
                                tokens_estimated=(out_tokens is None),
                            )
                            break
        except AIProviderAdapterError:
            raise
        except httpx.HTTPError as exc:
            raise AIProviderAdapterError(
                f"Anthropic stream error: {redact_provider_error(str(exc), api_key)}",
                status_code=503,
            ) from exc
