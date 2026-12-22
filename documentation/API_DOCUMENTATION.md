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

## 5. Git & Version Control Endpoints (`/api/v1/git`)

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/git/repositories` | List registered repositories and Git CLI status (`?project_id=`) |
| `POST` | `/api/v1/git/repositories/discover` | Discover & register Git repos inside registered DevStation projects |
| `POST` | `/api/v1/git/repositories` | Register an existing local Git repository |
| `GET` | `/api/v1/git/repositories/{repository_id}` | Repository overview, status, latest commit, remote count, and activity |
| `DELETE` | `/api/v1/git/repositories/{repository_id}` | Unregister repository (preserves disk files) |
| `POST` | `/api/v1/git/repositories/{repository_id}/refresh` | Refresh repository metadata |
| `POST` | `/api/v1/git/repositories/{repository_id}/open-folder` | Open repository root in OS explorer |
| `GET` | `/api/v1/git/repositories/{repository_id}/status` | Detailed branch, ahead/behind, and working tree status |
| `GET` | `/api/v1/git/repositories/{repository_id}/changes` | List staged, unstaged, untracked, and conflicted files |
| `GET` | `/api/v1/git/repositories/{repository_id}/diff` | Unified diff (`?path=&staged=&commit_hash=`) |
| `POST` | `/api/v1/git/repositories/{repository_id}/stage` | Stage selected paths or `all: true` |
| `POST` | `/api/v1/git/repositories/{repository_id}/unstage` | Unstage selected paths or `all: true` |
| `POST` | `/api/v1/git/repositories/{repository_id}/discard` | Discard changes (requires `confirmed: true`) |
| `GET` | `/api/v1/git/repositories/{repository_id}/commits` | Paginated commit history (`?search=&branch=&author=&since=&until=&limit=&offset=`) |
| `GET` | `/api/v1/git/repositories/{repository_id}/commits/compare` | Compare two commits or refs (`?base=&target=`) |
| `GET` | `/api/v1/git/repositories/{repository_id}/commits/{commit_hash}` | Commit metadata, parents, changed file count/files, and diff |
| `POST` | `/api/v1/git/repositories/{repository_id}/commits` | Create commit from staged changes (`message`, optional `description`, or `amend` + `confirm_amend`) |
| `GET` | `/api/v1/git/repositories/{repository_id}/branches` | List local & remote branches (`?compare_base=&compare_target=`) |
| `POST` | `/api/v1/git/repositories/{repository_id}/branches` | Create local branch |
| `POST` | `/api/v1/git/repositories/{repository_id}/checkout` | Switch branch (`track: true` supported for remote tracking) |
| `PATCH` | `/api/v1/git/repositories/{repository_id}/branches/{branch_name}` | Rename local branch |
| `DELETE` | `/api/v1/git/repositories/{repository_id}/branches/{branch_name}` | Delete local branch (`?force=`) |
| `GET` | `/api/v1/git/repositories/{repository_id}/remotes` | List remotes with redacted URLs |
| `POST` | `/api/v1/git/repositories/{repository_id}/remotes` | Add remote |
| `PATCH` | `/api/v1/git/repositories/{repository_id}/remotes/{remote_name}` | Update remote URL |
| `DELETE` | `/api/v1/git/repositories/{repository_id}/remotes/{remote_name}` | Remove remote |
| `POST` | `/api/v1/git/repositories/{repository_id}/fetch` | Fetch updates (`remote`, `all_remotes`, `prune`, `tags`) |
| `POST` | `/api/v1/git/repositories/{repository_id}/pull` | Pull updates and detect conflicts |
| `POST` | `/api/v1/git/repositories/{repository_id}/push` | Push branch (`set_upstream`, explicit `force_with_lease` + `confirm_force`) |
| `GET` | `/api/v1/git/repositories/{repository_id}/tags` | List tags |
| `POST` | `/api/v1/git/repositories/{repository_id}/tags` | Create local tag |
| `POST` | `/api/v1/git/repositories/{repository_id}/tags/{tag_name}/push` | Push tag to remote (`confirm: true` required) |
| `DELETE` | `/api/v1/git/repositories/{repository_id}/tags/{tag_name}` | Delete local tag |
| `GET` | `/api/v1/git/repositories/{repository_id}/utilities` | Inspect `.gitignore`, tracked/ignored counts, GPG signing, sanitized config, and repo health |

---

## 6. API Workbench Endpoints (`/api/v1/api-workbench`)

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/api-workbench/execute` | Execute outbound HTTP request with SSRF/TLS/variable/assertion pipeline |
| `POST` | `/api/v1/api-workbench/validate` | Validate URL, client context, and resolve template variables safely without sending |
| `GET` | `/api/v1/api-workbench/collections` | List saved API collections with folders and requests (`?search=`) |
| `POST` | `/api/v1/api-workbench/collections` | Create a collection |
| `GET` | `/api/v1/api-workbench/collections/{collection_id}` | Get collection details |
| `PATCH` | `/api/v1/api-workbench/collections/{collection_id}` | Update collection metadata |
| `DELETE` | `/api/v1/api-workbench/collections/{collection_id}` | Delete collection and nested folders/requests |
| `POST` | `/api/v1/api-workbench/collections/{collection_id}/folders` | Create folder inside collection |
| `PATCH` | `/api/v1/api-workbench/collections/{collection_id}/folders/{folder_id}` | Rename/move folder |
| `DELETE` | `/api/v1/api-workbench/collections/{collection_id}/folders/{folder_id}` | Delete folder |
| `GET` | `/api/v1/api-workbench/requests` | List saved requests (`?collection_id=&search=`) |
| `POST` | `/api/v1/api-workbench/requests` | Save a new HTTP request (secrets persisted in DPAPI vault) |
| `GET` | `/api/v1/api-workbench/requests/{request_id}` | Retrieve saved request with masked secrets |
| `PATCH` | `/api/v1/api-workbench/requests/{request_id}` | Update saved request |
| `DELETE` | `/api/v1/api-workbench/requests/{request_id}` | Delete saved request |
| `POST` | `/api/v1/api-workbench/requests/{request_id}/execute` | Execute a persisted request using vault credentials |
| `POST` | `/api/v1/api-workbench/requests/{request_id}/duplicate` | Duplicate saved request (copying vault secret safely) |
| `GET` | `/api/v1/api-workbench/environments` | List API variable environments (sensitive values masked) |
| `POST` | `/api/v1/api-workbench/environments` | Create environment (`global`, `environment`, `collection`) |
| `GET` | `/api/v1/api-workbench/environments/{environment_id}` | Get environment details |
| `PATCH` | `/api/v1/api-workbench/environments/{environment_id}` | Update environment variables |
| `DELETE` | `/api/v1/api-workbench/environments/{environment_id}` | Delete environment and secrets |
| `POST` | `/api/v1/api-workbench/environments/{environment_id}/activate` | Set active environment |
| `GET` | `/api/v1/api-workbench/history` | List redacted execution history (`?method=&search=&limit=`) |
| `GET` | `/api/v1/api-workbench/history/{history_id}` | Inspect redacted request snapshot |
| `DELETE` | `/api/v1/api-workbench/history/{history_id}` | Delete history entry |
| `DELETE` | `/api/v1/api-workbench/history` | Clear execution history |
| `POST` | `/api/v1/api-workbench/import` | Preview or import Postman Collection v2.1 / OpenAPI 3.x |
| `POST` | `/api/v1/api-workbench/export` | Export saved collection as Postman v2.1 or OpenAPI 3.0.3 JSON |

