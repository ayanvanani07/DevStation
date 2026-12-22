# Phase 12: Workflow Automation

## Overview
Phase 12 introduces local-first **Workflow Automation** inside DevStation, connecting Phases 1–3 and 5–11 into validated, repeatable multi-step pipelines with dry-run previews, scoped approval gates, DPAPI-backed secret variables, execution history, and an agent-owned background scheduler.

## Architecture Summary
- **Backend Package (`agent/src/automation/`):**
  - `registry.py`: Allowlisted registry of DevStation workflow actions (rejects arbitrary Python/CLI strings or unregistered action types).
  - `engine.py` & `executor.py`: Sequential step runner with bounded output (`32 KB`/step), limited retries (max 3 on retryable idempotent steps only), timeouts, cancellation, and per-workflow concurrency locks (`MAX_CONCURRENT_EXECUTIONS = 4`).
  - `validator.py`: Pre-execution structural & variable expression check + non-executing `dry-run` preview builder.
  - `variables.py`: Whitelisted `{{project.*}}`, `{{workflow.*}}`, `{{execution.id}}`, `{{vars.*}}`, and `{{steps.<slug>.*}}` substitution with secret redaction across stored outputs and error summaries.
  - `scheduler.py`: Agent-hosted daemon thread (`WorkflowScheduler`) supporting interval, one-time (`once`), and 5-field cron triggers with a 90s grace **skip-missed-runs** restart policy.
  - `approvals.py`: Execution pauses at `Waiting for Approval` for sensitive operations (`git.commit`, `hosting.trigger_deployment`, `docker.compose` `down`, custom commands, or user-flagged steps) until explicitly approved or rejected for that exact step/parameter snapshot.
  - `events.py`: Subscribes to verified internal DevStation events (`quality.run_completed`, `git.action_completed`, `hosting.deployment_updated`, `documentation.saved`, `automation.manual_event`).

## Known Limitations
1. **Phase 4 Gap:** Because Terminal & Local Server Management (Phase 4) is still Planned, workflows cannot auto-launch persistent Phase 4 dev-server daemons yet; `command.run_preset` runs short-lived allowlisted project presets via Phase 10's argument-array runner (`npm_test`, `npm_lint`, `npm_build`, `pytest`, `python_version`, `node_version`).
2. **Notifications:** `notification.emit` records persistent `Activity` entries and broadcasts real-time `/ws/v1/events` messages in-app; external webhook/Slack/email delivery is not implemented.
3. **OS Permissions:** Project commands and tests run under the local Windows user account without OS container sandboxing.

## Troubleshooting
- **Agent Scheduler Inactive:** Verify the local FastAPI agent is running (`http://127.0.0.1:8765/api/v1/health`) and check `scheduler_running` in `GET /api/v1/automation/dashboard`.
- **Execution Stays `Waiting for Approval`:** Open `/automation/approvals` (or query `GET /api/v1/automation/approvals?status=Pending`) to approve or reject the scoped request.
- **Trigger Skipped on Restart:** Overdue schedules older than `90s` advance automatically to their next future interval instead of running stale catch-up backlogs.
