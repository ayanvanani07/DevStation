# DevStation — Phase 4 Implementation: Terminal Workspace & Local Server Management

**Status:** Implemented & Verified  
**Migration Revision:** `0012_phase4_terminal_local_servers`  
**Database Models:** `agent/src/models/terminal_server.py`

---

## 1. Architecture Overview

Phase 4 completes DevStation's Build & Runtime foundation by adding:
1. **ConPTY Interactive Terminal Engine** (`agent/src/terminal/`): multi-session Windows shells (`cmd`, `powershell`, `pwsh`, `git_bash`, `wsl`) streamed interactively via `/ws/v1/terminal/{session_uid}` into `@xterm/xterm` + `@xterm/addon-fit` split-pane workspaces.
2. **Local Server Registry & Process Lifecycle** (`agent/src/servers/server_lifecycle.py`): read-only auto-discovery across registered DevStation projects, argument-array subprocess execution (`shell=False`), PID ownership tracking, startup DB state reconciliation, unexpected crash detection + alerts, and clean shutdown.
3. **Dependency-Ordered Server Groups** (`agent/src/servers/server_group_service.py`): topological dependency sorting with readiness waiting, cycle prevention, and fail-fast reporting (`started_servers`, `failed_server`, `skipped_servers`).
4. **Server Health Monitor & Bounded Logs** (`agent/src/servers/health_checker.py`, `log_service.py`): periodic HTTP/HTTPS/TCP checks with failure-threshold alerts, recovery resolution, `2 MB` x 3 rotating disk logs under `%USERPROFILE%\.devstation\logs\servers\`, tail filtering, and SSE/export.
5. **Ports & Process Safety Integration** (`agent/src/servers/port_service.py`, `src/monitoring/process_monitor.py`): real TCP/UDP socket enumeration via `psutil`, non-destructive port conflict diagnostics with free-port suggestions, and DevStation-owned process stop controls.
6. **Phase 13 Unified Monitoring Wiring** (`agent/src/monitoring/server_monitor.py`): `GET /api/v1/monitoring/servers` reads live SQLite `LocalServer` rows instead of stubbed Planned status (`phase4_implemented: true`).

---

## 2. Backend File Map

- `agent/src/models/terminal_server.py` — `TerminalProfile`, `TerminalSession`, `TerminalCommandHistory`, `CommandPreset`, `LocalServer`, `ServerGroup`, `ServerGroupMember`, `ServerLogMetadata`.
- `agent/alembic/versions/0012_phase4_terminal_local_servers.py` — Schema migration `0011 -> 0012`.
- `agent/src/terminal/` — `schemas.py`, `shell_detector.py`, `pty_session.py`, `terminal_service.py`.
- `agent/src/servers/` — `schemas.py`, `server_discovery.py`, `log_service.py`, `port_service.py`, `server_lifecycle.py`, `health_checker.py`, `server_group_service.py`.
- `agent/src/routes/terminal.py`, `servers.py`, `ports_processes.py` — FastAPI `/api/v1/*` routes.
- `agent/main.py` — `/ws/v1/terminal/{session_uid}` WebSocket PTY bridge, lifespan startup reconciliation, `server_health_monitor`, and shutdown cleanup.

---

## 3. Frontend File Map

- `frontend/src/services/terminalServerService.js` — HTTP API client wrappers + WebSocket terminal helper.
- `frontend/src/pages/Terminal/` — `TerminalWorkspace.jsx`, `TerminalXtermPanel.jsx`, `TerminalProfileModal.jsx`, `Terminal.css`.
- `frontend/src/pages/Servers/` — `ServersDashboard.jsx`, `ServerDetails.jsx`, `ServerGroupsPage.jsx`, `ServerLogViewer.jsx`, `ServerDiscoveryModal.jsx`, `Servers.css`.
- `frontend/src/pages/ProcessesPorts/` — `PortsPage.jsx`, `ProcessesPage.jsx`, `ProcessesPorts.css`.
- `frontend/src/pages/Projects/ProjectDetails.jsx` & `frontend/src/pages/Workspaces/WorkspaceDetails.jsx` — Scoped terminal launch, project server discovery/controls, and workspace server views.
