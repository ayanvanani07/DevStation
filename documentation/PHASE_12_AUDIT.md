# Phase 12: Workflow Automation — Audit & Gap Analysis

## 1. Repository Audit Summary

### Implemented & Reusable Services (Phases 1–3 & 5–11)
| Phase | Capability | Exact Existing Service / Module Reused |
|---|---|---|
| Phase 1 & Core | Database persistence, DPAPI secrets vault, redaction, path validation, WebSocket pub/sub, Activity logs | `agent/database/`, `agent/src/utils/secret_vault.py`, `agent/src/utils/path_security.py`, `agent/src/core/ws_events.py`, `agent/src/models/activity.py` |
| Phase 2 | Registered Projects & Workspaces resolution | `agent/src/models/project.py`, `agent/src/models/workspace.py`, `project_service.py` |
| Phase 3 | Development tool & runtime detection | `environment_service.py` (`get_environment_overview`, `get_environment_diagnostics`) |
| Phase 5 | Git repository inspection, status, fetch, pull, approval-gated commit | `git_service.py` (`get_repository_status`, `fetch_repository`, `pull_repository`, `create_commit`) |
| Phase 6 | Saved HTTP API requests + API environments + SSRF/TLS validation | `api_request_service.py` (`execute_saved_request`, `get_saved_request`) |
| Phase 8 | Hosting providers & deployment inspection / approval-gated deploy | `deployment_service.py` (`list_deployments`, `trigger_deployment`) |
| Phase 9 | Docker Engine status, container inspect/logs, Compose inspect & lifecycle (`up`, `stop`, `restart`, `down`) | `docker_environment_service.py`, `docker_container_service.py`, `docker_compose_service.py` |
| Phase 10 | Controlled argument-array command runner, JUnit/pytest test runs, lint, type checks, coverage, quality profiles | `agent/src/integrations/quality/process_manager.py`, `test_runner_service.py`, `lint_service.py`, `type_check_service.py`, `coverage_service.py`, `quality_profile_service.py` |
| Phase 11 | Documentation/config inspection | `configuration_inspection_service.py`, `documentation_discovery_service.py` |

### Architecture Gaps Identified Before Implementation
1. **Phase 4 (Terminal & Local Server Management) Not Yet Implemented:**
   - Verified in `frontend/src/routes/navigation.js`: `terminal` (`phase: 4`) and `servers` (`phase: 4`) still have `implemented: false`, and no `terminal_service` or `local_server_service` exists in `agent/src/services/`.
   - **Adaptation:** Workflow `command` actions reuse Phase 10's existing controlled argument-array process manager (`run_quality_command` + `cancel_managed_run`, `shell=False`) combined with an **approved command preset / validated executable allowlist** scoped strictly to registered project directories (no duplicate process engine and no unrestricted shell API). Actions requiring Phase 4 daemonized dev servers are cleanly omitted/annotated rather than faked.
2. **Activity & Notifications Page (Phase 13) Not Yet Implemented:**
   - Persistent `Activity` rows (`activities` table) and `/ws/v1/events` (`ws_event_hub`) DO exist. Workflow `notification` actions therefore write real audit entries into `activities` and broadcast real-time `automation.notification` / `automation.execution_*` / `automation.approval_requested` events over `/ws/v1/events`.
3. **Background Scheduler:**
   - No background automation scheduler existed yet in `agent/main.py` lifespan. Phase 12 adds a thread-safe `WorkflowScheduler` hosted by the FastAPI agent (running independently of open browser tabs) supporting interval, one-time, and validated 5-field cron schedules with a **skip-missed-runs** restart policy.
4. **Event Triggers:**
   - DevStation currently publishes quality run events on `ws_event_hub` and records deployment/git activities. Phase 12 introduces explicit internal automation event subscriptions (`quality.run_completed`, `git.action_completed`, `hosting.deployment_updated`, `documentation.saved`, `manual.event_test`) emitted only from real DevStation service operations (no unrestricted OS filesystem watcher).