---

## 7. Database Management Endpoints (`/api/v1/databases`)

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/databases/drivers` | Report SQLite, PostgreSQL, and MySQL driver availability & install hints |
| `GET` | `/api/v1/databases/connections` | List saved database connections (`?database_type=&search=`) |
| `POST` | `/api/v1/databases/connections` | Create connection profile (passwords stored DPAPI-encrypted) |
| `POST` | `/api/v1/databases/connections/test` | Test unsaved or existing connection configuration safely |
| `GET` | `/api/v1/databases/connections/{connection_id}` | Get connection metadata & live status (never returns password) |
| `PATCH` | `/api/v1/databases/connections/{connection_id}` | Update connection settings (preserves stored credential unless changed/cleared) |
| `DELETE` | `/api/v1/databases/connections/{connection_id}` | Delete connection profile and vault secret |
| `POST` | `/api/v1/databases/connections/{connection_id}/connect` | Connect / reconnect and refresh connection timestamp |
| `POST` | `/api/v1/databases/connections/{connection_id}/disconnect` | Mark connection disconnected |
| `GET` | `/api/v1/databases/connections/{connection_id}/schemas` | List schemas and object counts |
| `GET` | `/api/v1/databases/connections/{connection_id}/tables` | List tables & views (`?schema_name=&search=`) |
| `GET` | `/api/v1/databases/connections/{connection_id}/tables/{table_name}` | Inspect columns, PK/FK relationships, indexes, constraints, and DDL |
| `GET` | `/api/v1/databases/connections/{connection_id}/tables/{table_name}/columns` | List table columns |
| `GET` | `/api/v1/databases/connections/{connection_id}/tables/{table_name}/indexes` | List table indexes |
| `POST` | `/api/v1/databases/connections/{connection_id}/query` | Execute single SQL statement with pagination, timeout, row cap, and `409` destructive confirmation |
| `POST` | `/api/v1/databases/connections/{connection_id}/query/cancel` | Cancel active running query (`sqlite3.interrupt`, `pg_cancel_backend`, `KILL QUERY`) |
| `POST` | `/api/v1/databases/format-sql` | Format SQL text cleanly |
| `GET` | `/api/v1/databases/history` | List query execution history globally (`?connection_id=&search=&limit=`) |
| `GET` | `/api/v1/databases/connections/{connection_id}/history` | List query history for a connection |
| `DELETE` | `/api/v1/databases/history/{history_id}` | Delete single history entry |
| `DELETE` | `/api/v1/databases/history` | Clear history (`?connection_id=`) |
| `GET` | `/api/v1/databases/saved-queries` | List saved queries (`?connection_id=&folder_name=&search=`) |
| `POST` | `/api/v1/databases/saved-queries` | Save SQL query into a folder |
| `PATCH` | `/api/v1/databases/saved-queries/{query_id}` | Rename/update saved query |
| `DELETE` | `/api/v1/databases/saved-queries/{query_id}` | Delete saved query |

---

## 8. Hosting & Deployment Endpoints (`/api/v1/hosting`)

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/hosting/providers` | List Vercel, Netlify, GitHub Pages capability matrices & permission hints |
| `GET` | `/api/v1/hosting/connections` | List connected hosting provider accounts (tokens never returned) |
| `POST` | `/api/v1/hosting/connections` | Connect and verify provider account (stores token in Windows DPAPI vault) |
| `GET` | `/api/v1/hosting/connections/{connection_id}` | Get hosting account metadata and sync state |
| `PATCH` | `/api/v1/hosting/connections/{connection_id}` | Rename, update token, disconnect, or reconnect account |
| `DELETE` | `/api/v1/hosting/connections/{connection_id}` | Remove integration and vault token (remote account untouched) |
| `POST` | `/api/v1/hosting/connections/{connection_id}/test` | Re-verify provider authentication |
| `POST` | `/api/v1/hosting/connections/{connection_id}/sync` | Fetch live remote projects and update imported projects |
| `GET` | `/api/v1/hosting/projects` | List registered hosted projects (`?provider=&search=`) |
| `POST` | `/api/v1/hosting/projects/import` | Import remote sites into DevStation (syncs deployments without triggering builds) |
| `GET` | `/api/v1/hosting/projects/{project_id}` | Get hosted project details, config, latest deployment, and capabilities |
| `PATCH` | `/api/v1/hosting/projects/{project_id}` | Link local DevStation project or update remote config (`confirm_provider_update: true`) |
| `DELETE` | `/api/v1/hosting/projects/{project_id}` | Unlink hosted project from DevStation (never deletes remote site) |
| `POST` | `/api/v1/hosting/projects/{project_id}/sync` | Synchronize project config and recent deployments |
| `GET` | `/api/v1/hosting/deployments` | Filter/search deployment history (`?provider=&project_id=&environment=&status=&search=`) |
| `GET` | `/api/v1/hosting/deployments/{deployment_id}` | Get normalized deployment details & log metadata |
| `POST` | `/api/v1/hosting/projects/{project_id}/deployments` | Trigger confirmed deployment (`confirm_deploy: true` required) |
| `POST` | `/api/v1/hosting/deployments/{deployment_id}/refresh` | Refresh real deployment state from provider |
| `POST` | `/api/v1/hosting/deployments/{deployment_id}/cancel` | Cancel active deployment (`confirm_cancel: true`, `501` when unsupported) |
| `GET` | `/api/v1/hosting/deployments/{deployment_id}/logs` | Retrieve build log lines when supported (`501` when unsupported) |
| `GET` | `/api/v1/hosting/projects/{project_id}/environment-variables` | List masked provider environment variables (`501` when unsupported) |
| `POST` | `/api/v1/hosting/projects/{project_id}/environment-variables` | Create environment variable on provider |
| `PATCH` | `/api/v1/hosting/environment-variables/{variable_id}` | Update/replace env var (`confirm_replace: true` required for new value) |
| `DELETE` | `/api/v1/hosting/environment-variables/{variable_id}` | Delete remote environment variable |
| `GET` | `/api/v1/hosting/activity` | List real hosting and deployment audit activities |

