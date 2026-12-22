"""Local llama.cpp HTTP server adapter (`http://127.0.0.1:8080/v1`)."""

from __future__ import annotations

from typing import Dict, List, Optional

import httpx

from src.ai.providers.base import AIProviderAdapterError, redact_provider_error
from src.ai.providers.openai_adapter import OpenAIAdapter


class LlamaCppAdapter(OpenAIAdapter):
    """Connects to local `llama-server` (llama.cpp) using /health, /props, and OpenAI /v1 routes."""

    provider_type = "llamacpp"
    is_local = True
    default_base_url = "http://127.0.0.1:8080/v1"

    def __init__(self) -> None:
        super().__init__(provider_type="llamacpp", is_local=True)

    @staticmethod
    def _server_origin(base_url: str) -> str:
        root = (base_url or "http://127.0.0.1:8080/v1").rstrip("/")
        if root.endswith("/v1"):
            return root[:-3]
        return root

    async def test_connection(
        self,
        *,
        base_url: str,
        api_key: Optional[str] = None,
        timeout_seconds: float = 10.0,
    ) -> List[str]:
        v1_root = (base_url or self.default_base_url).rstrip("/")
        if not v1_root.endswith("/v1"):
            v1_root = f"{v1_root}/v1"
        origin = self._server_origin(v1_root)
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                models_resp = await client.get(f"{v1_root}/models", headers=self._headers(api_key))
                if models_resp.status_code < 400:
                    data = models_resp.json()
                    models = [
                        str(m.get("id"))
                        for m in (data.get("data") or [])
                        if isinstance(m, dict) and m.get("id")
                    ]
                    if models:
                        return models
                props_resp = await client.get(f"{origin}/props", headers=self._headers(api_key))
                if props_resp.status_code < 400:
                    pdata = props_resp.json()
                    alias = pdata.get("model_alias") or pdata.get("default_generation_settings", {}).get("model")
                    if alias:
                        return [str(alias)]
                health_resp = await client.get(f"{origin}/health", headers=self._headers(api_key))
                if health_resp.status_code < 400:
                    return ["default-llamacpp-model"]
                raise AIProviderAdapterError(
                    f"llama.cpp server returned HTTP {health_resp.status_code}",
                    status_code=502,
                )
        except AIProviderAdapterError:
            raise
        except httpx.HTTPError as exc:
            raise AIProviderAdapterError(
                f"Cannot reach local llama.cpp server at {origin}: {redact_provider_error(str(exc), api_key)}",
                status_code=503,
            ) from exc

    async def inspect_server_props(self, *, base_url: str, timeout_seconds: float = 5.0) -> Dict[str, object]:
        origin = self._server_origin(base_url)
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                resp = await client.get(f"{origin}/props")
            if resp.status_code < 400 and isinstance(resp.json(), dict):
                return resp.json()
        except Exception:
            pass
        return {}
