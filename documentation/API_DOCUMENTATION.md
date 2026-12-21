# DevStation — API Documentation (v1)

**Base URL:** `http://127.0.0.1:8765`  
**HTTP Prefix:** `/api/v1`  
**WebSocket Prefix:** `/ws/v1`

---

## 1. HTTP Endpoints

### `GET /`
Lightweight root probe returning service identity and contract prefixes.

**Response (`200 OK`):**
```json
{
  "service": "DevStation Agent",
  "version": "0.1.0",
  "api_prefix": "/api/v1",
  "ws_events": "/ws/v1/events"
}
```

### `GET /api/v1/health`
Returns live agent status, SQLite connectivity check (`SELECT 1`), runtime storage path, and non-blocking `psutil` host metrics.

**Response (`200 OK`):**
```json
{
  "status": "healthy",
  "service": "DevStation Agent",
  "version": "0.1.0",
  "environment": "development",
  "pid": 12345,
  "uptime_seconds": 4.12,
  "timestamp": "2026-12-22T01:15:00+00:00",
  "data_dir": "C:\\Users\\user\\.devstation",
  "database": {
    "connected": true,
    "dialect": "sqlite",
    "path": "C:\\Users\\user\\.devstation\\devstation.db",
    "error": null
  },
  "system": {
    "platform": "Windows-11-...",
    "python_version": "3.13.13",
    "cpu_percent": 3.5,
    "memory_percent": 42.1,
    "memory_used_mb": 6890.2,
    "memory_total_mb": 16384.0,
    "disk_percent": 55.4
  }
}
```

### `GET /api/v1/version`
Returns service version, API/WebSocket prefixes, and runtime platform metadata.

**Response (`200 OK`):**
```json
{
  "name": "DevStation Agent",
  "version": "0.1.0",
  "api_prefix": "/api/v1",
  "ws_prefix": "/ws/v1",
  "python_version": "3.13.13",
  "platform": "Windows-11-..."
}
```

---

## 2. Project Endpoints (`/api/v1/projects`)

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/projects` | List projects (`search`, `technology`, `category`, `favorite_only`, `workspace_id`, `sort_by`) |
| `GET` | `/api/v1/projects/editors` | Detect installed code editors on the host |
| `POST` | `/api/v1/projects/inspect` | Read-only directory validation and technology discovery |
| `POST` | `/api/v1/projects` | Register an existing local project directory |
| `GET` | `/api/v1/projects/{project_id}` | Get project details, technologies, workspaces, editors, and activity |
| `PATCH` | `/api/v1/projects/{project_id}` | Update project metadata |
| `DELETE` | `/api/v1/projects/{project_id}` | Unregister project from DevStation (preserves disk files) |
| `POST` | `/api/v1/projects/{project_id}/refresh` | Re-run read-only technology and Git inspection |
| `GET` | `/api/v1/projects/{project_id}/structure` | Browse project directory tree or preview safe text files (`?path=&preview=`) |
| `GET` | `/api/v1/projects/{project_id}/git` | Read-only Git CLI status, remotes, and latest commit |
| `POST` | `/api/v1/projects/{project_id}/favorite` | Toggle or explicitly set favorite state |
| `POST` | `/api/v1/projects/{project_id}/open-folder` | Open project directory in OS file explorer |
| `POST` | `/api/v1/projects/{project_id}/open-editor` | Launch detected code editor on project directory |

---

## 3. Workspace Endpoints (`/api/v1/workspaces`)

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/workspaces` | List workspaces (`search`) |
| `POST` | `/api/v1/workspaces` | Create workspace with optional initial projects |
| `GET` | `/api/v1/workspaces/{workspace_id}` | Get workspace details and assigned projects (`search`) |
| `PATCH` | `/api/v1/workspaces/{workspace_id}` | Update workspace name, description, or default status |
| `DELETE` | `/api/v1/workspaces/{workspace_id}` | Delete workspace (preserves projects and disk files) |
| `POST` | `/api/v1/workspaces/{workspace_id}/projects` | Assign projects to workspace (rejects duplicates with `409`) |
| `DELETE` | `/api/v1/workspaces/{workspace_id}/projects/{project_id}` | Remove project from workspace |

---

## 4. Environment Manager Endpoints (`/api/v1/environment`)

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/environment` | Full environment overview (uses 30s TTL cache when valid) |
| `GET` | `/api/v1/environment/summary` | Tool counts, overall health, and scan timestamps |
| `GET` | `/api/v1/environment/tools` | List detected tools (`category`, `health`, `installed`, `search`) |
| `GET` | `/api/v1/environment/tools/{tool_id}` | Inspect single tool (`?refresh=true` forces re-probe) |
| `POST` | `/api/v1/environment/scan` | Force a fresh host environment scan and refresh cache |
| `GET` | `/api/v1/environment/diagnostics` | Warnings, errors, missing tools, and actionable guidance |
| `GET` | `/api/v1/environment/python/interpreters` | Discovered Python interpreters and registered project virtualenvs |
| `GET` | `/api/v1/environment/node/versions` | Active Node.js installation and detected version managers (`nvm-windows`, `fnm`, `Volta`) |
| `GET` | `/api/v1/environment/system` | Safe non-sensitive host OS, CPU, memory, disk, and PATH entry count |

---

## 5. WebSocket Endpoints

### `WS /ws/v1/events`
Local event channel for real-time agent state updates.
- On connect: sends `{"type": "agent.connected", "version": "0.1.0", "timestamp": "..."}`.
- On `"ping"` text frame: replies with `{"type": "pong", "timestamp": "..."}`.

---

## 3. Standard Error Format

All HTTP, validation, and internal errors are normalized by `register_exception_handlers`:

```json
{
  "error": {
    "code": "http_error | validation_error | internal_error",
    "message": "Human-readable error description"
  }
}
```

Internal exceptions never return raw stack traces to the client.
