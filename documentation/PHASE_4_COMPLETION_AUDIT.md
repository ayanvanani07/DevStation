# DevStation — Phase 4 Completion Audit & Architecture Plan

**Audit Date:** 2026-12-22  
**Target:** Complete Phase 4 — Advanced Terminal Workspace & Local Server Management

---

## 1. Repository Audit Summary

### Existing Functionality Reused
- **Environment Detection (`agent/src/integrations/environment/`):** Already detects `powershell.exe`, `pwsh.exe`, `git` (`bash.exe`), Python, Node.js, etc. Phase 4 reuses safe executable resolution (`shutil.which`) and extends shell detection to include Windows `cmd.exe`, Windows PowerShell (`powershell.exe`), PowerShell 7 (`pwsh.exe`), Git Bash (`bash.exe`), and WSL distributions (`wsl.exe -l -q`).
- **Process Monitoring (`agent/src/monitoring/process_monitor.py` & `agent/src/integrations/quality/process_manager.py`):** Provides Windows-safe `psutil` process inspection, command-line secret masking (`sanitize_command_line`), DevStation-owned PID tracking (`register_owned_process`, `unregister_owned_process`), and strict rejection of terminating non-owned/protected Windows processes (`403`). Phase 4 plugs directly into `register_owned_process` / `unregister_owned_process` rather than building a duplicate process safety layer.
- **Server Monitoring Hook (`agent/src/monitoring/server_monitor.py`):** Currently returns `phase4_implemented=False` with empty `servers=[]` intentionally. Phase 4 replaces this stub hook cleanly with SQLite-backed `LocalServer` + live runtime state & health status integration so `/api/v1/monitoring/servers` and `/monitoring/dashboard` report live managed servers accurately.
- **WebSocket Hub (`agent/src/core/ws_events.py`):** Provides authenticated pub/sub `/ws/v1/events`. Phase 4 adds terminal I/O / lifecycle / server log / health / port conflict event streams onto the existing hub (plus a dedicated terminal WebSocket `/ws/v1/terminal/{session_id}` protected by identical `authenticate_websocket` + scope checks for responsive low-latency PTY streaming!).
- **Projects & Workspaces (`agent/src/models/project.py`, `workspace.py`):** Reused via FK links from `TerminalSession`, `TerminalCommandHistory`, `LocalServer`, and `ServerGroup`.
- **Phase 13 Monitoring Alerts & Activity:** Reused via `record_activity_event` and `upsert_alert` (`Alert` / `ActivityEvent`) for server crashes, health-check failures, recovery, and port conflicts.
- **Phase 14 Security & Scopes (`agent/src/security/scopes.py`):** Currently has NO `/terminal`, `/servers`, `/server-groups`, `/processes`, or `/ports` routes or permission scopes. Phase 4 adds `terminal.read`, `terminal.execute`, `servers.read`, `servers.manage`, and `ports.read`.

### Missing / Incomplete Functionality Requiring Phase 4 Build
1. **Frontend Nav & Routes (`frontend/src/routes/navigation.js`, `App.jsx`):** `terminal` (`/terminal`) and `servers` (`/servers`) currently have `implemented: false` and render placeholder pages (`ModulePlaceholderPage`). Zero routes exist yet for `/terminal/:sessionId`, `/servers/:serverId`, `/server-groups`, `/processes`, `/ports`.
2. **Backend Database Models (`0012`):** Zero tables currently exist for `TerminalSession`, `TerminalProfile`, `TerminalCommandHistory`, `CommandPreset`, `LocalServer`, `ServerGroup`, `ServerGroupMember`, `ServerHealthCheck`, `ServerLogMetadata`.
3. **Interactive ConPTY Terminal Engine:** No `pywinpty` ConPTY or piped fallback PTY manager exists yet on Windows.
4. **Frontend Terminal UI:** No `@xterm/xterm` renderer, tab/split pane workspace, profile manager, or preset/history browser exists yet.
5. **Local Server Lifecycle, Auto-Discovery, Dependency Groups, Port Inspector & Health Monitor:** Not yet implemented anywhere in backend or frontend.

---

## 2. Security & Reliability Design Decisions
1. **Approved Root & Command Validation:** Interactive terminals open ONLY in validated project roots or safe user-workspace directories (blocked from launching blindly inside `C:\Windows\System32`). Startup commands in profiles require explicit user confirmation unless running a built-in interactive shell prompt.
2. **Secret Redaction on Terminal History & Logs:** All `TerminalCommandHistory` command strings pass through `sanitize_command_line` / `redact_text` before persisting to SQLite so `--token`, `--password`, URL credentials, and env secrets never store plaintext.
3. **Process & Port Safety:** DevStation ONLY kills processes in `_OWNED_PROCESSES` / `ServerRuntime` / active `TerminalSession` PIDs (`403` for external/OS processes). Port detection (`psutil.net_connections(kind='inet')`) NEVER auto-kills an occupying process — it shows exact PID/name diagnostics and lets the user resolve cleanly.
4. **Live Truth Recovery Across Agent Restarts:** On FastAPI startup (`lifespan`), any `TerminalSession` or `LocalServer` marked `running`/`starting` whose OS PID no longer exists is immediately reconciled to `stopped`/`exited` or `failed` cleanly; DevStation never lies that a stale PID is still running.
5. **Authentication Integration:** All `/api/v1/terminal*`, `/api/v1/servers*`, `/api/v1/server-groups*`, `/api/v1/ports*`, `/api/v1/processes*`, and `/ws/v1/terminal/{session_id}` endpoints enforce Phase 14 `enforce_http_policy` and `authenticate_websocket` scopes.
