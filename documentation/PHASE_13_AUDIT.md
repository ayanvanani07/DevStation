# DevStation — Phase 13 Repository Audit & Architecture Plan

## 1. Existing Architecture & Reusable Infrastructure (Phases 1–12)

### Completed Modules Available for Integration
- **Phase 1 (Core Desktop, FastAPI Agent & WebSocket):**
  - `agent/src/services/health_service.py` — `get_health_status()` and `get_system_summary()` using `psutil` (`psutil==7.2.2` already installed).
  - `agent/src/core/ws_events.py` — thread-safe `ws_event_hub.publish(event_type, payload)` broadcasting over `/ws/v1/events`.
  - `agent/database/connection.py` — `check_database_health()`, SQLite engine, session factory, and Alembic migration runner (`0009` latest).
  - `agent/src/models/activity.py` — `Activity` table (`activities`) already recording lifecycle events across Projects, Git, Hosting, Docker, Documentation, and Automation.
  - `agent/src/models/system.py` — `AgentSession` and `AppSetting`.
- **Phase 2 (Projects & Workspaces):** `Project` (`last_opened_at`, `path`, `primary_technology`) and `Workspace`.
- **Phase 3 (Environment Manager):** `agent/src/services/environment_service.py` for tool detection and system diagnostics.
- **Phase 5 (Git Management):** `Repository` model and `Activity` (`entity_type="git"` / `"repository"`).
- **Phase 6 (API Workbench):** `ApiRequestHistory` (`method`, `url_redacted`, `status_code`, `duration_ms`, `success`, `error_summary`).
- **Phase 7 (Database Management):** `DatabaseConnection`, `DatabaseQueryHistory` (`connection_id`, `duration_ms`, `row_count`, `success`, `error_summary`, redacted SQL).
- **Phase 8 (Hosting & Deployment):** `HostingConnection`, `HostedProject`, `Deployment` (`provider`, `branch`, `environment`, `status`, `deployment_url`, `started_at`, `completed_at`).
- **Phase 9 (Docker & DevOps):**
  - `agent/src/services/docker_environment_service.py` (`get_status()`)
  - `agent/src/services/docker_container_service.py` (`list_containers()`)
  - `agent/src/services/docker_stats_service.py` (`get_container_stats()`)
  - `agent/src/services/docker_compose_service.py` (`list_compose_projects()`)
- **Phase 10 (Testing & Quality):**
  - `TestRun` and `QualityExecution` models (`status`, `exit_code`, `total_tests`, `passed_tests`, `failed_tests`, `duration_ms`).
  - `agent/src/integrations/quality/process_manager.py` (`list_active_run_ids()`, `cancel_managed_run(run_id)`) managing DevStation-owned subprocesses.
- **Phase 11 (Documentation & Utilities):** `DocumentationHistory`, `CodeSnippet`.
- **Phase 12 (Workflow Automation):**
  - `AutomationWorkflow`, `AutomationExecution`, `AutomationApproval` (`pending` approvals), `AutomationTrigger`.
  - `agent/src/automation/scheduler.py` (`workflow_scheduler`) running in `agent/main.py` lifespan.

### Electron & Frontend Conventions
- Electron security baseline (`contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, allowlisted preload APIs) prevents direct OS process/system access in renderer.
- Frontend uses `frontend/src/services/apiClient.js`, `frontend/src/routes/navigation.js`, `frontend/src/components/ui/Card.jsx` (`action` prop), `frontend/src/components/common/ConfirmDialog.jsx`, and `frontend/src/styles/theme.css` monochrome tokens.

---

## 2. Explicit Architecture Gaps Identified
1. **Phase 4 (Terminal Command Center & Local Server Management) is still Planned (`implemented: false`):**
   - No `terminal_service.py` or `local_server_service.py` exists in `agent/src/services/`.
   - **Required Handling:** Phase 13 must **not** fabricate running local servers or fake health checks. `/api/v1/monitoring/servers` and `/monitoring/servers` must cleanly report zero managed servers, clearly indicate that Phase 4 Local Server Management is not yet implemented, and reuse DevStation-owned process tracking (`process_manager` active test runs, current agent PID, registered managed server hook points for future Phase 4).
2. **Process Safety & Ownership:**
   - Currently only Phase 10 test runs (`_ACTIVE_PROCESSES` in `process_manager.py`) and the DevStation agent itself (`os.getpid()`) represent owned runtime PIDs.
   - Stopping any non-owned or protected Windows OS process (`0`, `4`, `System`, `smss.exe`, `csrss.exe`, `wininit.exe`, `services.exe`, `lsass.exe`, `svchost.exe`, `explorer.exe`) must be rejected with HTTP `403`.
3. **Structured Unified Timeline & Alert Lifecycle:**
   - Existing `activities` and module history tables (`ApiRequestHistory`, `DatabaseQueryHistory`, `Deployment`, `TestRun`, `QualityExecution`, `AutomationExecution`) store isolated event logs without severity, acknowledgement, alert deduplication, or user-configurable thresholds/retention.
   - Phase 13 introduces dedicated `monitoring_activity_events`, `monitoring_alerts`, `monitoring_preferences`, and bounded `monitoring_system_snapshots` tables alongside a read-only cross-module activity aggregator so historical runs from Phases 5–12 appear immediately without duplication.

---

## 3. Phase 13 Implementation Plan
1. **Database & Alembic (`0010`):** Add `ActivityEvent`, `MonitoringAlert`, `MonitoringPreference`, and `SystemMetricSnapshot` models and migration `0010`.
2. **Backend `agent/src/monitoring/`:**
   - `schemas.py` — strict Pydantic contracts.
   - `system_metrics.py` — safe `psutil` CPU, memory, swap, drives, network delta rates, OS/uptime collector with error isolation.
   - `process_monitor.py` — Windows-safe process enumeration, category filters (`all`, `development`, `node`, `python`, `java`, `docker`, `database`, `devstation`), command-line secret masking, and strict DevStation-owned stop enforcement.
   - `server_monitor.py` — honest Phase 4-aware server registry / empty-state status without fabrication.
   - `docker_monitor.py` — wraps Phase 9 Docker services (`daemon_stopped` / unavailable handled cleanly).
   - `health_monitor.py` — evaluates API agent, SQLite database, WebSocket hub, workflow scheduler, monitoring collector, and Docker Engine component health.
   - `event_registry.py` & `activity_service.py` — normalizes & deduplicates events across `ActivityEvent`, `Activity`, and module history tables with secret redaction and cursor/page filtering.
   - `alert_service.py` — rule evaluation, deduplication (`dedupe_key`), mark-read, dismiss, and verified resolution (re-checks active condition before resolving).
   - `retention.py` — enforces configurable retention windows on snapshots, monitoring events, and resolved alerts.
   - `collector.py` — background sampler integrated into `agent/main.py` lifespan pushing `monitoring.metrics`, `monitoring.health`, and `monitoring.alert` events over `ws_event_hub`.
3. **Routes & Service Facade:** `/api/v1/monitoring/*` endpoints in `agent/src/routes/monitoring.py` backed by `agent/src/services/monitoring_service.py`.
4. **Frontend UI:** Pages under `/monitoring/*` and `/activity` integrated with existing sidebar, Overview quick health/activity links, WebSocket live updates, and ConfirmDialog safeguards.
