# Unified Activity Timeline

## Overview
The Activity Timeline (`/monitoring/activity` and `/activity`) aggregates operational history across Phases 2–13 into one chronological, searchable, paginated stream without duplicating underlying database records.

## Integrated Sources
| Source Module | Backing Model / Store | Recorded Information |
|---|---|---|
| `monitoring` | `ActivityEvent` | Alerts, managed process stops, manual audit entries |
| Core / Projects / Git / Docs | `Activity` | Project creation, Git fetches/commits, Compose actions, Doc writes |
| `api_workbench` | `ApiRequestHistory` | Method, redacted URL, HTTP status code, duration |
| `database` | `DatabaseQueryHistory` | Connection name, query snippet (redacted), duration, row count |
| `hosting` | `Deployment` | Hosted project, provider, branch, environment, deployment status |
| `quality` | `TestRun`, `QualityExecution` | Test framework/tool, pass/fail totals, duration, exit status |
| `automation` | `AutomationExecution` | Workflow name, trigger source, status, error summary |

## Filtering & Pagination
- Supports filtering by `source_module`, `severity` (`info`, `warning`, `error`, `critical`), `project_id`, `status`, and free-text `search`.
- Server-side pagination (`page`, `page_size` up to 100) prevents loading unbounded records into browser memory.