---

## 9. Docker & DevOps Management Endpoints (Phase 9)

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/docker/status` | Detect Docker CLI, Engine daemon state (`running`, `daemon_stopped`, `not_installed`, `permission_denied`, `connection_failed`), Compose availability, and active context |
| `GET` | `/api/v1/docker/info` | Retrieve live `docker info` host/OS/storage metadata when daemon is reachable |
| `GET` | `/api/v1/docker/contexts` | List configured Docker contexts |
| `POST` | `/api/v1/docker/contexts/switch` | Switch Docker CLI context (requires `confirm_context_switch: true`) |
| `GET` | `/api/v1/docker/activity` | List recent Docker & Compose audit log entries |
| `GET` | `/api/v1/docker/containers` | List containers (`?all=true|false`) |
| `GET` | `/api/v1/docker/containers/{container_id}` | Inspect container state, ports, mounts, networks, and redacted env names |
| `POST` | `/api/v1/docker/containers/{container_id}/start` | Start a stopped container |
| `POST` | `/api/v1/docker/containers/{container_id}/stop` | Stop a running container |
| `POST` | `/api/v1/docker/containers/{container_id}/restart` | Restart a container |
| `POST` | `/api/v1/docker/containers/{container_id}/pause` | Pause a running container |
| `POST` | `/api/v1/docker/containers/{container_id}/unpause` | Unpause a paused container |
| `DELETE` | `/api/v1/docker/containers/{container_id}` | Remove a container (requires `confirm_remove: true` and `force: true` for running containers) |
| `GET` | `/api/v1/docker/containers/{container_id}/logs` | Retrieve bounded container stdout/stderr logs (`?tail=10..2000`) |
| `GET` | `/api/v1/docker/containers/{container_id}/stats` | Retrieve live `docker stats --no-stream` CPU, memory, net I/O, and block I/O metrics |
| `POST` | `/api/v1/docker/containers/{container_id}/exec` | Execute an explicit command inside a running container using an allowlisted shell (`sh`, `ash`, `bash`, `pwsh`) |
| `GET` | `/api/v1/docker/images` | List local Docker images |
| `GET` | `/api/v1/docker/images/{image_id}` | Inspect image layers, tags, size, and referencing containers |
| `POST` | `/api/v1/docker/images/pull` | Pull an image tag (`image`) |
| `DELETE` | `/api/v1/docker/images/{image_id}` | Remove an image after checking container references (requires `confirm_remove: true`) |
| `GET` | `/api/v1/docker/volumes` | List Docker volumes |
| `GET` | `/api/v1/docker/volumes/{volume_name}` | Inspect volume mountpoint and attached containers |
| `POST` | `/api/v1/docker/volumes` | Create a named Docker volume |
| `DELETE` | `/api/v1/docker/volumes/{volume_name}` | Permanently remove a volume (requires `confirm_permanent_data_loss: true`) |
| `GET` | `/api/v1/docker/networks` | List Docker networks |
| `GET` | `/api/v1/docker/networks/{network_id}` | Inspect network driver, IPAM subnets/gateways, and connected containers |
| `POST` | `/api/v1/docker/networks` | Create a Docker network (`bridge`, `overlay`, `macvlan`, `ipvlan`) |
| `DELETE` | `/api/v1/docker/networks/{network_id}` | Remove a network after inspecting connected containers (requires `confirm_remove: true`) |
| `GET` | `/api/v1/docker/compose/projects` | Discover Compose configs (`compose.yaml`, `compose.yml`, `docker-compose.yaml`, `docker-compose.yml`) inside registered DevStation project roots |
| `GET` | `/api/v1/docker/compose/projects/{project_id}` | Inspect validated `docker compose config` and `docker compose ps` status |
| `POST` | `/api/v1/docker/compose/projects/{project_id}/{operation}` | Execute a Compose lifecycle action (`up`, `down`, `start`, `stop`, `restart`, `pull`, `build`) with confirmation on `up`/`down` |
| `GET` | `/api/v1/docker/compose/projects/{project_id}/logs` | Retrieve bounded Compose project/service logs |

---

## 10. Testing & Code Quality Endpoints (Phase 10)

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/quality/dashboard` | List registered projects with transparent `Healthy`, `Needs Attention`, `Failing`, or `Not Checked` status, recent tests, executions, and activity |
| `GET` | `/api/v1/quality/projects/{project_id}/summary` | Retrieve single-project quality breakdown and contributing checks |
| `GET` | `/api/v1/quality/projects/{project_id}/tools` | Retrieve detected/missing testing, linting, formatting, coverage, and type-checking tools |
| `POST` | `/api/v1/quality/projects/{project_id}/scan` | Force a fresh read-only project tool scan |
| `POST` | `/api/v1/quality/projects/{project_id}/tests/run` | Execute project tests synchronously or `async_run: true` (requires `confirm_custom_command: true` if `custom_command` is set) |
| `GET` | `/api/v1/quality/tests` | List persisted test runs (`?project_id=`, `?status=`, `?search=`, `?limit=`) |
| `GET` | `/api/v1/quality/tests/{run_id}` | Inspect test run counts, bounded redacted stdout/stderr, and failed test findings |
| `POST` | `/api/v1/quality/tests/{run_id}/cancel` | Cancel an active DevStation-owned test subprocess |
| `POST` | `/api/v1/quality/tests/{run_id}/rerun` | Re-run an equivalent historical test configuration |
| `DELETE` | `/api/v1/quality/tests/{run_id}` | Delete a single test history record |
| `DELETE` | `/api/v1/quality/tests` | Clear test execution history (`?project_id=` optional) |
| `GET` | `/api/v1/quality/projects/{project_id}/coverage` | Retrieve latest parsed coverage summary (Coverage.py JSON, Cobertura XML, LCOV, Istanbul summary) with stale check |
| `POST` | `/api/v1/quality/projects/{project_id}/coverage/run` | Execute real coverage collection via installed coverage tool |
| `POST` | `/api/v1/quality/projects/{project_id}/lint/run` | Run installed linter read-only and persist normalized findings |
| `GET` | `/api/v1/quality/projects/{project_id}/findings` | Query normalized lint/type findings (`?check_kind=`, `?tool_name=`, `?severity=`, `?file_path=`, `?search=`) |
| `POST` | `/api/v1/quality/projects/{project_id}/format/check` | Dry-run code formatting check without altering files |
| `POST` | `/api/v1/quality/projects/{project_id}/format/run` | Apply code formatting changes inside project root (`confirm_format: true` required) |
| `POST` | `/api/v1/quality/projects/{project_id}/types/run` | Execute installed type checker (`tsc`, `mypy`, `pyright`, `phpstan`) |
| `GET` | `/api/v1/quality/profiles` | List saved quality profiles |
| `POST` | `/api/v1/quality/profiles` | Create a reusable quality check profile |
| `PATCH` | `/api/v1/quality/profiles/{profile_id}` | Update a quality check profile |
| `DELETE` | `/api/v1/quality/profiles/{profile_id}` | Delete a quality check profile |
| `POST` | `/api/v1/quality/profiles/{profile_id}/run` | Run configured quality checks sequentially (requires `confirm_custom_command: true` if profile defines custom commands) |

