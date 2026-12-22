# Workflow Builder & Triggers Guide

## Creating & Editing Workflows
Navigate to **Automation → Builder** (`/automation/workflows/new` or `/automation/workflows/:workflowId`).

1. **Metadata & Scope:** Provide a unique name, optional description, and optional registered Project / Workspace association (`project_id`, `workspace_id`).
2. **Ordered Steps:** Add, reorder, enable/disable, or remove steps in a vertical execution pipeline:
   - **Action Type:** Pick from registered DevStation categories (`env`, `command`, `git`, `api`, `docker`, `quality`, `hosting`, `notification`).
   - **Configuration (JSON):** Action parameters supporting safe `{{...}}` placeholders.
   - **Execution Controls:** Configure `timeout_seconds` (`5–900s`), `continue_on_failure`, `requires_approval`, and bounded retries (`max_retries` up to `3`, permitted only on retry-safe actions).
3. **Variables:** Add `text`, `number`, `boolean`, or DPAPI-encrypted `Secret` (`is_sensitive: true`) variables. Secret values are masked (`••••••••`) in API payloads and scrubbed from step logs.
4. **Validation & Dry Run:** Always run **Validate** or **Dry Run** (`POST /api/v1/automation/workflows/{id}/dry-run`) to inspect required integrations and approval gates before executing.

## Starter Templates (`/automation/templates`)
- **Quality Check:** `quality.run_lint` → `quality.run_typecheck` → `quality.run_tests` → `quality.run_coverage`.
- **Pre-Commit Checks:** `git.status` → `quality.run_lint` → `quality.run_tests` → `notification.emit`.
- **Start Local Development Stack:** `docker.status` → `docker.compose` (`inspect`) → `docker.compose` (`up`) → `docker.compose` (`inspect`).
- **Build and Verify:** `env.check_tools` → `quality.run_tests` → `command.run_preset` (`npm_build`) → `notification.emit`.
- **Deployment Preparation:** `quality.run_tests` → `git.status` → `hosting.deployment_status` → `hosting.trigger_deployment` (approval required).
- **Development Environment Audit:** `env.check_tools` → `notification.emit`.

Installing a template creates an editable workflow and **never** executes it automatically.

## Triggers & Scheduling
- **Manual:** Execute from Dashboard, Workflow List, or Builder (`POST /workflows/{id}/execute`).
- **Interval / Cron / One-Time (`once`):** Managed by the DevStation agent scheduler (`WorkflowScheduler`). Cron expressions require 5 standard fields (`minute hour day month weekday`, e.g. `*/15 * * * 1-5`). Disabled schedules never run; missed runs older than `90s` are skipped forward on restart.
- **Event Triggers:** Subscribe explicitly to `quality.run_completed`, `git.action_completed`, `hosting.deployment_updated`, `documentation.saved`, or `automation.manual_event`.
