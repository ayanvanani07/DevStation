# DevStation Phase 13 — Monitoring & Activity

## Overview
Phase 13 introduces a unified **Monitoring & Activity** layer across DevStation, combining real Windows host metrics (`psutil`), controlled DevStation-owned process management, Docker monitoring integration, component health checks, cross-module activity aggregation, deduplicated threshold alerting, and WebSocket live updates.

## Architecture Summary
- **Backend Models & Migration (`0010`):** `ActivityEvent` (`monitoring_activity_events`), `MonitoringAlert` (`monitoring_alerts`), `MonitoringPreference` (`monitoring_preferences`), and `SystemMetricSnapshot` (`monitoring_system_snapshots`).
- **Backend Monitoring Engine (`agent/src/monitoring/`):**
  - `system_metrics.py` — CPU (per-core, logical/physical, frequency), RAM/Swap, drive storage, disk I/O, network upload/download throughput, and OS uptime.
  - `process_monitor.py` — Windows process classification (`node`, `python`, `java`, `docker`, `database`, `development`, `devstation`), command-line secret masking, project path matching, and safe DevStation-owned stop enforcement.
  - `server_monitor.py` — Honest Phase 4-aware local server monitor (reports `phase4_implemented: false` and empty server list rather than fabricating local servers).
  - `docker_monitor.py` — Reuses Phase 9 Docker environment, container, stats, and Compose services.
  - `health_monitor.py` — Live component health for Agent API, SQLite Database, WebSocket Hub, Workflow Scheduler, Monitoring Collector, Docker Engine, and Phase 4 Local Servers.
  - `activity_service.py` & `event_registry.py` — Unified chronological timeline across `ActivityEvent`, `Activity`, `ApiRequestHistory`, `DatabaseQueryHistory`, `Deployment`, `TestRun`, `QualityExecution`, and `AutomationExecution`.
  - `alert_service.py` — Deduplicated rule evaluation (`dedupe_key`), occurrence counters, read/dismiss controls, and live condition re-verification before resolution (`409` if condition remains breached).
  - `retention.py` & `collector.py` — Periodic background collector bound to `agent/main.py` lifespan broadcasting `monitoring.metrics`, `monitoring.alert`, and `monitoring.activity` over `/ws/v1/events`.
- **Frontend Workspace (`/monitoring/*` and `/activity`):**
  - `MonitoringDashboard`, `SystemMonitor`, `ProcessMonitor`, `ServerMonitor`, `DockerMonitor`, `ActivityTimeline`, `AlertsPage`, and `MonitoringSettings`.
