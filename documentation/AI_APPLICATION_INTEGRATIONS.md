# DevStation — Software Application Integrations & MCP Ecosystem

Implemented in `agent/src/ai/integrations_service.py` and exposed under `/assistant/tools` (`/api/v1/ai/integrations*`).

## Built-in Software Application Connectors

DevStation probes and reports real installed binary/service status (never claiming universal compatibility):

| Connector | Detection / Method | Supported Operations | Honest Limitations |
|---|---|---|---|
| **Visual Studio Code** | `code` CLI on PATH | Open workspace/files | No live editor AST access without extension |
| **Git CLI** | `git` binary + Phase 5 `git_service` | Status, diff, branches, history, gated commits/push | Restricted to registered repository roots |
| **Docker CLI** | `docker` CLI + Phase 9 services | List containers, logs, stats | Requires running Docker daemon |
| **Windows Terminal / Shells** | Phase 4 `shell_detector.py` | List shells, open PTY, approved command execution | Commands gated by Level 2 approval |
| **Database Connectors** | Phase 7 `DatabaseConnection` + drivers | Inspect schemas, read-only `SELECT` execution | Writes/DDL blocked for AI queries |
| **Chrome / Edge Browser** | Detected `chrome.exe` / `msedge.exe` CDP | DOM inspection, console errors, screenshots | Strict domain allowlist only |

## MCP (Model Context Protocol) Connectors

- Supports **HTTP JSON-RPC (`mcp_http`)** and **Stdio subprocess (`mcp_stdio`)** registration (`POST /api/v1/ai/integrations`).
- Tool discovery (`tools/list`) stores tool metadata flagged with `"untrusted_external": true` and truncates third-party descriptions to prevent prompt poisoning.
- Every connector can be enabled/disabled or deleted cleanly from `/assistant/tools`.
