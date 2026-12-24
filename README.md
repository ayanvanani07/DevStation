# DevStation

**Version:** `1.0.0-rc.2` (Release Candidate 2 — Phases 1–15, Optional Phase 21 AI v1.1, Universal System Intelligence Phase 1 & Intro/Splash)
**Platform:** Windows 11 (`x64`) Primary Desktop + Shared Web Interface + Optional Cloud  
**Architecture:** Electron + React (Vite) + Python (FastAPI) + SQLite

DevStation is a local-first, modular personal developer command center unifying projects, workspaces, environments, interactive ConPTY terminals, local servers, Git repositories, API testing, databases, hosting integrations, Docker, code quality, documentation, utilities, automation, system monitoring, and optional local-first AI into one cohesive monochrome desktop workspace.

---

## Core Capabilities

- **Project & Workspace Management (Phase 2):** Read-only project technology scanning, safe filesystem structure browser (blocking traversal and secrets), favorites, and multi-workspace grouping.
- **Development Environment Manager (Phase 3):** Real system probes for Python (`python`, `py -0p`, `uv`, `Poetry`, `pip`), Node.js (`nvm`, `pnpm`, `yarn`), Git, Docker Engine/Compose, IDEs, build tools, and databases.
- **Terminal Workspace & Local Servers (Phase 4):** Interactive ConPTY (`pywinpty`) + `@xterm/xterm` multi-tab/split terminals across CMD, PowerShell, PowerShell 7, Git Bash, and WSL; argument-array local server lifecycle, dependency-ordered Server Groups, rotating `2 MB` logs, port conflict inspection, and DevStation-owned process stop controls.
- **Git & Version Control (Phase 5):** Real Git CLI repository discovery, porcelain working tree inspection, unified & side-by-side diffs, staging, commits, branches, remotes, fetch/pull/push, and tags.
- **API Workbench (Phase 6):** REST request builder (`GET`/`POST`/`PUT`/`PATCH`/`DELETE`/`HEAD`/`OPTIONS`), DPAPI encrypted vault, environments, assertions, redacted history, and Postman/OpenAPI import-export.
- **Database Management (Phase 7):** SQLite (offline-ready) plus PostgreSQL (`psycopg`) & MySQL (`PyMySQL`) adapters, schema explorer, line-numbered SQL editor, paginated/exportable grid, and destructive SQL confirmation.
- **Hosting & Deployments (Phase 8):** Capability-driven Vercel, Netlify, and GitHub Pages integrations with DPAPI tokens, project import/sync, deployment triggers/logs/cancel, and remote env vars.
- **Docker & DevOps (Phase 9):** Controlled Docker Engine & Compose inspection, container stats/logs/exec, image/volume/network operations with data-loss confirmations.
- **Testing & Code Quality (Phase 10):** Real project test execution & cancellation (`pytest`, Vitest, Jest, etc.), JUnit/Vitest/LCOV/ESLint/tsc parsers, confirmation-gated formatting, and reusable quality profiles.
- **Documentation & Utilities (Phase 11):** Project docs explorer, sanitized GFM Markdown editor/preview, template generator, OpenAPI 3.x viewer, code snippets, and local JSON/YAML/Encoding/Text/Hash/JWT/Regex/Cron utilities.
- **Workflow Automation (Phase 12):** Visual step builder, dry-run preview, scoped approvals, cron/interval scheduler, and cross-module execution.
- **Monitoring & Activity (Phase 13):** Real `psutil` CPU/RAM/disk/network telemetry, process inspector, unified redacted activity feed, deduplicated alerts, and `/ws/v1/events` WebSocket streaming.
- **Web Pairing, Security & Backups (Phase 14–15):** Cryptographic browser-to-desktop pairing, short-lived PyJWT + rotated `HttpOnly` refresh cookies + CSRF protection, persistent live CORS policy, online WAL-safe SQLite backups, pre-migration automatic snapshots, and redacted diagnostics.
- **Optional Universal AI (Phase 21):** Prioritizes local Ollama / LM Studio / `llama.cpp` models with DPAPI key vault, `.gitignore`-aware local context retrieval, and explicit approval gates. All core features work normally when AI is disabled or unconfigured.

