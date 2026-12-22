# DevStation — System Architecture

---

## 1. Layered Architecture

DevStation strictly separates responsibilities across four layers:

```text
+-------------------------------------------------------------------+
| Electron Desktop Shell (desktop/main & desktop/preload)           |
|  - Single-instance lock, BrowserWindow, sandboxed preload         |
|  - Strict IPC allowlist (devstation:*)                            |
|  - Managed FastAPI child process lifecycle (no duplicates)        |
+-------------------------------+-----------------------------------+
                                | contextBridge (window.devstationDesktop)
+-------------------------------v-----------------------------------+
| React Frontend (frontend/src)                                     |
|  - HashRouter navigation, monochrome CSS design system            |
|  - Centralized Axios API client -> http://127.0.0.1:8765/api/v1   |
|  - Live health polling, loading/error states, retry actions       |
+-------------------------------+-----------------------------------+
                                | HTTP (/api/v1) & WebSocket (/ws/v1)
+-------------------------------v-----------------------------------+
| FastAPI Local Agent (agent/)                                      |
|  - Routes (thin HTTP/WS adapters) -> Services (business logic)    |
|  - Pydantic v2 schemas, structured logging with token redaction   |
|  - SQLAlchemy 2.x + SQLite (%USERPROFILE%\.devstation\devstation.db) |
+-------------------------------------------------------------------+
```

---

## 2. Desktop Layer (`desktop/`)

- **`desktop/main/index.js`**: Application bootstrap, single-instance lock, unhandled error logging, startup of `AgentManager`, clean shutdown on `before-quit`.
- **`scripts/launch-electron.js`**: Wrapper invoked by `npm run dev:desktop` that clears `ELECTRON_RUN_AS_NODE` from inherited IDE terminal environments before spawning `electron`.
- **`desktop/main/window.js`**: Creates `BrowserWindow` with `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, navigation allowlisting, and popup denial. Loads `http://127.0.0.1:5173` in development and `frontend/dist/index.html` in production.
- **`desktop/main/agentManager.js`**: Probes `http://127.0.0.1:8765/api/v1/health` before spawning `agent/venv/Scripts/python.exe -m uvicorn main:app` so externally started agents are reused rather than duplicated. Uses `taskkill /pid <pid> /T /F` on Windows during shutdown for desktop-owned agent processes.
- **`desktop/preload/index.js`**: Exposes only `window.devstationDesktop` (`isDesktop`, `getAppInfo`, `getAgentStatus`, `restartAgent`, `selectDirectory`, `selectFiles`, `openExternalUrl`).
- **`desktop/main/ipc/index.js`**: Handles allowlisted `devstation:*` channels including native directory/file pickers (`devstation:dialog:select-directory`, `devstation:dialog:select-files`) and HTTPS-only external documentation links (`devstation:shell:open-external`).

---

## 3. Frontend Layer (`frontend/`)

- **Router**: Uses `HashRouter` in `App.jsx` so production `file://` builds inside Electron resolve routes reliably without server-side URL rewriting; exports `DevStationRoutes` for isolated `MemoryRouter` testing.
- **API Client**: `frontend/src/services/apiClient.js` standardizes timeouts and error messages; `useAgentStatus` coordinates initial fetch, loading/error states, manual retry, and Electron desktop metadata.
- **Styles**: Plain CSS tokens (`src/styles/tokens.css`) and paired component stylesheets.

---

## 4. Backend Agent Layer (`agent/`)

