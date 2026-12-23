# DevStation — Release Readiness Checklist (`v1.0.0-rc.1` -> `v1.0.0`)

## 1. Functionality & UI Verification
- [x] Overview, Projects, Workspaces, Environments, Terminal, Local Servers, Ports/Processes, Git, API Workbench, Databases, Hosting, Docker, Quality, Documentation, Utilities, Automation, Monitoring, Settings, and Optional AI Assistant verified.
- [x] Global form, button, tab, search toolbar, table, and terminal layout fixes verified cleanly (`18/18` Vitest files, `71/71` tests, ESLint `0` errors).
- [x] `/integrations` route and direct browser deep-route refresh support (`BrowserRouter` + `vercel.json`) verified.

## 2. Production Security & Configuration
- [x] Separate `.env.{development,staging,production}.example` templates created for Agent and Frontend (`gitignore` preserves examples only).
- [x] Startup validation enforces allowed envs, valid ports, non-wildcard CORS, HTTPS update manifests, and non-loopback production auth (`config.validate_startup_config`).
- [x] Live CORS preflight + SQLite-persisted Network & Auth Policy across agent restarts verified.
- [x] Electron sandbox, `contextIsolation`, CSP, preload allowlist, dynamic loopback port fallback (`service === 'DevStation Agent'`), and log rotation verified (`scripts/test-desktop.js`).
- [x] Pre-migration automatic SQLite backup + retention pruning verified on schema upgrades (`test_production_readiness.py`).

## 3. CI/CD & Distribution Readiness
- [x] `.github/workflows/ci.yml`, `web-deploy.yml`, `desktop-release.yml`, and `security.yml` created with pinned versions and minimal permissions.
- [x] `vercel.json` created with SPA rewrites, immutable asset caching, and HTTP security headers.
- [ ] Publisher Windows Code Signing (`CSC_LINK`) — **Unsigned** until certificate secret provided.
- [ ] Live Vercel Staging/Production Deploy — Requires `VERCEL_TOKEN`, `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID` secrets & user approval (`Stage H / Stage J`).
- [ ] Clean Windows VM Fresh Install & Upgrade Test — Requires external Windows VM / clean test host (`Stage D/H`).
