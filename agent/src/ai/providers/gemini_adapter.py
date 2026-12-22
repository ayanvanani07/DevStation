"""Google Gemini Generative Language API adapter (header key auth only)."""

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


class GeminiAdapter(BaseAIProviderAdapter):
    provider_type = "gemini"
    is_local = False
    default_base_url = "https://generativelanguage.googleapis.com/v1beta"

    @staticmethod
    def _headers(api_key: Optional[str]) -> dict:
        hdrs = {"Content-Type": "application/json"}
        if api_key:
            # Never pass API keys in URL query string
            hdrs["x-goog-api-key"] = api_key.strip()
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
            raise AIProviderAdapterError("Google Gemini API key is required.", status_code=400)
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                resp = await client.get(f"{root}/models", headers=self._headers(api_key))
            if resp.status_code in (401, 403):
                raise AIProviderAdapterError("Gemini authentication failed.", status_code=401)
            if resp.status_code == 429:
                raise AIProviderAdapterError("Gemini rate limit exceeded.", status_code=429)
            if resp.status_code >= 400:
                raise AIProviderAdapterError(
                    f"Gemini error ({resp.status_code}): {redact_provider_error(resp.text, api_key)}",
                    status_code=502,
                )
            data = resp.json()
            models: List[str] = []
            for m in data.get("models", []):
                methods = m.get("supportedGenerationMethods") or []
                name = str(m.get("name") or "")
                if name.startswith("models/"):
                    name = name[len("models/") :]
                if name and (not methods or "generateContent" in methods):
                    models.append(name)
            return models
        except AIProviderAdapterError:
            raise
        except httpx.HTTPError as exc:
            raise AIProviderAdapterError(
                f"Cannot reach Gemini API: {redact_provider_error(str(exc), api_key)}",
                status_code=503,
            ) from exc

    @staticmethod
    def _build_body(request: ProviderChatRequest) -> dict:
        contents = [
            {
                "role": "model" if m.role == "assistant" else "user",
                "parts": [{"text": m.content}],
            }
            for m in request.messages
            if m.role != "system"
        ]
        body: dict = {
            "contents": contents,
            "generationConfig": {
                "temperature": request.temperature,
                "maxOutputTokens": request.max_tokens,
            },
        }
        if request.system_prompt:
            body["systemInstruction"] = {"parts": [{"text": request.system_prompt}]}
        return body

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
            raise AIProviderAdapterError("Google Gemini API key is required.", status_code=400)
        model_id = request.model.removeprefix("models/")
        try:
            async with httpx.AsyncClient(timeout=request.timeout_seconds) as client:
                resp = await client.post(
                    f"{root}/models/{model_id}:generateContent",
                    headers=self._headers(api_key),
                    json=self._build_body(request),
                )
            if resp.status_code == 429:
                raise AIProviderAdapterError("Gemini rate limit exceeded.", status_code=429)
            if resp.status_code >= 400:
                raise AIProviderAdapterError(
                    f"Gemini request failed ({resp.status_code}): {redact_provider_error(resp.text, api_key)}",
                    status_code=resp.status_code if resp.status_code < 500 else 502,
                )
            body = resp.json()
            candidates = body.get("candidates") or []
            parts = (((candidates[0].get("content") or {}).get("parts")) or []) if candidates else []
            content = "".join(str(p.get("text") or "") for p in parts if isinstance(p, dict))
            usage = body.get("usageMetadata") or {}
            in_tok = usage.get("promptTokenCount")
            out_tok = usage.get("candidatesTokenCount")
            return ProviderChatResponse(
                content=content,
                model=model_id,
                input_tokens=in_tok,
                output_tokens=out_tok,
                tokens_estimated=(in_tok is None),
                estimated_cost_usd=None,
                finish_reason=(candidates[0].get("finishReason") if candidates else None),
            )
        except AIProviderAdapterError:
            raise
        except httpx.HTTPError as exc:
            raise AIProviderAdapterError(
                f"Gemini request error: {redact_provider_error(str(exc), api_key)}",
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
            raise AIProviderAdapterError("Google Gemini API key is required.", status_code=400)
        model_id = request.model.removeprefix("models/")
        try:
            async with httpx.AsyncClient(timeout=request.timeout_seconds) as client:
                async with client.stream(
                    "POST",
                    f"{root}/models/{model_id}:streamGenerateContent?alt=sse",
                    headers=self._headers(api_key),
                    json=self._build_body(request),
                ) as resp:
                    if resp.status_code >= 400:
                        raw = (await resp.aread()).decode("utf-8", errors="replace")
                        raise AIProviderAdapterError(
                            f"Gemini stream error ({resp.status_code}): {redact_provider_error(raw, api_key)}",
                            status_code=resp.status_code if resp.status_code < 500 else 502,
                        )
                    async for raw_line in resp.aiter_lines():
                        if cancel_event is not None and cancel_event.is_set():
                            break
                        line = raw_line.strip()
                        if not line.startswith("data:"):
                            continue
                        obj = json.loads(line[5:].strip())
                        candidates = obj.get("candidates") or []
                        parts = (((candidates[0].get("content") or {}).get("parts")) or []) if candidates else []
                        delta = "".join(str(p.get("text") or "") for p in parts if isinstance(p, dict))
                        usage = obj.get("usageMetadata") or {}
                        if delta or usage:
                            yield ProviderStreamChunk(
                                delta=delta,
                                done=False,
                                input_tokens=usage.get("promptTokenCount"),
                                output_tokens=usage.get("candidatesTokenCount"),
                                tokens_estimated=(usage.get("candidatesTokenCount") is None),
                            )
                    yield ProviderStreamChunk(delta="", done=True)
        except AIProviderAdapterError:
            raise
        except httpx.HTTPError as exc:
            raise AIProviderAdapterError(
                f"Gemini stream failed: {redact_provider_error(str(exc), api_key)}",
                status_code=503,
            ) from exc