---

## 11. Documentation, Code Snippets & Utilities Endpoints (Phase 11)

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/documentation/projects/{project_id}/files` | Discover project Markdown, reference docs, OpenAPI files, and non-secret configs (skipping ignored dirs and `.env`) |
| `GET` | `/api/v1/documentation/projects/{project_id}/tree` | Return nested folder/file documentation tree |
| `POST` | `/api/v1/documentation/projects/{project_id}/refresh` | Re-scan project documentation and update `DocumentationIndex` |
| `GET` | `/api/v1/documentation/projects/{project_id}/search` | Search indexed headings, excerpts, project snippets, and OpenAPI endpoints |
| `GET` | `/api/v1/documentation/search` | Cross-project documentation and snippet keyword search |
| `GET` | `/api/v1/documentation/projects/{project_id}/configurations` | Read-only config & `.env.example` inspector with field explanations |
| `GET` | `/api/v1/documentation/files` | List recent `DocumentationHistory` entries |
| `GET` | `/api/v1/documentation/file` | Safely read text/Markdown file (`?project_id=&path=`, bounded `512 KB`, blocks secrets/binary/traversal) |
| `PUT` | `/api/v1/documentation/file` | Save Markdown document (`confirm_overwrite: true` required if overwriting existing file) |
| `POST` | `/api/v1/documentation/file/create` | Create new Markdown document (`409` if target already exists unless confirmed) |
| `POST` | `/api/v1/documentation/file/preview` | Render GFM Markdown to sanitized HTML |
| `GET` | `/api/v1/documentation/templates` | List editable starter documentation templates |
| `POST` | `/api/v1/documentation/generate/preview` | Preview offline template draft populated with project metadata |
| `POST` | `/api/v1/documentation/generate` | Save generated documentation (`409` if destination exists without `confirm_overwrite: true`) |
| `GET` | `/api/v1/documentation/projects/{project_id}/openapi` | Discover and validate project OpenAPI 3.x specs |
| `POST` | `/api/v1/documentation/openapi/validate` | Validate and inspect pasted OpenAPI 3.x JSON/YAML |
| `GET` | `/api/v1/documentation/openapi/{document_id}` | Inspect OpenAPI endpoints, schemas, auth, and Workbench prefill payloads |
| `GET` | `/api/v1/snippets` | List code snippets (`?language=`, `?tag=`, `?project_id=`, `?favorites_only=`, `?search=`) |
| `GET` | `/api/v1/snippets/export` | Export snippets (`?format=json|markdown`) |
| `POST` | `/api/v1/snippets` | Create a persistent code snippet |
| `GET` | `/api/v1/snippets/{snippet_id}` | Retrieve a single code snippet |
| `PATCH` | `/api/v1/snippets/{snippet_id}` | Update snippet fields or favorite status |
| `DELETE` | `/api/v1/snippets/{snippet_id}` | Delete a code snippet |
| `POST` | `/api/v1/utilities/yaml` | Local PyYAML format, validate, YAML→JSON, or JSON→YAML conversion |
| `POST` | `/api/v1/utilities/hash` | Local cryptographic digest (`md5`, `sha1`, `sha256`, `sha512`) |
| `POST` | `/api/v1/utilities/regex` | Local Python regular expression matcher |
| `POST` | `/api/v1/utilities/jwt/decode` | Decode JWT header & payload structure ONLY (explicitly unverified signature notice) |

---

## 12. Workflow Automation Endpoints (Phase 12)

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/automation/dashboard` | Retrieve workflow counts, scheduler state, recent executions, pending approvals, and upcoming schedules |
| `GET` | `/api/v1/automation/workflows` | List workflows (`?project_id=`, `?enabled=`, `?search=`) |
| `POST` | `/api/v1/automation/workflows` | Create validated workflow with ordered steps, variables, and triggers |
| `GET` | `/api/v1/automation/workflows/{workflow_id}` | Retrieve full workflow configuration (sensitive variables masked) |
| `PUT` | `/api/v1/automation/workflows/{workflow_id}` | Update workflow definition cleanly |
| `DELETE` | `/api/v1/automation/workflows/{workflow_id}` | Delete workflow and encrypted variable secrets |
| `POST` | `/api/v1/automation/workflows/{workflow_id}/duplicate` | Duplicate workflow cleanly without copying active schedules |
| `POST` | `/api/v1/automation/workflows/{workflow_id}/validate` | Validate step actions, variable references, retries, and triggers |
| `POST` | `/api/v1/automation/workflows/{workflow_id}/dry-run` | Preview affected resources, integrations, and approval gates without execution |
| `POST` | `/api/v1/automation/workflows/{workflow_id}/execute` | Execute workflow sequentially (sync or `async_run: true`) |
| `GET` | `/api/v1/automation/executions` | List execution history (`?workflow_id=`, `?status=`, `?limit=`) |
| `GET` | `/api/v1/automation/executions/{execution_id}` | Inspect step-by-step execution status, outputs, exit codes, and approvals |
| `POST` | `/api/v1/automation/executions/{execution_id}/cancel` | Cancel an active/paused execution and expire pending approvals |
| `POST` | `/api/v1/automation/executions/{execution_id}/retry` | Retry a workflow execution as a brand-new execution record |
| `GET` | `/api/v1/automation/actions` | List registered DevStation workflow action types |
| `GET` | `/api/v1/automation/actions/{action_type}/schema` | Retrieve schema and safety flags for one registered action type |
| `GET` | `/api/v1/automation/events` | List supported internal DevStation event trigger subscriptions |
| `POST` | `/api/v1/automation/events/emit` | Dispatch an internal event to matching enabled workflows |
| `GET` | `/api/v1/automation/triggers` | List configured workflow triggers |
| `POST` | `/api/v1/automation/workflows/{workflow_id}/triggers` | Attach a manual, scheduled, or event trigger |
| `PUT` | `/api/v1/automation/triggers/{trigger_id}` | Update trigger settings |
| `DELETE` | `/api/v1/automation/triggers/{trigger_id}` | Remove a trigger |
| `POST` | `/api/v1/automation/triggers/{trigger_id}/enable` | Enable trigger and compute `next_run_at` |
| `POST` | `/api/v1/automation/triggers/{trigger_id}/disable` | Disable trigger cleanly |
| `GET` | `/api/v1/automation/approvals` | List approval requests (`?status=`, `?workflow_id=`) |
| `POST` | `/api/v1/automation/approvals/{approval_id}/approve` | Approve one scoped step and resume execution |
| `POST` | `/api/v1/automation/approvals/{approval_id}/reject` | Reject pending approval and fail execution cleanly |
| `GET` | `/api/v1/automation/templates` | List starter workflow templates |
| `POST` | `/api/v1/automation/templates/{template_id}/install` | Install editable workflow template without auto-running |

