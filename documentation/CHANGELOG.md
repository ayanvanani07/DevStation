# Changelog

## [0.1.0] - 2026-12-22 — Phase 1: Foundation and Application Shell

### Added
- **Repository Hygiene:** Added root `.gitignore`, `README.md`, `shared/schemas/agent-contract.json`, and removed stray empty setup folders (`--`, `--template`, `create`, `react`, `testsnpm`, `vite@latest`).
- **Backend Agent (`agent/`):**
  - FastAPI application (`main.py`), `pydantic-settings` config (`config.py`), structured logging with token redaction, and centralized exception handling.
  - `/api/v1/health`, `/api/v1/version`, `/`, and `/ws/v1/events` WebSocket handshake.
  - SQLAlchemy 2.x + SQLite foundation (`database/`) storing data in `%USERPROFILE%\.devstation\devstation.db` with `AppSetting` and `AgentSession` models.
  - Pytest suite (`agent/tests/`) covering endpoints, WebSocket, and SQLite initialization.
- **Desktop Shell (`desktop/` & `scripts/`):**
  - Electron main entrypoint, hardened `BrowserWindow` (`contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`), strict IPC allowlist, and `AgentManager` lifecycle handler.
  - Preload bridge exposing `window.devstationDesktop`.
  - `scripts/launch-electron.js` launcher clearing `ELECTRON_RUN_AS_NODE` for reliable startup from IDE integrated terminals.
- **Frontend (`frontend/`):**
  - Dark monochrome CSS design system (`styles/tokens.css`, `styles/global.css`), reusable UI primitives (`Card`, `Button`, `Badge`, `StatusIndicator`), collapsible `Sidebar`, `Header`, and `AppShell`.
  - Centralized Axios API client (`services/apiClient.js`, `services/agentService.js`) and `useAgentStatus` hook with live health, loading, error, and retry states.
  - Vitest + React Testing Library test suite (`frontend/src/test/`).
- **Documentation (`documentation/`):** Complete Phase 1 documentation suite (`PROJECT_AUDIT.md`, `PROJECT_SPECIFICATION.md`, `PROJECT_ARCHITECTURE.md`, `DATABASE_DESIGN.md`, `API_DOCUMENTATION.md`, `SECURITY_GUIDELINES.md`, `UI_UX_GUIDELINES.md`, `DEVELOPMENT_ROADMAP.md`, `TESTING_STRATEGY.md`, `CHANGELOG.md`).
