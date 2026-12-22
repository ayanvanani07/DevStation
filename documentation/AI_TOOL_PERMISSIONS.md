# DevStation — AI Tool Permissions & Approval Gates

The AI Assistant interacts with DevStation modules strictly through a fixed tool registry (`agent/src/ai/tools_service.py`) and backed-up edit workflow (`agent/src/ai/editing_service.py`). **No AI response can directly invoke an arbitrary shell or write an unapproved file.**

---

## 1. Read-Only Tools (Direct Execution Allowed)

These tools inspect registered DevStation entities only and never modify files or OS processes:

| Tool ID | Category | Parameters | Purpose |
|---|---|---|---|
| `projects.list` | `projects` | `{}` | List registered projects & stacks |
| `projects.read_file` | `projects` | `project_id`, `relative_path` | Read bounded non-secret file inside registered project root (redacts secrets) |
| `projects.search` | `projects` | `project_id`, `query` | Search non-secret text files inside project root (up to 30 matches) |
| `git.status` | `git` | `repository_id` | Inspect working tree status via Phase 5 service |
| `git.diff` | `git` | `repository_id`, `staged` | Inspect bounded Git diff via Phase 5 service |
| `servers.list` | `servers` | `{}` | List registered Phase 4 local servers & status |
| `servers.logs` | `servers` | `server_id`, `limit` | Tail recent bounded logs for a local server |
| `tests.recent` | `testing` | `project_id` (optional) | List recent Phase 10 `TestRun` summaries |
| `databases.list_connections` | `databases` | `{}` | List DB connection metadata (zero credentials) |
| `api.list_collections` | `api` | `{}` | List Phase 6 API Workbench collections |
| `automation.list_workflows` | `automation` | `{}` | List Phase 12 automation workflows |

> Paths targeting `.env`, keys, binary assets, or escaping registered project roots (`../`) are rejected with HTTP `403`.

---

## 2. Side-Effect Tools & File Edits (Mandatory Human Approval)

Calling a side-effect tool or proposing a file edit creates a `pending` `AIApprovalRequest` record (`POST /api/v1/ai/tools/{tool_id}/execute` returns `{"executed": false, "requires_approval": true, "approval": ...}`; `POST /api/v1/ai/edits/propose` stores an exact unified diff preview).

Nothing runs or writes to disk until `POST /api/v1/ai/approvals/{approval_id}/approve` is explicitly called by the user.

| Action / Tool ID | Parameters | Pre-Execution Safeguards |
|---|---|---|
| `files.apply_edit` (`POST /api/v1/ai/edits/propose`) | `project_id`, `relative_path`, `new_content`, `summary` | Blocks `.env`/binary/traversal (`403`), enforces 512 KB cap, generates unified diff preview, writes `.devstation/ai-backups/*.bak` before applying |
| `servers.start` | `server_id` | Reuses Phase 4 `server_lifecycle.start_server` |
| `servers.stop` | `server_id` | Reuses Phase 4 `server_lifecycle.stop_server` |
| `terminal.execute` | `session_uid`, `command` | Reuses Phase 4 `terminal_service.execute_terminal_command` |

All executed actions record an entry in Phase 13 Monitoring Activity (`source_module="ai"`, `event_type="ai.approval.executed"`).