---

## 13. Monitoring & Activity Endpoints (`/api/v1/monitoring`)

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/monitoring/dashboard` | Unified telemetry snapshot: system metrics, health, Docker, servers, processes, operational counts, activity, and alerts |
| `GET` | `/api/v1/monitoring/health` | DevStation component self-health report (Agent API, SQLite DB, WebSocket Hub, Scheduler, Collector, Docker, Phase 4 Servers) |
| `GET` | `/api/v1/monitoring/system` | Real-time host CPU (per-core), RAM/Swap, drives, disk I/O, network speeds, and uptime via `psutil` |
| `GET` | `/api/v1/monitoring/system/history` | Recent bounded historical system metric samples (`?limit=`) |
| `POST` | `/api/v1/monitoring/system/sample` | Trigger immediate sampling tick and alert rule evaluation |
| `GET` | `/api/v1/monitoring/processes` | Live filtered/sorted OS process inspector with command sanitization and ownership flags |
| `POST` | `/api/v1/monitoring/processes/{pid}/stop` | Stop ONLY DevStation-owned child processes (`confirm: true`); blocks OS/external PIDs (`403`) |
| `GET` | `/api/v1/monitoring/servers` | Live Phase 4 managed local server status synchronized with SQLite & OS PIDs |
| `GET` | `/api/v1/monitoring/docker` | Docker Engine health, active context, Compose count, and container resource usage |
| `GET` | `/api/v1/monitoring/activity` | Unified paginated operational activity timeline (`?source_module=&severity=&project_id=&status=&search=`) |
| `POST` | `/api/v1/monitoring/activity` | Record a sanitized structured `ActivityEvent` |
| `GET` | `/api/v1/monitoring/alerts` | List active or historical deduplicated alerts (`?include_resolved=&include_dismissed=&severity=`) |
| `POST` | `/api/v1/monitoring/alerts/evaluate` | Evaluate system/Docker alert rules immediately against configured thresholds |
| `POST` | `/api/v1/monitoring/alerts/{alert_id}/read` | Mark alert read/unread |
| `POST` | `/api/v1/monitoring/alerts/{alert_id}/dismiss` | Dismiss alert from active tray |
| `POST` | `/api/v1/monitoring/alerts/{alert_id}/resolve` | Verify underlying condition cleared and resolve alert (`409` if condition remains active) |
| `GET` | `/api/v1/monitoring/preferences` | Read polling intervals, alert thresholds, and retention settings |
| `PUT` | `/api/v1/monitoring/preferences` | Update monitoring thresholds/cadence (`warning < critical` validated) |
| `POST` | `/api/v1/monitoring/retention/run` | Execute retention pruning on old snapshots, activity events, and resolved alerts |

---

## 14. Web Pairing, Authentication, Security & System Operations (`/api/v1`)

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/pairing/initiate` | Desktop creates a single-use 3-minute pairing code (`desktop_only`) |
| `POST` | `/api/v1/pairing/request` | Web client claims pairing code with requested scopes (rate-limited) |
| `GET` | `/api/v1/pairing/status/{challenge_id}` | Poll approval state using `X-Pairing-Claim-Secret` header |
| `GET` | `/api/v1/pairing/pending` | Desktop lists awaiting pairing requests (`desktop_only`) |
| `POST` | `/api/v1/pairing/approve/{challenge_id}` | Desktop approves pairing and optionally narrows scopes (`desktop_only`) |
| `POST` | `/api/v1/pairing/reject/{challenge_id}` | Desktop rejects pairing challenge (`desktop_only`) |
| `POST` | `/api/v1/pairing/exchange` | Single-use exchange returning JWT access token + `HttpOnly` refresh & CSRF cookies |
| `GET` | `/api/v1/auth/session` | Inspect active desktop/paired-web session and effective scopes |
| `POST` | `/api/v1/auth/refresh` | Rotate `HttpOnly` refresh cookie + issue new access JWT (requires `X-CSRF-Token`) |
| `POST` | `/api/v1/auth/logout` | Invalidate current refresh session and clear cookies |
| `GET` | `/api/v1/security/scopes` | List implemented least-privilege DevStation permission scopes |
| `GET` | `/api/v1/security/devices` | Desktop lists all paired browser devices (`desktop_only`) |
| `PUT` | `/api/v1/security/devices/{device_id}/scopes` | Update granted scopes immediately (`desktop_only`) |
| `POST` | `/api/v1/security/devices/{device_id}/revoke` | Revoke device sessions & terminate active WebSockets (`desktop_only`) |
| `GET` / `PUT` | `/api/v1/security/network` | View or configure explicit LAN/origin/auth policy (`desktop_only`) |
| `GET` / `POST` | `/api/v1/system/backups` | List or create verified online SQLite backups (`desktop_only`) |
| `GET` | `/api/v1/system/backups/{backup_id}/verify` | Verify SHA-256 checksum & SQLite `PRAGMA integrity_check` (`desktop_only`) |
| `POST` | `/api/v1/system/backups/{backup_id}/restore` | Verify, capture safety backup, and restore SQLite DB (`confirm_restore: true`, `desktop_only`) |
| `GET` | `/api/v1/system/integrity` | Check active SQLite integrity & schema version (`desktop_only`) |
| `GET` | `/api/v1/system/diagnostics` | Collect version, DB integrity, WebSocket, and redacted log diagnostics |
| `GET` | `/api/v1/system/updates` | Report local release version and manual/HTTPS-manifest update status |

