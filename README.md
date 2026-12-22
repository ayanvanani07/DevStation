# DevStation

**Version:** 1.0.0-rc.1 (Phases 1–15 & Phase 21 Optional AI Assistant Implemented)  
**Platform:** Windows 11 (initial target)  
**Architecture:** Electron + React (Vite) + Python (FastAPI) + SQLite

DevStation is a local-first, modular personal developer command center that unifies projects, workspaces, runtimes, servers, Git, APIs, databases, Docker, monitoring, and automation into a single desktop workspace.

---

## Current Phase Status

DevStation currently includes **Phases 1–15**:
- **Phase 1 — Foundation:** Electron desktop shell with strict sandbox/preload isolation, FastAPI loopback agent (`http://127.0.0.1:8765`), SQLite runtime persistence in `%USERPROFILE%\.devstation\devstation.db`, and monochrome React shell
- **Phase 2 — Projects & Workspaces:** Read-only project technology scanner, safe path browsing, and multi-workspace grouping
- **Phase 3 — Environment Manager:** Runtime/SDK diagnostics for Python, Node.js, Git, Docker, editors, build tools, and databases
- **Phase 4 — Terminal Workspace & Local Server Management:** Multi-session interactive ConPTY (`pywinpty`) + `@xterm/xterm` terminal tabs & split panes across CMD, PowerShell, PowerShell 7, Git Bash, and WSL; terminal profiles, tech-aware presets, and secret-redacted command history; read-only local server auto-discovery, argument-array server lifecycle, dependency-ordered Server Groups, rotating `2 MB` x 3 disk logs & SSE streaming, HTTP/HTTPS/TCP health checks with alerts, listening port & conflict diagnostics, and DevStation-owned process stop controls
- **Phase 5 — Git Management:** Local Git CLI working tree, staging, unified diff viewer, commits, branches, remotes, fetch/pull/push, and tags
- **Phase 6 — API Workbench:** HTTP client (`GET`/`POST`/`PUT`/`PATCH`/`DELETE`/`HEAD`/`OPTIONS`), DPAPI secret vault, environment scopes, assertions, redacted history, and Postman/OpenAPI import-export
- **Phase 7 — Database Management:** SQLite, PostgreSQL (`psycopg`), and MySQL (`pymysql`) connections, schema/table explorer, line-numbered SQL editor, paginated/exportable results grid, query history, saved queries, read-only enforcement, and destructive SQL confirmations
- **Phase 8 — Hosting & Deployment:** Vercel, Netlify, and GitHub Pages integrations, DPAPI-encrypted API tokens, remote project import/sync, normalized deployment status & history, deployment confirmation workflows, build logs, capability-gated cancellation, and remote environment variable management
- **Phase 9 — Docker & DevOps:** Controlled Docker Engine & Docker Compose CLI integration with live CLI/daemon diagnostics, context switching, container lifecycle/stats/logs/exec (`sh`, `ash`, `bash`, `pwsh`), image pull/inspect/remove, volume & network creation/removal with data-loss confirmation, and Compose discovery/execution across registered projects
- **Phase 10 — Testing & Code Quality:** Project-specific tool detection across Python, JS/TS, PHP, Java, Go, and Rust, live/cancelable test execution with structured JUnit XML / Vitest JSON / Jest JSON parsing, bounded log retention & secret redaction, Coverage.py/Cobertura/LCOV inspection, static lint & type-check analysis, confirmation-gated formatting, transparent `Healthy`/`Needs Attention`/`Failing`/`Not Checked` health calculation, and reusable quality profiles
- **Phase 11 — Documentation & Developer Utilities:** Project documentation explorer (ignoring dependencies and secrets), sanitized GFM Markdown editor/preview with unsaved-change and overwrite confirmation, offline template documentation generator, OpenAPI 3.x viewer integrated with Phase 6 API Workbench, persistent Code Snippet Manager, read-only config/environment inspector, cross-project documentation search, and local JSON/YAML/Encoding/Text/Hash/JWT/Regex/UUID/Timestamp/Cron/Color utilities
- **Phase 12 — Workflow Automation:** Visual workflow builder, reusable starter templates, non-executing dry-run previews, scoped approval gates (`Waiting for Approval`), DPAPI-backed secret variables, sequential execution across Phases 3/5/6/8/9/10, cron/interval/one-time agent scheduler with skip-missed-runs policy, internal event triggers, execution timeline/logs, retry & cancellation
- **Phase 13 — Monitoring & Activity:** Centralized host system monitoring (`psutil` CPU per-core, RAM/Swap, drives, network speeds, OS uptime), safe DevStation-owned process inspector, honest Phase 4-aware local server monitor, Docker infrastructure monitor, DevStation self-health checks, unified cross-module activity timeline with secret redaction, deduplicated alerts with verified resolution, configurable retention policies, and `/ws/v1/events` live streaming
- **Phase 14 — Web Pairing & Production Readiness:** Cryptographic browser-to-desktop pairing with desktop approval & least-privilege capability scopes, short-lived HS256 JWTs + HTTP-only rotated refresh cookies + CSRF protection, instant device/WebSocket revocation, Electron CSP hardening, PyInstaller standalone Windows agent binary (`devstation-agent.exe`), NSIS Windows installer (`npm run dist:win`), SQLite online backup/integrity/restore, and live diagnostics
- **Phase 15 — V1.0 Release Audit & Stabilization (`1.0.0-rc.1`):** Repository-wide defect triage & fixes (Card header action props, zero-scope pairing grant handling, 10 MB ingress cap, Pydantic validation serializer, cross-module integration suite, dependency/license notices, and signed-off checksummed Windows installer build)
- **Phase 21 — Universal AI (`/assistant*`):** Free, local-first autonomous developer & software control assistant prioritizing Ollama, LM Studio, and `llama.cpp` over optional hosted APIs, with real CPU/RAM/GPU hardware sizing, Windows DPAPI encrypted vault, 10-stage task orchestrator (`Ask`/`Observe`/`Assist`/`Agent`), Level 0–3 permissioned tool catalog across Phases 2–13, allowlisted Chrome/Edge CDP website control, software & MCP connectors, `.gitignore`-aware local chunk retrieval, and credential-rejecting memory (`0014` schema)

