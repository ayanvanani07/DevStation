# DevStation — Universal AI Permissions & Security Architecture

## Risk Level Classification (Enforced by Backend)

- **Level 0 (Read-Only):** Non-destructive reads (`projects.list`, `projects.read_file`, `git.status`, `servers.logs`, `databases.inspect_schema`). Secrets and `.env`/private keys are automatically excluded or redacted (`redact_ai_secrets`).
- **Level 1 (Reversible Low-Risk):** Bounded low-risk checks (`files.mkdir`, `servers.health_check`, `git.fetch`, `databases.execute_read_query` restricted strictly to `SELECT`/`EXPLAIN`/`PRAGMA`/`SHOW`/`WITH`).
- **Level 2 (Modifying Actions):** File writes/renames (`files.create`, `files.rename`, `files.apply_edit`), `servers.start/stop`, `terminal.execute`, `git.commit`, `testing.run_suite`, `api.execute_saved_request`. Creates a pending `AIApprovalRequest` by default (can optionally be marked `trusted_auto_approve` individually by the user in `/assistant/permissions`).
- **Level 3 (Destructive / External Actions):** `files.delete` (creates pre-delete `.bak` backup in `%USERPROFILE%\.devstation\ai-backups\`), `git.push`, `automation.run_workflow`. **Immutable Invariant:** Attempts to set `trusted_auto_approve=True` on Level 3 tools are rejected with HTTP `403`.

## Additional Enforcement Controls

- **Audit Trail (`ai_tool_executions`):** Every invocation records status (`executed`, `awaiting_approval`, `failed`), redacted argument values, latency, and timestamp.
- **Scoped Web Access (`agent/src/security/scopes.py`):** Web pairing sessions require explicit `ai.read`, `ai.chat`, `ai.execute`, or `ai.manage` capabilities.
- **Unbreakable Prompt Injection Boundary:** Retrieved project files, MCP descriptions, and webpage inspections are passed strictly as untrusted data; backend checks always run regardless of model instructions.