---

## 15. Terminal Workspace, Local Servers, Groups & Ports (Phase 4)

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/terminal` | Workspace snapshot (shells, active sessions, profiles, presets, ConPTY capability notes) |
| `GET` | `/api/v1/terminal/shells` | Probe CMD, Windows PowerShell, PowerShell 7, Git Bash, and WSL distributions |
| `GET` / `POST` | `/api/v1/terminal/sessions` | List or launch ConPTY/piped interactive shell sessions |
| `PATCH` / `DELETE` | `/api/v1/terminal/sessions/{session_uid}` | Rename/update layout or safely terminate & close terminal session |
| `POST` | `/api/v1/terminal/sessions/reorder` | Persist tab sort orders and split group metadata |
| `POST` | `/api/v1/terminal/sessions/{uid}/{resize,input,execute,interrupt}` | Resize PTY window, send raw input, record redacted command execution, or send `SIGINT` |
| `GET` / `DELETE` | `/api/v1/terminal/history` | Search or clear redacted command history |
| `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/terminal/profiles` | Manage saved shell profiles (startup scripts require `startup_approved: true`) |
| `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/terminal/presets` | Manage built-in & custom technology command presets |
| `GET` | `/api/v1/servers/discover` | Read-only discovery of Vite, Next.js, Angular, Express, FastAPI, Django, Flask, Laravel scripts |
| `GET` / `POST` | `/api/v1/servers` | List or register local development servers |
| `GET` / `PATCH` / `DELETE` | `/api/v1/servers/{server_id}` | Inspect, update, or unregister a local server without touching project files |
| `POST` | `/api/v1/servers/{server_id}/{start,stop,restart,health-check}` | Manage server OS process lifecycle (with pre-start port check) & trigger HTTP/HTTPS/TCP probe |
| `GET` | `/api/v1/servers/{server_id}/logs{,/export,/stream}` | Search rotating logs, download `.log` file, or stream via Server-Sent Events |
| `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/server-groups` | Manage dependency-ordered multi-server stacks |
| `POST` | `/api/v1/server-groups/{group_id}/{start,stop}` | Orchestrate ordered dependency startup with readiness waits or group shutdown |
| `GET` | `/api/v1/ports` | List active TCP/UDP listening sockets mapped to processes and registered servers |
| `GET` | `/api/v1/ports/{port}/check` | Diagnose port conflicts without killing external apps and suggest an open alternative port |
| `GET` / `POST` | `/api/v1/processes` / `/api/v1/processes/{pid}/stop` | Inspect processes and stop strictly DevStation-owned processes (`confirm: true`) |

---

## 16. Universal AI Assistant Endpoints (`/api/v1/ai`, Phase 21)

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/ai/providers/types` | List local free engines (`ollama`, `lmstudio`, `llamacpp`), compatible & optional hosted adapters |
| `GET` / `POST` | `/api/v1/ai/providers` | List or register AI providers (DPAPI vault encryption, never auto-defaults paid APIs) |
| `PATCH` / `DELETE` | `/api/v1/ai/providers/{provider_id}` | Update provider settings, priority, or delete provider + vaulted key |
| `POST` | `/api/v1/ai/providers/{provider_id}/test` | Probe provider health, discover live available models & sync `ai_models` |
| `GET` | `/api/v1/ai/engines` / `/api/v1/ai/hardware` | Probe local Ollama/LM Studio/llama.cpp runtimes and CPU/RAM/GPU VRAM metrics |
| `GET` | `/api/v1/ai/models/recommendations` / `/api/v1/ai/models/records` | Conservative hardware-aware local model sizing & discovered model records |
| `POST` | `/api/v1/ai/models/memory-state` | Explicitly load or unload Ollama model memory (`keep_alive`) |
| `GET` | `/api/v1/ai/models` / `/api/v1/ai/models/available` | List discovered models across enabled providers |
| `GET` | `/api/v1/ai/modes` | List all 8 specialized assistant modes |
| `GET` / `PUT` | `/api/v1/ai/settings` | Toggle AI enabled, `offline_mode`, `fallback_enabled`, execution mode & token thresholds |
| `GET` / `POST` | `/api/v1/ai/conversations` | Search/list or create project/workspace-aware AI conversations |
| `GET` / `PATCH` / `DELETE` | `/api/v1/ai/conversations/{id}` | Inspect messages, rename/switch mode/model, or delete a conversation |
| `GET` | `/api/v1/ai/conversations/{id}/export` | Export conversation transcript as Markdown |
| `POST` | `/api/v1/ai/conversations/{id}/messages` | Execute synchronous AI completion with local-first fallback |
| `POST` | `/api/v1/ai/conversations/{id}/stream` | Stream completion chunks over Server-Sent Events |
| `POST` | `/api/v1/ai/conversations/{id}/cancel` | Cancel an active streaming response |
| `GET` / `POST` | `/api/v1/ai/tasks` / `/api/v1/ai/tasks/{id}/{execute,cancel}` | Plan, execute (10-stage lifecycle), resume after approval, or cancel autonomous tasks |
| `GET` / `POST` | `/api/v1/ai/context/projects` / `/api/v1/ai/context/preview` | Inspect and preview secret-redacted project/workspace context |
| `POST` / `GET` | `/api/v1/ai/context/index/{project_id}` / `/api/v1/ai/context/search/{project_id}` | Local `.gitignore`-aware project chunk indexing & search (no paid embeddings) |
| `GET` / `POST` | `/api/v1/ai/tools` / `/api/v1/ai/tools/{tool_id}/execute` | Inspect Level 0–3 tool catalog; execute directly or gate behind approvals |
| `GET` / `PUT` | `/api/v1/ai/permissions` / `/api/v1/ai/permissions/{tool_id}` | Configure per-tool permissions (Level 3 immutable confirmation) |
| `GET` | `/api/v1/ai/executions` | Immutable tool execution audit trail |
| `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/ai/memory` / `/api/v1/ai/memory/{id}` | Scoped user-controlled AI memory (rejects embedded credentials) |
| `GET` / `POST` / `DELETE` | `/api/v1/ai/browser/{status,permissions,action}` | Allowlisted headless Chrome/Edge CDP inspection, screenshots & safe DOM actions |
| `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/ai/integrations{,/software,/{id}/test}` | Probe software connectors (`vscode`, `git`, `docker`, `terminal`, `database`, `browser`) & MCP servers |
| `POST` | `/api/v1/ai/edits/propose` | Generate unified diff preview and create pending file-edit approval request |
| `GET` / `POST` | `/api/v1/ai/approvals` / `/api/v1/ai/approvals/{id}/{approve,reject}` | Review and approve (with pre-write `.bak` backup) or reject pending AI actions |
| `GET` | `/api/v1/ai/usage` / `/api/v1/ai/usage/history` | View token/latency aggregates, monthly limit warnings, and request history |

---

## 17. WebSocket Endpoints

### `WS /ws/v1/events`
Local event channel for real-time agent state updates.
- On connect: sends `{"type": "agent.connected", "version": "1.0.0-rc.1", "timestamp": "..."}`.
- On `"ping"` text frame: replies with `{"type": "pong", "timestamp": "..."}`.

### `WS /ws/v1/terminal/{session_uid}`
Interactive PTY WebSocket bridge for live terminal sessions.
- Requires valid desktop token or paired web client with `terminal.read` (`terminal.execute` required for input/resize/SIGINT frames).
- Emits `terminal.ready`, `output`, `exit`, and `error` JSON frames; accepts `input`, `resize`, `signal`, and `ping` frames.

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