AI stays completely optional—all core DevStation modules work without any AI provider configured or with AI disabled in settings.

---

## Project Structure

```text
DevStation/
├── desktop/        # Electron main process, window management, IPC, and preload
├── frontend/       # React 19 + Vite 8 monochrome UI
├── agent/          # Python 3.13 + FastAPI + SQLAlchemy local agent
├── shared/         # Shared API/schema contracts
├── documentation/  # Architecture, specs, database, security, API, and test docs
├── scripts/        # Helper automation scripts
└── package.json    # Root orchestration scripts
```

---

## Quick Start (Development)

### Option 1 — Run Full Desktop App (Recommended)

From the root directory (`d:\DevStation`):

```cmd
npm run dev
```

This starts the Vite frontend dev server (`http://127.0.0.1:5173`), waits for it to be ready, launches Electron, and Electron automatically starts (or attaches to) the local FastAPI agent on `http://127.0.0.1:8765`.

### Option 2 — Run Components Independently

1. **Backend Agent:**
   ```cmd
   cd agent
   venv\Scripts\activate.bat
   uvicorn main:app --reload --host 127.0.0.1 --port 8765
   ```
2. **Frontend Dev Server:**
   ```cmd
   npm run dev:frontend
   ```
3. **Desktop Window (requires frontend server running):**
   ```cmd
   npm run dev:desktop
   ```

---

## Testing & Build Commands

```cmd
npm test             # Run both backend (pytest) and frontend (vitest) suites
npm run test:backend # Run FastAPI + SQLite pytest suite
npm run test:frontend# Run React + Vitest unit tests
npm run lint         # Run ESLint across frontend
npm run build        # Build production frontend bundle (frontend/dist)
npm run pack:desktop # Build frontend and package unpacked desktop app via electron-builder
```

---

## Documentation

See [`documentation/`](./documentation) for the full specification, architecture, database design, API reference, security guidelines, UI/UX system, roadmap, and testing strategy.