---

## Architecture Overview

```text
DevStation/
├── desktop/        # Electron 45 sandboxed shell, dynamic CSP, AgentManager, IPC allowlist
├── frontend/       # React 19 + Vite 8 monochrome UI (Desktop `./` HashRouter + Web `/` BrowserRouter)
├── agent/          # Python 3.13 + FastAPI local agent, SQLAlchemy + Alembic SQLite (WAL)
├── shared/         # Shared OpenAPI/JSON agent contract schemas
├── scripts/        # Build scripts (PyInstaller agent, desktop security checks, Electron launcher)
├── documentation/  # Production architecture, deployment, security, DB, testing, and release docs
├── vercel.json     # Vercel SPA rewrites, immutable asset caching & HTTP security headers
└── .github/workflows/ # CI, Web Deploy, Windows Desktop Release & Security Audit pipelines
```

---

## Quick Start (Development)

```cmd
:: Start Vite frontend (:5173) + Electron desktop + auto-managed FastAPI agent (:8765)
npm run dev
```

Or run components individually:
```cmd
:: Backend agent
cd agent && venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8765

:: Frontend dev server & desktop window
npm run dev:frontend
npm run dev:desktop
```

---

## Testing & Verification Commands

```cmd
:: Frontend lint, tests (71 Vitest specs), Desktop build (base ./) & Web build (base /)
npm --prefix frontend run validate

:: Desktop shell security, port conflict & CSP tests
node scripts\test-desktop.js

:: Python backend pytest suite (run on normal Windows host for full Git/ConPTY execution)
agent\venv\Scripts\pytest.exe agent\tests -v
```

---

## Production Packaging & Deployment

### Windows 11 Standalone Installer
```cmd
npm run dist:win
```
Produces a self-contained NSIS installer (`dist\DevStation Setup 1.0.0-rc.2.exe`) bundling Electron, the compiled frontend, and standalone `devstation-agent.exe` — end users do **not** require Python, Node.js, or `venv` installed. See [`documentation/WINDOWS_INSTALLATION.md`](./documentation/WINDOWS_INSTALLATION.md) and [`documentation/PRODUCTION_DEPLOYMENT_GUIDE.md`](./documentation/PRODUCTION_DEPLOYMENT_GUIDE.md).

### Web Hosting (Vercel)
Deploy via [`vercel.json`](./vercel.json) (`npm --prefix frontend run build:web`) and pair from **Settings → Web Pairing**. See [`documentation/WEB_DEPLOYMENT.md`](./documentation/WEB_DEPLOYMENT.md).

---

## Security & Known Limitations

- Electron runs with `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, strict CSP, and explicit IPC channels only.
- Secrets stay encrypted via Windows DPAPI; user SQLite data lives in `%USERPROFILE%\.devstation\devstation.db` (outside install folders) with automatic pre-migration snapshots.
- **Known Limitations:** Installers built without a publisher EV/OV `CSC_LINK` certificate are unsigned (Windows SmartScreen prompt expected); public browser pairing outside localhost requires a user-managed HTTPS proxy/tunnel; optional cloud sync infrastructure is not deployed. See [`documentation/KNOWN_LIMITATIONS.md`](./documentation/KNOWN_LIMITATIONS.md) and [`documentation/SECURITY_AUDIT.md`](./documentation/SECURITY_AUDIT.md).

---

## Contributing & License

- Keep business logic inside backend `services/`, preserve plain CSS design tokens, ensure all new operations enforce path/auth/confirmation gates, and validate changes via `npm --prefix frontend run validate`, `pytest agent\tests`, and `node scripts\test-desktop.js`.
- Third-party dependency notices are recorded in [`THIRD_PARTY_NOTICES.md`](./THIRD_PARTY_NOTICES.md) and [`documentation/DEPENDENCY_AUDIT.md`](./documentation/DEPENDENCY_AUDIT.md). Copyright (c) DevStation Contributors. See repository license configuration / `package.json`.
