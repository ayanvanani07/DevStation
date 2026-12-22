# Alerts & Notifications Lifecycle

## Rule Evaluation & Deduplication
`evaluate_alert_conditions()` checks live system metrics and Docker availability against `MonitoringPreference` thresholds:
- **CPU (`system:cpu_high`):** Warning at `cpu_warning_threshold` (default 85%), Critical at `cpu_critical_threshold` (default 95%).
- **Memory (`system:memory_high`):** Warning at `memory_warning_threshold` (default 85%), Critical at `memory_critical_threshold` (default 95%).
- **Disk (`system:disk_high`):** Warning at `disk_warning_threshold` (default 88%), Critical at `disk_critical_threshold` (default 95%).
- **Docker (`docker:daemon_stopped`):** Warning when Docker CLI is installed but the Docker Engine daemon is unreachable.

Duplicate active alerts sharing a `dedupe_key` increment `occurrence_count` and update `last_seen_at` rather than flooding the tray.

## Lifecycle Actions
1. **Mark Read / Unread:** `POST /api/v1/monitoring/alerts/{id}/read`
2. **Dismiss:** `POST /api/v1/monitoring/alerts/{id}/dismiss` (hides from default active tray without faking resolution)
3. **Verify & Resolve:** `POST /api/v1/monitoring/alerts/{id}/resolve` re-evaluates the underlying metric or Docker status; returns **HTTP 409 Conflict** if the problem condition is still active. Conditions that clear automatically during polling also auto-resolve and broadcast via WebSocket (`monitoring.alert`).
