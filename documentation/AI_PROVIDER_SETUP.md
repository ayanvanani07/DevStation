# DevStation — AI Provider Setup Guide

DevStation supports local and external AI providers through a unified adapter interface in `agent/src/ai/providers/`.

## Supported Provider Adapters

| Provider Type | Default Base URL | API Key Required | Location |
|---|---|---|---|
| `ollama` | `http://127.0.0.1:11434` | Optional (typically empty) | Local (`is_local=True`) |
| `openai` | `https://api.openai.com/v1` | Yes | External (`is_local=False`) |
| `anthropic` | `https://api.anthropic.com/v1` | Yes | External (`is_local=False`) |
| `gemini` | `https://generativelanguage.googleapis.com/v1beta` | Yes | External (`is_local=False`) |
| `openai_compatible` | `http://127.0.0.1:1234/v1` | Optional | Depends on URL (`is_local` true for `127.0.0.1`/`localhost`) |

> **Important:** DevStation never ships hardcoded API keys and never claims models exist until `Test & Discover Models` (`POST /api/v1/ai/providers/{id}/test`) queries the configured provider cleanly.

---

## Setting Up Local Inference (Ollama)

1. Install and start Ollama locally so `http://127.0.0.1:11434` is reachable (e.g., `ollama pull llama3.2` or `qwen2.5-coder`).
2. Open **AI Assistant → Providers & Models** (`/assistant/providers`).
3. Fill out **Register AI Provider**:
   - **Display Name:** e.g. `Local Ollama`
   - **Provider Adapter:** `Ollama (Local)`
   - **Base URL:** `http://127.0.0.1:11434`
   - Leave API Key blank.
4. Click **Add Provider**, then click **Test & Discover Models**.
5. Discovered models are saved on the provider record and become selectable inside the AI Assistant workspace.

---

## Setting Up External Providers (OpenAI / Anthropic / Gemini)

1. Navigate to `/assistant/providers`.
2. Select `OpenAI`, `Anthropic Claude`, `Google Gemini`, or `OpenAI-Compatible`.
3. Paste your API key into the **API Key** field:
   - Keys are immediately encrypted via Windows DPAPI (`src/utils/secret_vault.py`, `store_secret`) and referenced only by `secret_ref` in SQLite.
   - Raw API keys are **never returned** in `/api/v1/ai/providers` responses or rendered in error banners.
4. Click **Test & Discover Models**.
5. Enable **Allow External Providers** in `/assistant/settings` if local-only privacy mode is currently active (`allow_external_providers` is guarded explicitly by user policy).
