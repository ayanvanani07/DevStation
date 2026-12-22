# DevStation — AI Assistant Test Report (Phase 21)

## 1. Test Execution Summary

| Suite | Scope | Command | Result |
|---|---|---|---|
| **Backend Targeted Suite** | AI Assistant (`test_ai_assistant.py`), V1 Integration (`test_v1_integration.py`), Monitoring (`test_monitoring.py`) | `D:\DevStation\agent\venv\Scripts\python.exe -m pytest d:\DevStation\agent\tests\test_ai_assistant.py d:\DevStation\agent\tests\test_v1_integration.py d:\DevStation\agent\tests\test_monitoring.py -v` | **17 passed** (`0 failed`) in 20.88s |
| **Backend Full Suite** | All modules in `agent/tests/` (81 tests total) | `D:\DevStation\agent\venv\Scripts\python.exe -m pytest d:\DevStation\agent\tests -q` | **80 passed, 1 failed** in 123.23s (`test_git.py::test_remotes_fetch_push_pull_conflicts_tags_and_unregister` returned `400` on bare-repo push — pre-existing/unrelated to AI Assistant) |
| **Frontend Full Suite** | All 17 Vitest files including `Assistant.test.jsx` (4 tests) and `App.test.jsx` (5 tests) | `Push-Location D:\DevStation\frontend; npm test; Pop-Location` | **17 files / 64 tests passed** (`0 failed`) in 11.61s |
| **Frontend Lint & Build** | ESLint + Vite production bundle | `npm run lint` & `npm run build` | **0 ESLint errors, 0 warnings**; production bundle built cleanly in 916ms |

---

## 2. Backend AI Assistant Coverage (`agent/tests/test_ai_assistant.py`)

All external HTTP calls to Ollama / OpenAI adapters were isolated via deterministic monkeypatched `BaseAIProviderAdapter` mocks (no paid cloud keys required):

1. `test_ai_optional_when_disabled_core_works` — Verifies disabling `AISettings.enabled=False` blocks chat completion (`503`) cleanly while core `/api/v1/projects` continues working normally and all 8 modes load (`200`).
2. `test_provider_registration_dpapi_and_model_discovery` — Verifies API keys are stored encrypted via DPAPI (`secret_vault.py`), raw keys and `secret_ref` never appear in API JSON responses, successful test calls discover provider models (`gpt-4o-mini`), and unreachable Ollama adapters report honest connection failures (`connected: false`, `models_discovered: []`) without inventing models.
3. `test_local_only_privacy_and_context_redaction` — Verifies `allow_external_providers=False` rejects external OpenAI calls (`403`) while allowing local Ollama (`200`), and `/api/v1/ai/context/preview` excludes `.env`, blocks `../outside.txt` traversal, redacts AWS `AKIA...` and `sk-...` tokens with `[REDACTED_SECRET]`, and wraps prompt context inside `<untrusted_project_context>`.
4. `test_streaming_chat_export_and_usage_limit_warning` — Verifies SSE `/stream` emits `meta`/`delta`/`done` JSON data frames, persists completed user + assistant messages, exports clean Markdown (`/export`), records `AIUsageRecord` totals, and triggers `monthly_token_limit` warnings (`"Monthly token threshold reached (42 / 20)."`).
5. `test_controlled_tools_approval_edit_backup_and_prompt_injection_guard` — Verifies read-only `projects.read_file` runs directly, blocks `.env` reads/edits and `../` traversal (`403`), keeps proposed file edits (`POST /api/v1/ai/edits/propose`) unapplied until `POST /api/v1/ai/approvals/{id}/approve`, writes a `.bak` backup file before modifying disk content, and handles `reject` on gated tools (`servers.start`).
6. `test_ai_scope_policies` — Verifies Phase 14 pairing scopes: `ai.read`, `ai.manage` (providers/approvals), `ai.chat` (messages), and `ai.execute` (tools & edit proposals).

---

## 3. Frontend AI Assistant Coverage (`frontend/src/test/Assistant.test.jsx`)

Using `vi.mock('../services/aiService')` and `@testing-library/react`:

1. Renders `AssistantWorkspacePage` when AI is disabled without breaking navigation.
2. Renders pending approval diff cards, triggers `approveAIAction`, and submits chat prompts via `sendAIMessage`.
3. Registers and tests a local Ollama provider on `ProvidersPage`.
4. Renders usage summary + monthly threshold warning banner on `HistoryUsagePage` and saves privacy toggles on `AssistantSettingsPage`.
