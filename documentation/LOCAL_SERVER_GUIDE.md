# DevStation Local Server & Server Groups Guide

## Registering & Discovering Servers
1. **Read-Only Project Discovery (`GET /api/v1/servers/discover`):** Scans registered DevStation projects for common stacks without executing any project scripts:
   - **Node.js:** Vite (`5173`), Next.js (`3000`), Angular (`4200`), Express (`3000`), generic `package.json` `dev`/`start`/`serve` scripts
   - **Python:** FastAPI / Uvicorn (`8000`), Django (`8000`), Flask (`5000`)
   - **PHP:** Laravel Artisan (`8000`), built-in PHP server (`8080`)
2. **Manual Registration (`POST /api/v1/servers`):** Configure custom name, project/workspace links, validated working directory, startup command, expected port, host, health check mode (`http`, `https`, `tcp`, `none`), and interval/threshold.

## Server Lifecycle & Logs
- **Start / Stop / Restart (`POST /api/v1/servers/{id}/{start,stop,restart}`):** Executes `startup_command` directly via parsed argument arrays (`shell=False`), checks expected port availability before launching, and registers child PID ownership in `process_monitor`.
- **Crash Detection:** Unexpected non-zero exit transitions the server to `failed`, appends diagnostic output to logs, emits `server.crashed` WebSocket events, and raises a `MonitoringAlert`.
- **Rotating Disk Logs:** Stored per server in `%USERPROFILE%\.devstation\logs\servers\server_<id>.log` (`2 MB` max file size, `3` backups), searchable via `GET /api/v1/servers/{id}/logs`, downloadable via `/logs/export`, and streamable via SSE `/logs/stream`. Clearing the UI view does not erase persisted log files.

## Health Checks & Alerts
- Periodic background `ServerHealthMonitor` probes running servers according to `health_interval_seconds` using `http`, `https`, or `tcp` probes.
- Consecutive failures exceeding `failure_threshold` mark `health_status = "unhealthy"` and trigger a deduplicated monitoring alert; returning to healthy automatically resolves the active alert and emits `server.health.recovered`.

## Server Groups (Dependency Stacks)
- Groups combine multiple `LocalServer` entries with explicit `startup_order`, `depends_on_server_id`, and `wait_for_ready` flags (`/api/v1/server-groups`).
- Circular dependencies are rejected (`400 Bad Request`).
- `POST /api/v1/server-groups/{id}/start` launches dependencies first, waits for readiness, and stops early with clear `started_servers`, `failed_server`, and `skipped_servers` diagnostics if any dependency fails.
