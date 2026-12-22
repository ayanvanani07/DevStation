# DevStation — Free AI Provider & Fallback Guide

DevStation enforces a **Zero-Mandatory-Paid-API Policy**:
- No paid API key (OpenAI, Anthropic, etc.) is required to install, launch, or operate DevStation or Universal AI.
- Local runtimes (`ollama`, `lmstudio`, `llamacpp`) are zero-cost and prioritized automatically over hosted endpoints.

---

## Supported Provider Classes

| Adapter | Local / Free Classification | Default Base URL | API Key Needed | Notes |
|---|---|---|---|---|
| `ollama` | Local Free Engine | `http://127.0.0.1:11434` | No | Offline capable after pull |
| `lmstudio` | Local Free Server | `http://127.0.0.1:1234/v1` | No | OpenAI-compatible local GGUF server |
| `llamacpp` | Local Free Server | `http://127.0.0.1:8080/v1` | No | Lightweight native C++ GGUF server |
| `openai_compatible` | Custom Compatible | `http://127.0.0.1:1234/v1` | Optional | vLLM, LocalAI, Jan, etc. |
| `groq` | Optional Hosted | `https://api.groq.com/openai/v1` | User key | Subject to Groq free-tier rate limits & quotas |
| `openrouter` | Optional Hosted | `https://openrouter.ai/api/v1` | User key | Subject to OpenRouter terms & free-model quotas |
| `gemini` | Optional Hosted | `https://generativelanguage.googleapis.com/v1beta` | User key | Optional; rate limits apply per tier |
| `openai` / `anthropic` | Optional Paid Hosted | Provider default | User key | Never required or defaulted |

> **Honest Free-Tier Notice:** DevStation never describes hosted providers as permanently free. Any hosted API remains subject to the provider's current free-tier quotas and rate limits, and is disabled completely when `offline_mode=True` or `allow_external_providers=False`.

---

## Local-First Fallback Ordering

When `fallback_enabled=True` in AI Settings (`resolve_execution_provider_candidates`):
1. Preferred / default local Ollama provider (`is_local=True`)
2. Local LM Studio (`lmstudio`)
3. Local `llama.cpp` server (`llamacpp`)
4. Other enabled local endpoints
5. User-configured `is_free_tier=True` external provider (ONLY when `offline_mode=False` and `allow_external_providers=True`)
6. Clear diagnostic error if none are configured — **never silently escalates into a paid API**.
