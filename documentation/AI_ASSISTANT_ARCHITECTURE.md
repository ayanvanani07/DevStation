# DevStation — AI Assistant Architecture (Phase 21)

## 1. Design Principles

1. **Optional by Default:** DevStation does not require an AI provider or an active network connection. All Phases 1–15 modules operate identically if `AISettings.enabled` is set to `false` or zero providers are configured.
2. **Local-First & Privacy-Aware:** Local Ollama inference is treated as a first-class adapter (`is_local=True`). External API providers (`openai`, `anthropic`, `gemini`, `openai_compatible`) are cleanly isolated behind the `allow_external_providers` privacy gate.
3. **Zero Fabricated Capability Claims:** Models are only surfaced after a provider's live discovery endpoint returns them (`/api/v1/ai/providers/{id}/test` and `/api/v1/ai/models/available`). Token usage flags `tokens_estimated=True` whenever a provider does not supply usage counts directly.
4. **No Unrestricted Execution:** AI cannot invoke arbitrary shell commands or modify project files directly. Read-only inspection tools run within registered roots, while side-effect tools and proposed file edits queue an explicit `AIApprovalRequest` awaiting human review.

---

## 2. Backend Module Layout (`agent/src/ai/`)

```text
agent/src/ai/
├── __init__.py
├── schemas.py                 # Pydantic v2 request/response contracts
├── modes.py                   # 8 specialized modes + <untrusted_project_context> safety wrapper
├── context_service.py         # Bounded, secret-redacted project/workspace/log context builder
├── editing_service.py         # Unified diff previews + backup-first file edits on approval
├── tools_service.py           # Scoped tool registry + pending approval state machine
├── assistant_service.py       # Provider CRUD, DPAPI vault keys, sync/SSE streaming, cancellation, usage
└── providers/
    ├── base.py                # BaseAIProviderAdapter, ProviderChatRequest/Response, AIProviderAdapterError
    ├── ollama_adapter.py      # Local Ollama HTTP + NDJSON streaming (/api/tags, /api/chat)
    ├── openai_adapter.py      # OpenAI & OpenAI-compatible HTTP + SSE (/models, /chat/completions)
    ├── anthropic_adapter.py   # Anthropic Messages API + SSE (/v1/models, /v1/messages)
    ├── gemini_adapter.py      # Google Gemini REST API + SSE (/v1beta/models, streamGenerateContent)
    └── registry.py            # Adapter factory and supported provider metadata
```

- **Routes (`agent/src/routes/ai_routes.py`):** Mounted under `/api/v1/ai` in `agent/src/routes/__init__.py`.
- **Database Persistence (`agent/src/models/ai_assistant.py`, Alembic `0013_ai_assistant.py`):**
  - `ai_provider_configs` (`AIProviderConfig`)
  - `ai_settings` (`AISettings`, singleton row `id=1`)
  - `ai_conversations` (`AIConversation`)
  - `ai_messages` (`AIMessage`)
  - `ai_usage_records` (`AIUsageRecord`)
  - `ai_approval_requests` (`AIApprovalRequest`)
- **Authorization (`agent/src/security/scopes.py`):** Enforces granular Phase 14 pairing scopes (`ai.read`, `ai.chat`, `ai.execute`, `ai.manage`) for web clients.

---

## 3. Specialized Modes (`agent/src/ai/modes.py`)

| Mode ID | Purpose |
|---|---|
| `general` | General software engineering, architecture, and workflow guidance |
| `code` | Explain functions/components, algorithms, imports, and code patterns |
| `debug` | Structured root-cause diagnosis from stack traces, logs, and errors |
| `review` | Diff & source inspection for bugs, edge cases, and security risks |
| `docs` | Generate accurate technical Markdown grounded in verified project context |
| `testing` | Diagnose test failures and propose focused unit/integration test cases |
| `architecture` | Map module boundaries, backend/frontend contracts, and data models |
| `learning` | Step-by-step developer explanations and concise examples |

---

## 4. Frontend Workspace (`frontend/src/pages/Assistant/`)

- **Routes (`frontend/src/App.jsx`):**
  - `/assistant` & `/assistant/chat/:conversationId` → `AssistantWorkspacePage`
  - `/assistant/providers` → `ProvidersPage`
  - `/assistant/history` → `HistoryUsagePage`
  - `/assistant/settings` → `AssistantSettingsPage`
- **Service Client (`frontend/src/services/aiService.js`):** Connects to `/api/v1/ai/*` via Axios and `fetch` SSE (`POST /api/v1/ai/conversations/{id}/stream`) with `AbortController` + backend cancel support (`POST /api/v1/ai/conversations/{id}/cancel`).
- **Design System:** Styled with `Assistant.css` matching DevStation's monochrome palette without external UI bloat or simulated typing animations.
