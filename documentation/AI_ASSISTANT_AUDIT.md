# DevStation — AI Assistant Audit & Architecture Plan

**Date:** 2026-12-22  
**Target Version / Phase:** DevStation AI Assistant (Phase 21 / Optional Post-V1.0 Module)  
**Target Scope:** Optional, provider-independent, project-aware developer AI workspace (`/assistant`).

---

## 1. Repository Audit Findings

### 1.1 Existing Architecture & Modules
- **Core Stack:** Electron 41 (sandboxed BrowserWindow, `contextIsolation: true`, `nodeIntegration: false`) + React 19 (Vite 8, React Router 7, plain CSS monochrome tokens) + Python 3.13 FastAPI local agent (`http://127.0.0.1:8765`) + SQLite / SQLAlchemy 2.1 + Alembic (`0001`–`0012`).
- **Completed DevStation Capabilities Reused by AI Assistant:**
  - **Projects & Workspaces (`Project`, `ProjectTechnology`, `Workspace`):** Registered project roots, read-only technology detection, safe structure browsing (`validate_project_directory`, `resolve_safe_subpath`).
  - **Credential Vault (`src/utils/secret_vault.py`):** Windows DPAPI (`CryptProtectData` / `CryptUnprotectData`) backing `ApiSecret` (`vault:<uuid>`) plus key/URL secret redaction (`redact_text`, `is_sensitive_key`).
  - **Git (`git_service.py`):** Working tree status, porcelain changes, unified diffs, commit logs, and branches.
  - **Terminal & Local Servers (`terminal_service.py`, `pty_session.py`, `server_lifecycle.py`, `log_service.py`):** Session list, bounded output buffer, server status, and rotating disk server logs.
  - **Testing & Quality (`quality.py` models/routes):** Real test execution records, failure summaries, and lint/coverage outputs.
  - **API Workbench, Databases, Documentation, Automation & Security (`scopes.py`):** Saved API collections, DB connection metadata, project Markdown/OpenAPI docs, saved workflows, and least-privilege pairing scope checks.
- **Phase 16 / 17 & Existing AI Audit Check:**
  - No Phase 16 plugin subsystem or Phase 17 integration framework exists in this repository (`agent/src/models` covers Phases 1–14 + Phase 4).
  - No AI provider backend, models, or assistant routes currently exist. Only a Planned sidebar entry (`{ id: 'assistant', path: '/assistant', implemented: false }`) exists in `frontend/src/routes/navigation.js`.

---

## 2. Requirements & Design Decisions

### 2.1 Provider-Independent Adapters
- Single abstract `BaseAIProviderAdapter` interface using `httpx.AsyncClient` for non-blocking calls and streaming:
  - **Ollama** (`ollama`): Local inference via `GET /api/tags` and `POST /api/chat` (NDJSON streaming). Never pulls models automatically or claims unreturned models exist.
  - **OpenAI & OpenAI-Compatible** (`openai`, `openai_compatible`): `GET /models`, `POST /chat/completions` (SSE `data:` chunks).
  - **Anthropic** (`anthropic`): `POST /messages` + `GET /models` via `x-api-key` + `anthropic-version` headers with SSE parsing.
  - **Google Gemini** (`gemini`): `GET /models` and `:generateContent` / `:streamGenerateContent?alt=sse` via `x-goog-api-key` header (not query URL params).
- API keys stored strictly via `secret_vault.store_secret()` (`vault:...`) and never returned in API responses or logs.

### 2.2 Project Context & Data Privacy
- Explicit opt-in per conversation for project, workspace, specific file paths, Git diffs, terminal output, server logs, test runs, and docs.
- Blocks `.env`, `.env.*` secrets (allowing `.env.example`), private keys, certificates, SQLite databases, binary files, `node_modules`, `.git`, `venv`, `dist`, and `build`.
- Redacts detected secret patterns prior to preview or outbound transmission.
- Global `AISettings.allow_external_providers` lets users restrict AI traffic strictly to local Ollama / local endpoints.
- Users can disable AI completely (`AISettings.enabled = false`) with zero effect on core DevStation tools.

### 2.3 Controlled Tool Execution & Assisted Editing
- Read-only DevStation tools (`projects.list`, `projects.read_file`, `projects.search`, `git.status`, `git.diff`, `git.log`, `servers.list`, `servers.logs`, `testing.list_runs`, `docs.list`, `automation.list`) run strictly within validated inputs and project boundaries.
- Side-effect operations (`file.edit`, `terminal.execute`, `server.start`, `server.stop`) create `AIApprovalRequest` entries (`pending`) with full parameter & unified diff previews and run **only after explicit user approval**.
- Approved file edits create a recovery snapshot under `%USERPROFILE%\.devstation\ai-backups\` before updating files inside registered project roots.
- Prompt injection mitigation wraps project/log/tool content in explicit `<untrusted_project_context>` boundaries and enforces backend permission checks regardless of model output.

---

## 3. Database Schema Changes (Migration `0013`)

Added via `agent/src/models/ai_assistant.py` & `agent/alembic/versions/0013_ai_assistant.py`:
- `ai_provider_configs` — Registered AI providers, DPAPI `secret_ref`, cached discovered models, defaults, connection state.
- `ai_settings` — Global AI toggle, local-only privacy guard, secret redaction, limits, and generation defaults.
- `ai_conversations` — Conversation metadata, assistant specialization mode, context scope, and explicit project/context configuration.
- `ai_messages` — Message thread, role, status (`completed`, `streaming`, `canceled`, `error`), actual token counts, context transparency manifest, proposed edits, and tool calls.
- `ai_usage_records` — Provider/model token counts, estimated flag, optional reliable cost, latency, and outcome history.
- `ai_approval_requests` — Pending/approved/rejected side-effect tool actions and assisted file edit diffs.
