"""AI Provider adapter registry & factory."""

from __future__ import annotations

from typing import Dict, List

from src.ai.providers.anthropic_adapter import AnthropicAdapter
from src.ai.providers.base import AIProviderAdapterError, BaseAIProviderAdapter
from src.ai.providers.gemini_adapter import GeminiAdapter
from src.ai.providers.ollama_adapter import OllamaAdapter
from src.ai.providers.openai_adapter import OpenAIAdapter

_ADAPTERS: Dict[str, BaseAIProviderAdapter] = {
    "ollama": OllamaAdapter(),
    "openai": OpenAIAdapter(provider_type="openai", is_local=False),
    "openai_compatible": OpenAIAdapter(provider_type="openai_compatible", is_local=False),
    "anthropic": AnthropicAdapter(),
    "gemini": GeminiAdapter(),
}


def get_ai_adapter(provider_type: str) -> BaseAIProviderAdapter:
    adapter = _ADAPTERS.get((provider_type or "").lower().strip())
    if adapter is None:
        raise AIProviderAdapterError(f"Unsupported AI provider type: '{provider_type}'.", status_code=400)
    return adapter


def list_supported_provider_types() -> List[Dict[str, object]]:
    return [
        {"provider_type": "ollama", "label": "Ollama (Local)", "default_base_url": "http://127.0.0.1:11434", "is_local": True, "requires_api_key": False},
        {"provider_type": "openai", "label": "OpenAI", "default_base_url": "https://api.openai.com/v1", "is_local": False, "requires_api_key": True},
        {"provider_type": "anthropic", "label": "Anthropic Claude", "default_base_url": "https://api.anthropic.com/v1", "is_local": False, "requires_api_key": True},
        {"provider_type": "gemini", "label": "Google Gemini", "default_base_url": "https://generativelanguage.googleapis.com/v1beta", "is_local": False, "requires_api_key": True},
        {"provider_type": "openai_compatible", "label": "OpenAI-Compatible Endpoint", "default_base_url": "http://127.0.0.1:1234/v1", "is_local": False, "requires_api_key": False},
    ]
