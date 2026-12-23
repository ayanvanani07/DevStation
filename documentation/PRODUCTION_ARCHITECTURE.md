# DevStation — Production Architecture

DevStation is built as a local-first, modular Windows 11 developer workstation with optional paired web access and zero mandatory cloud dependency.

## 1. Deployment Topologies

| Layer | Runtime | Responsibility | Transport & Auth |
|---|---|---|---|
| **Desktop Shell** (`desktop/`) | Electron `^45.8.2` | Native dialogs (`selectDirectory`, `selectFiles`), single-instance lock, CSP headers, navigation restrictions, managed agent lifecycle, rotating `desktop.log`. | Preload `contextBridge` (`devstation:*` only); sandboxed renderer; `DEVSTATION_DESKTOP_TOKEN` per launch. |
| **Frontend UI** (`frontend/`) | React `19` + Vite `8` | Unified monochrome UI, lazy-loaded feature chunks, `HashRouter` + `base: './'` for Electron `file://` OR `BrowserRouter` + `base: '/'` for static HTTPS web hosting (`build:web`). | Axios + WebSockets (`/ws/v1/events`, `/ws/v1/terminal/{uid}`). Desktop token or in-memory paired JWT + `HttpOnly` refresh/CSRF cookies. |
| **Local Agent** (`agent/` / `devstation-agent.exe`) | Python `3.13` + FastAPI + PyInstaller | Project scanning, Git CLI, ConPTY (`pywinpty`), local server lifecycle, SQLite/PG/MySQL queries, Docker CLI, pytest/quality execution, workflows, `psutil` monitoring, DPAPI vault, optional Ollama/AI orchestration. | Loopback `127.0.0.1:<port>` (default `8765`, dynamic fallback if occupied). Live CORS + scope validation (`scopes.py`). |
| **Persistence** | SQLite (WAL) | User data in `%USERPROFILE%\.devstation\devstation.db` (`0001`–`0014` Alembic schema), DPAPI signing keys, verified backups (`backups/`). | `PRAGMA foreign_keys=ON`, automatic pre-migration backups on upgrades. |
| **Web Hosting Target** (Optional) | Vercel (`vercel.json`) | Serves static frontend over HTTPS (`npm --prefix frontend run build:web`) with SPA rewrites and security headers. | Connects strictly via explicit user-approved browser pairing + HTTPS tunnel to Desktop agent. |

---

## 2. Electron-to-Agent Startup Sequence

1. `desktop/main/index.js` acquires single-instance lock, registers allowlisted IPC handlers, and renders `BrowserWindow` immediately (`backgroundColor: '#09090B'`).
2. `AgentManager.ensureStarted()` checks `127.0.0.1:8765/api/v1/health` and verifies JSON `service === 'DevStation Agent'`.
3. If port `8765` is held by a non-DevStation service, `AgentManager` binds an ephemeral free loopback port (`127.0.0.1:0`) and updates dynamic CSP `connect-src` rules in `desktop/main/window.js`.
4. Electron spawns `resources\agent-bin\devstation-agent.exe` (`app.isPackaged`) with `DEVSTATION_ENV=production`, `DEVSTATION_REQUIRE_AUTH=true`, and ephemeral `DEVSTATION_DESKTOP_TOKEN`.
5. Renderer retrieves `agentUrl` and `desktopToken` once over IPC (`getAppInfo` + `getAuthContext`) and opens `/api/v1/health` + authenticated `/ws/v1/events`.
