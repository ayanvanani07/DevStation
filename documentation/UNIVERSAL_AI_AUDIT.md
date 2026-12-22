# DevStation — Universal AI Audit (Phase 21 Extension)

## 1. Repository & Capability Audit

### Completed & Verified Modules Available for Reuse
- **Desktop & IPC (`desktop/main/ipc/index.js`):** Electron 45 shell enforcing `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, native directory/file pickers, and desktop-to-agent auth token handoff.
- **Core Agent & Persistence (`agent/main.py`, `agent/database/connection.py`):** FastAPI local loopback agent (`127.0.0.1:8765`), SQLite + Alembic at revision `0013` (`C:\Users\ayen_\.devstation\devstation.db`), Windows DPAPI secret vault (`src/utils/secret_vault.py`), and path traversal guard (`src/utils/path_security.py`).
- **Phases 2–13 Existing Services:**
  - `project_service`, `workspace_service`, `discovery_service` (Phase 2)
  - `environment_service` (Phase 3)
  - `terminal_service`, `pty_session_registry`, `server_lifecycle`, `server_log_manager`, `server_group_service`, `port_service` (Phase 4)
  - `git_service` (Phase 5)
  - `api_collection_service`, `api_request_service` (Phase 6)
  - `database_connection_service`, `database_explorer_service`, `database_query_service` (Phase 7)
  - `hosting_connection_service`, `hosting_project_service`, `deployment_service` (Phase 8)
  - `docker_*` services (Phase 9)
  - `quality_detection_service`, `test_runner_service`, `lint_service`, `coverage_service` (Phase 10)
  - `documentation_*` & `snippet_service` (Phase 11)
  - `automation_service` (Phase 12)
  - `monitoring_service`, `system_metrics`, `event_registry`, `/ws/v1/events` (Phase 13)
- **Phase 14 Web Pairing & Scopes (`src/security/scopes.py`):** HS256 JWT auth, HTTP-only refresh cookies, and implemented scopes (`ai.read`, `ai.chat`, `ai.execute`, `ai.manage`).
- **Phase 21 Baseline AI Assistant (`agent/src/ai/`, `frontend/src/pages/Assistant/`):** Implemented provider adapters (`ollama`, `openai`, `openai_compatible`, `anthropic`, `gemini`), DPAPI key vault, SSE chat streaming/cancellation, bounded context preview with secret redaction, 8 modes, and initial approval requests.

### Planned / Unimplemented Modules (Explicitly Not Present Yet)
- **Phase 16 Plugin Framework:** Not implemented in the repository. Universal AI registers MCP servers and desktop software integrations cleanly inside `agent/src/ai/` without claiming Phase 16 plugins exist.
- **Phase 17 External Integration Hub:** Not implemented in the repository.

---

## 2. Host Hardware & Runtime Environment Observed

Verified via live read-only Windows 11 probes:
- **GPU:** `NVIDIA GeForce RTX 2050`, `4096 MiB` total VRAM (`3703 MiB` free at probe time), driver `617.71`.
- **Developer Tools on PATH:** `git.exe`, `node.exe`, `python.exe` (`3.13.13`).
- **Local Browsers Detected:** Google Chrome (`C:\Program Files\Google\Chrome\Application\chrome.exe`) and Microsoft Edge (`C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`).
- **Local AI Engines:** `ollama` is not currently installed on PATH in this environment; `playwright` and `pynvml` are not installed in `agent/venv`.

**Hardware Design Consequence:** With 4 GB VRAM (`RTX 2050`), large >=7B models cannot be assumed to fit completely in VRAM. Hardware profiling must query `nvidia-smi` + `psutil` conservatively, warn on RAM/VRAM pressure, support CPU/partial-GPU offloading options, and prioritize 1.5B–3B quantized models.

---

## 3. Gaps Identified Between Baseline AI Assistant & Universal AI

| Area | Missing Capability to Implement |
|---|---|
| **Zero-Paid-Default & Local Engines** | Native `lmstudio` & `llamacpp` adapters, `local_engine_manager.py` process/port probing, Ollama `ps`/load/unload/explicit-pull controls, hardware detection & conservative recommendations, and local-first non-paid fallback ordering. |
| **Autonomous Agent Orchestrator** | Structured 10-step lifecycle (`Understand -> Classify -> Gather Context -> Plan -> Validate -> Approve -> Execute -> Observe -> Verify -> Report`) persisted in `AITask` / `AITaskStep`, small-model JSON action protocol, bounded retries/steps, Ask/Assist/Agent/Observe execution modes, and Beginner/Intermediate/Advanced explanation levels. |
| **Expanded Universal Tool Registry** | Full Risk Level 0–3 classification, per-tool `AIToolPermission` toggles (with immutable Level 3 confirmation), immutable `AIToolExecution` audit trail, filesystem create/rename/mkdir/delete tools, terminal/server/port/Git/DB/API/test/automation bindings. |
| **Website & Browser Automation** | Real Chrome/Edge DevTools Protocol (CDP) headless/controlled browser service (`websockets` + `httpx`, no heavy external runtime required) with `AIBrowserPermission` domain allowlists, page inspect/text/click/fill/screenshot/console & network error capture, and strict auth/payment/cookie boundaries. |
| **Software Control & MCP** | `AIApplicationIntegrationService` reusing OS CLI/connectors (VS Code, Git, Docker Desktop, Windows Terminal, DBs, Browsers) and `AIMCPService` for stdio/HTTP MCP server discovery, schema validation, untrusted-output isolation, and permission gating. |
| **Local Project Retrieval & User Memory** | `ai_project_chunks` SQLite FTS5 / keyword index respecting `.gitignore` & secret exclusions (no paid embeddings), plus user-controlled `AIMemory` CRUD rejecting embedded credentials. |
| **Unified Frontend Workspace** | Expand `/assistant/*` routes to include `/assistant/tasks`, `/assistant/models`, `/assistant/tools`, and `/assistant/permissions` cleanly in DevStation monochrome CSS. |

---

## 4. Database & API Architecture Additions (Migration `0014`)

- **New Tables:** `ai_models`, `ai_tasks`, `ai_task_steps`, `ai_tool_permissions`, `ai_tool_executions`, `ai_memories`, `ai_browser_permissions`, `ai_integrations`, `ai_project_chunks` (+ FTS5 virtual table or indexed chunk search fallback).
- **Extended Columns:** `ai_provider_configs` (`is_free_tier`, `priority_order`, `rate_limit_rpm`, `capabilities_json`) and `ai_settings` (`default_execution_mode`, `explanation_level`, `offline_mode`, `fallback_enabled`).

---

## 5. Staged Implementation Sequence

1. **DB Migration `0014` & Models** (`ai_assistant.py`, `0014_universal_ai.py`, `config.py`, `connection.py`)
2. **Local Engine Manager, LM Studio / llama.cpp Adapters & Hardware Recommender**
3. **Expanded Universal Tool Registry & Level 0–3 Permission / Audit Engine**
4. **Local Project Chunk Retrieval (FTS/SQLite) & User-Controlled Memory Service**
5. **Real Browser Automation Service (Chrome/Edge CDP + Domain Allowlist)**
6. **Software Integrations & MCP Client Service**
7. **Universal AI Orchestrator (`AITask` / `AITaskStep` 10-Stage Lifecycle)**
8. **FastAPI `/api/v1/ai/*` Endpoints & WebSocket Progress Events**
9. **Frontend `/assistant*` Workspace Pages, Routes & Monochrome UI**
10. **Comprehensive Mocked Backend + Frontend Test Suites, Verification & Documentation Suite**
