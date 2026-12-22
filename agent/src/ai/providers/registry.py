"""AI Provider adapter registry & zero-paid-default provider catalog."""

from __future__ import annotations

from typing import Dict, List

from src.ai.providers.anthropic_adapter import AnthropicAdapter
from src.ai.providers.base import AIProviderAdapterError, BaseAIProviderAdapter
from src.ai.providers.gemini_adapter import GeminiAdapter
from src.ai.providers.llamacpp_adapter import LlamaCppAdapter
from src.ai.providers.ollama_adapter import OllamaAdapter
from src.ai.providers.openai_adapter import OpenAIAdapter

_ADAPTERS: Dict[str, BaseAIProviderAdapter] = {
    "ollama": OllamaAdapter(),
    "lmstudio": OpenAIAdapter(provider_type="lmstudio", is_local=True),
    "llamacpp": LlamaCppAdapter(),
    "openai_compatible": OpenAIAdapter(provider_type="openai_compatible", is_local=False),
    "groq": OpenAIAdapter(provider_type="groq", is_local=False),
    "openrouter": OpenAIAdapter(provider_type="openrouter", is_local=False),
    "openai": OpenAIAdapter(provider_type="openai", is_local=False),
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
        {
            "provider_type": "ollama",
            "label": "Ollama (Local Free Engine)",
            "default_base_url": "http://127.0.0.1:11434",
            "is_local": True,
            "is_free_local": True,
            "requires_api_key": False,
            "notes": "Primary recommended local model runtime. Free, offline after model download.",
        },
        {
            "provider_type": "lmstudio",
            "label": "LM Studio (Local Server)",
            "default_base_url": "http://127.0.0.1:1234/v1",
            "is_local": True,
            "is_free_local": True,
            "requires_api_key": False,
            "notes": "Local GUI & OpenAI-compatible GGUF/MLX server.",
        },
        {
            "provider_type": "llamacpp",
            "label": "llama.cpp Server (Local)",
            "default_base_url": "http://127.0.0.1:8080/v1",
            "is_local": True,
            "is_free_local": True,
            "requires_api_key": False,
            "notes": "Lightweight local C++ GGUF inference server.",
        },
        {
            "provider_type": "openai_compatible",
            "label": "OpenAI-Compatible Custom Endpoint",
            "default_base_url": "http://127.0.0.1:1234/v1",
            "is_local": False,
            "is_free_local": False,
            "requires_api_key": False,
            "notes": "vLLM, LocalAI, Jan, or custom compatible endpoints.",
        },
        {
            "provider_type": "groq",
            "label": "Groq (Optional Hosted Free-Tier Compatible)",
            "default_base_url": "https://api.groq.com/openai/v1",
            "is_local": False,
            "is_free_local": False,
            "requires_api_key": True,
            "notes": "Optional hosted API with user-supplied key; subject to provider rate limits and quotas.",
        },
        {
            "provider_type": "openrouter",
            "label": "OpenRouter (Optional Hosted)",
            "default_base_url": "https://openrouter.ai/api/v1",
            "is_local": False,
            "is_free_local": False,
            "requires_api_key": True,
            "notes": "Optional hosted router; subject to provider terms and free-model quotas.",
        },
        {
            "provider_type": "gemini",
            "label": "Google Gemini (Optional Hosted)",
            "default_base_url": "https://generativelanguage.googleapis.com/v1beta",
            "is_local": False,
            "is_free_local": False,
            "requires_api_key": True,
            "notes": "Optional hosted API; never mandatory or default.",
        },
        {
            "provider_type": "openai",
            "label": "OpenAI (Optional Paid Hosted)",
            "default_base_url": "https://api.openai.com/v1",
            "is_local": False,
            "is_free_local": False,
            "requires_api_key": True,
            "notes": "Optional external provider; never required.",
        },
        {
            "provider_type": "anthropic",
            "label": "Anthropic Claude (Optional Paid Hosted)",
            "default_base_url": "https://api.anthropic.com/v1",
            "is_local": False,
            "is_free_local": False,
            "requires_api_key": True,
            "notes": "Optional external provider; never required.",
        },
    ]