- **`agent/config.py`**: `pydantic-settings` configuration with `DEVSTATION_*` prefix, loopback binding (`127.0.0.1:8765`), and user-profile data path resolution.
- **`agent/database/`**: Declarative base (`TimestampMixin`), engine configuration (`PRAGMA foreign_keys=ON`, `PRAGMA journal_mode=WAL`), Alembic migration runner (`alembic/` revisions `0001` and `0002`), session dependency (`get_db`), and health probe (`check_database_health`).
- **`agent/src/core/`**: Rotating file logger with sensitive credential redaction, thread-safe WebSocket pub/sub event hub (`ws_events.py`), and centralized JSON exception handlers.
- **`agent/src/automation/`**: Modular workflow orchestration engine (`engine.py`, `executor.py`, `validator.py`, `scheduler.py`, `approvals.py`, `variables.py`, `registry.py`, `events.py`, and allowlisted step action adapters under `actions/`) integrated into FastAPI lifespan (`WorkflowScheduler`).
- **`agent/src/routes/` & `agent/src/services/`**: Thin HTTP/WS routes delegating to `health_service`, `project_service`, `discovery_service`, `git_service`, `system_actions`, `workspace_service`, `environment_service`, `api_request_service`, `api_collection_service`, `api_environment_service`, `api_history_service`, `api_test_service`, `api_import_export_service`, `database_connection_service`, `database_explorer_service`, `database_query_service`, `database_history_service`, `saved_query_service`, `hosting_connection_service`, `hosting_project_service`, `deployment_service`, `docker_environment_service`, `docker_container_service`, `docker_stats_service`, `docker_image_service`, `docker_volume_service`, `docker_network_service`, `docker_compose_service`, `quality_detection_service`, `test_runner_service`, `test_result_parser_service`, `coverage_service`, `lint_service`, `formatter_service`, `type_check_service`, `quality_profile_service`, `documentation_discovery_service`, `documentation_file_service`, `markdown_service`, `documentation_generator_service`, `openapi_documentation_service`, `snippet_service`, `documentation_search_service`, `configuration_inspection_service`, and `automation_service`.
- **`agent/src/integrations/documentation/` & `agent/src/integrations/openapi/`**: Sanitized GFM Markdown renderer (`markdown_renderer`) blocking scripts/unsafe links/external remote images by default, plus OpenAPI 3.x spec validator & API Workbench prefill extractor (`spec_inspector`).
- **`agent/src/integrations/quality/`**: Ecosystem quality detectors (`javascript`, `python`, `php`, `java`, `go`, `rust`, `registry`), DevStation-owned subprocess manager (`process_manager`) streaming live `/ws/v1/events`, and structured report/coverage/lint/typecheck parsers (`parsers`).
- **`agent/src/integrations/docker/`**: Argument-array Docker Engine & Docker Compose CLI integration (`client`, `base`, `environment`, `container_adapter`, `image_adapter`, `volume_adapter`, `network_adapter`, `compose_adapter`) supporting Windows named pipes, Compose discovery in registered projects, container exec/logs/stats, and sensitive environment redaction.
- **`agent/src/integrations/hosting/`**: HTTPS hosting adapters (`vercel_adapter`, `netlify_adapter`, `github_pages_adapter`, `registry`, `base`) normalizing deployment states, capabilities, and rate-limit/auth errors.
- **`agent/src/integrations/databases/`**: Engine adapters (`sqlite_adapter`, `postgresql_adapter`, `mysql_adapter`, `registry`, `base`) enforcing single-statement guards, SQLite path validation, timeouts, cancellation, and engine read-only protection.
- **`agent/src/integrations/environment/`**: Modular tool detector registry (`BaseToolDetector`, `DetectorRegistry`, Python, Node, Java, Git, Docker, database, editor, and generic runtime detectors).
- **`agent/src/integrations/git/`**: Machine-readable Git CLI integration (`git_runner`, `repository_detector`, `status_parser`, `diff_parser`, `git_errors`).
- **`agent/src/integrations/http/`**: Controlled HTTPX execution client (`http_client`), URL/SSRF/DNS-rebinding/TLS validator (`request_validator`), variable scope resolver (`variable_resolver`), and bounded response parser (`response_parser`).
- **`agent/src/utils/secret_vault.py`**: Windows DPAPI encryption/decryption and URL/header/body credential redaction utilities.
- **`agent/src/utils/path_security.py`**: Project directory validation, path traversal prevention, and sensitive file filtering.
