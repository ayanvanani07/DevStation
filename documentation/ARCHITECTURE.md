# DevStation V1.0 Architecture Reference

See [`PROJECT_ARCHITECTURE.md`](./PROJECT_ARCHITECTURE.md) for the detailed layered architecture diagram and module directory breakdown.

## Summary (`1.0.0-rc.1`)
1. **Electron Desktop Shell (`desktop/`):** Sandboxed renderer (`contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, CSP enforced), allowlisted `devstation:*` IPC, and `AgentManager` launching the standalone `devstation-agent.exe` binary (`resources/agent-bin`) with a per-launch random `DEVSTATION_DESKTOP_TOKEN`.
2. **React Frontend (`frontend/`):** Shared UI compiled with Vite (`HashRouter`) supporting both Desktop privileged operations and Web Paired mode (`authSessionStore.js` in-memory JWT + `HttpOnly` refresh cookie + `ErrorBoundary`).
3. **FastAPI Agent (`agent/`):** Loopback-bound (`127.0.0.1:8765`) service enforcing HTTP `enforce_http_policy`, 10 MB ingress limit, least-privilege scopes, single-use desktop-approved pairing, Windows DPAPI credential storage (`api_secrets`), SQLite WAL database (`%USERPROFILE%\.devstation\devstation.db`) with Alembic migrations `0001`–`0011`, and lifespan-managed `WorkflowScheduler` + `MonitoringCollector`.

## Intentionally Deferred (Not Implemented in `1.0.0-rc.1`)
- **Phase 4:** Integrated Terminal & Local Server Management (honestly marked `Planned`).
- **Phase 15+:** Optional AI Assistant (intentionally excluded from core release).
