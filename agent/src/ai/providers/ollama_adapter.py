"""Local Ollama API adapter (`http://127.0.0.1:11434`)."""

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


class OllamaAdapter(BaseAIProviderAdapter):
    provider_type = "ollama"
    is_local = True
    default_base_url = "http://127.0.0.1:11434"

    @staticmethod
    def _headers(api_key: Optional[str]) -> dict:
        hdrs = {"Content-Type": "application/json"}
        if api_key:
            hdrs["Authorization"] = f"Bearer {api_key}"
        return hdrs

    async def test_connection(
        self,
        *,
        base_url: str,
        api_key: Optional[str] = None,
        timeout_seconds: float = 10.0,
    ) -> List[str]:
        root = (base_url or self.default_base_url).rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                resp = await client.get(f"{root}/api/tags", headers=self._headers(api_key))
            if resp.status_code >= 400:
                raise AIProviderAdapterError(
                    f"Ollama returned HTTP {resp.status_code}: {redact_provider_error(resp.text, api_key)}",
                    status_code=502,
                )
            data = resp.json()
            models = [str(m.get("name")) for m in data.get("models", []) if m.get("name")]
            return models
        except AIProviderAdapterError:
            raise
        except httpx.HTTPError as exc:
            raise AIProviderAdapterError(
                f"Cannot reach local Ollama at {root}: {redact_provider_error(str(exc), api_key)}",
                status_code=503,
            ) from exc

    async def chat(
        self,
        request: ProviderChatRequest,
        *,
        base_url: str,
        api_key: Optional[str] = None,
        cancel_event: Optional[asyncio.Event] = None,
        tuning: Optional[dict] = None,
    ) -> ProviderChatResponse:
        root = (base_url or self.default_base_url).rstrip("/")
        msgs = []
        if request.system_prompt:
            msgs.append({"role": "system", "content": request.system_prompt})
        for m in request.messages:
            msgs.append({"role": m.role, "content": m.content})

        opts = {
            "temperature": request.temperature,
            "num_predict": request.max_tokens,
        }
        if tuning:
            if tuning.get("num_ctx") is not None:
                opts["num_ctx"] = int(tuning["num_ctx"])
            if tuning.get("num_gpu") is not None and int(tuning["num_gpu"]) >= 0:
                opts["num_gpu"] = int(tuning["num_gpu"])

        payload = {
            "model": request.model,
            "messages": msgs,
            "stream": False,
            "options": opts,
        }
        if tuning and tuning.get("keep_alive") is not None:
            payload["keep_alive"] = tuning["keep_alive"]
        try:
            async with httpx.AsyncClient(timeout=request.timeout_seconds) as client:
                resp = await client.post(
                    f"{root}/api/chat",
                    headers=self._headers(api_key),
                    json=payload,
                )
            if resp.status_code >= 400:
                raise AIProviderAdapterError(
                    f"Ollama chat failed ({resp.status_code}): {redact_provider_error(resp.text, api_key)}",
                    status_code=resp.status_code if resp.status_code < 500 else 502,
                )
            body = resp.json()
            content = str((body.get("message") or {}).get("content") or "")
            in_tok = body.get("prompt_eval_count")
            out_tok = body.get("eval_count")
            estimated = in_tok is None or out_tok is None
            return ProviderChatResponse(
                content=content,
                model=str(body.get("model") or request.model),
                input_tokens=in_tok if in_tok is not None else max(1, sum(len(m["content"]) for m in msgs) // 4),
                output_tokens=out_tok if out_tok is not None else max(1, len(content) // 4),
                tokens_estimated=estimated,
                estimated_cost_usd=0.0,
                finish_reason=body.get("done_reason") or "stop",
            )
        except AIProviderAdapterError:
            raise
        except httpx.HTTPError as exc:
            raise AIProviderAdapterError(
                f"Ollama request error: {redact_provider_error(str(exc), api_key)}",
                status_code=503,
            ) from exc

    async def stream_chat(
        self,
        request: ProviderChatRequest,
        *,
        base_url: str,
        api_key: Optional[str] = None,
        cancel_event: Optional[asyncio.Event] = None,
        tuning: Optional[dict] = None,
    ) -> AsyncIterator[ProviderStreamChunk]:
        root = (base_url or self.default_base_url).rstrip("/")
        msgs = []
        if request.system_prompt:
            msgs.append({"role": "system", "content": request.system_prompt})
        for m in request.messages:
            msgs.append({"role": m.role, "content": m.content})

        opts = {
            "temperature": request.temperature,
            "num_predict": request.max_tokens,
        }
        if tuning:
            if tuning.get("num_ctx") is not None:
                opts["num_ctx"] = int(tuning["num_ctx"])
            if tuning.get("num_gpu") is not None and int(tuning["num_gpu"]) >= 0:
                opts["num_gpu"] = int(tuning["num_gpu"])

        payload = {
            "model": request.model,
            "messages": msgs,
            "stream": True,
            "options": opts,
        }
        if tuning and tuning.get("keep_alive") is not None:
            payload["keep_alive"] = tuning["keep_alive"]
        try:
            async with httpx.AsyncClient(timeout=request.timeout_seconds) as client:
                async with client.stream(
                    "POST",
                    f"{root}/api/chat",
                    headers=self._headers(api_key),
                    json=payload,
                ) as resp:
                    if resp.status_code >= 400:
                        raw = (await resp.aread()).decode("utf-8", errors="replace")
                        raise AIProviderAdapterError(
                            f"Ollama stream failed ({resp.status_code}): {redact_provider_error(raw, api_key)}",
                            status_code=resp.status_code if resp.status_code < 500 else 502,
                        )
                    async for line in resp.aiter_lines():
                        if cancel_event is not None and cancel_event.is_set():
                            break
                        if not line.strip():
                            continue
                        obj = json.loads(line)
                        delta = str((obj.get("message") or {}).get("content") or "")
                        is_done = bool(obj.get("done"))
                        if delta or is_done:
                            yield ProviderStreamChunk(
                                delta=delta,
                                done=is_done,
                                input_tokens=obj.get("prompt_eval_count"),
                                output_tokens=obj.get("eval_count"),
                                tokens_estimated=(obj.get("eval_count") is None),
                            )
        except AIProviderAdapterError:
            raise
        except httpx.HTTPError as exc:
            raise AIProviderAdapterError(
                f"Ollama streaming error: {redact_provider_error(str(exc), api_key)}",
                status_code=503,
            ) from exc

    async def list_model_details(self, *, base_url: str, api_key: Optional[str] = None, timeout_seconds: float = 10.0) -> List[dict]:
        """Fetch installed Ollama model sizes, families, and quantization tags from /api/tags."""
        root = (base_url or self.default_base_url).rstrip("/")
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            resp = await client.get(f"{root}/api/tags", headers=self._headers(api_key))
        if resp.status_code >= 400:
            raise AIProviderAdapterError(f"Ollama /api/tags failed ({resp.status_code})", status_code=502)
        running_names = set()
        try:
            for r in await self.list_running_models(base_url=root, api_key=api_key, timeout_seconds=3.0):
                if r.get("name"):
                    running_names.add(str(r["name"]))
        except Exception:
            pass
        out = []
        for m in resp.json().get("models", []):
            name = str(m.get("name") or "")
            if not name:
                continue
            details = m.get("details") or {}
            out.append(
                {
                    "model_id": name,
                    "size_bytes": m.get("size"),
                    "quantization": details.get("quantization_level"),
                    "parameter_size": details.get("parameter_size"),
                    "family": details.get("family"),
                    "is_loaded": name in running_names,
                }
            )
        return out

    async def list_running_models(self, *, base_url: str, api_key: Optional[str] = None, timeout_seconds: float = 4.0) -> List[dict]:
        root = (base_url or self.default_base_url).rstrip("/")
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            resp = await client.get(f"{root}/api/ps", headers=self._headers(api_key))
        if resp.status_code >= 400:
            return []
        return list(resp.json().get("models") or [])

    async def set_model_loaded(
        self,
        *,
        base_url: str,
        model_id: str,
        load: bool,
        api_key: Optional[str] = None,
        num_gpu: Optional[int] = None,
    ) -> dict:
        """Warm-load (keep_alive='5m') or unload (keep_alive=0) an Ollama model explicitly."""
        root = (base_url or self.default_base_url).rstrip("/")
        payload = {
            "model": model_id,
            "prompt": "",
            "stream": False,
            "keep_alive": "5m" if load else 0,
        }
        if num_gpu is not None:
            payload["options"] = {"num_gpu": int(num_gpu)}
        try:
            async with httpx.AsyncClient(timeout=60.0 if load else 15.0) as client:
                resp = await client.post(f"{root}/api/generate", headers=self._headers(api_key), json=payload)
            if resp.status_code >= 400:
                raise AIProviderAdapterError(f"Ollama load/unload failed ({resp.status_code})", status_code=502)
            return {"model_id": model_id, "loaded": load, "status": "loaded" if load else "unloaded"}
        except AIProviderAdapterError:
            raise
        except httpx.HTTPError as exc:
            raise AIProviderAdapterError(
                f"Ollama load/unload request error: {redact_provider_error(str(exc), api_key)}",
                status_code=503,
            ) from exc

    async def pull_model_stream(
        self,
        *,
        base_url: str,
        model_id: str,
        api_key: Optional[str] = None,
    ) -> AsyncIterator[dict]:
        """Explicitly stream Ollama /api/pull progress frames."""
        root = (base_url or self.default_base_url).rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=300.0) as client:
                async with client.stream(
                    "POST",
                    f"{root}/api/pull",
                    headers=self._headers(api_key),
                    json={"name": model_id, "stream": True},
                ) as resp:
                    if resp.status_code >= 400:
                        raw = (await resp.aread()).decode("utf-8", errors="replace")
                        raise AIProviderAdapterError(
                            f"Ollama pull failed ({resp.status_code}): {redact_provider_error(raw, api_key)}",
                            status_code=resp.status_code if resp.status_code < 500 else 502,
                        )
                    async for line in resp.aiter_lines():
                        if not line.strip():
                            continue
                        obj = json.loads(line)
                        if obj.get("error"):
                            raise AIProviderAdapterError(str(obj["error"]), status_code=502)
                        yield obj
        except AIProviderAdapterError:
            raise
        except httpx.HTTPError as exc:
            raise AIProviderAdapterError(
                f"Ollama pull request error: {redact_provider_error(str(exc), api_key)}",
                status_code=503,
            ) from exc

    async def delete_model(
        self,
        *,
        base_url: str,
        model_id: str,
        api_key: Optional[str] = None,
    ) -> dict:
        root = (base_url or self.default_base_url).rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.request(
                    "DELETE",
                    f"{root}/api/delete",
                    headers=self._headers(api_key),
                    json={"name": model_id},
                )
            if resp.status_code >= 400:
                raise AIProviderAdapterError(
                    f"Ollama delete failed ({resp.status_code}): {redact_provider_error(resp.text, api_key)}",
                    status_code=502,
                )
            return {"deleted": True, "model_id": model_id}
        except AIProviderAdapterError:
            raise
        except httpx.HTTPError as exc:
            raise AIProviderAdapterError(
                f"Ollama delete error: {redact_provider_error(str(exc), api_key)}",
                status_code=503,
            ) from exc
