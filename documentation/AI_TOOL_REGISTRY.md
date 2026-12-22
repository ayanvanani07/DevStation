# DevStation — Universal AI Tool Registry Reference

All DevStation AI capabilities are defined in `agent/src/ai/tools_service.py` with explicit schemas, risk levels (`0`–`3`), and reuse of Phases 2–13 services.

## Tool Catalog Summary

| Category | Tool IDs | Risk Levels | Reused Service |
|---|---|---|---|
| **Projects & Filesystem** | `projects.list` (L0), `projects.inspect_structure` (L0), `projects.read_file` (L0), `projects.search` (L0), `files.mkdir` (L1), `files.create` (L2), `files.rename` (L2), `files.delete` (L3) | 0–3 | `project_service`, `path_security` |
| **Terminal** | `terminal.list_sessions` (L0), `terminal.execute` (L2) | 0, 2 | `terminal_service` |
| **Local Servers & Ports** | `servers.list` (L0), `servers.logs` (L0), `servers.ports` (L0), `servers.health_check` (L1), `servers.start` (L2), `servers.stop` (L2) | 0–2 | `server_lifecycle`, `port_service`, `server_log_manager` |
| **Git** | `git.repositories` (L0), `git.status` (L0), `git.diff` (L0), `git.branches` (L0), `git.fetch` (L1), `git.commit` (L2), `git.push` (L3) | 0–3 | `git_service` |
| **Databases** | `databases.list_connections` (L0), `databases.inspect_schema` (L0), `databases.execute_read_query` (L1, strictly blocks writes/DDL) | 0–1 | `database_explorer_service`, `database_query_service` |
| **API Workbench** | `api.list_collections` (L0), `api.execute_saved_request` (L2) | 0, 2 | `api_collection_service`, `api_request_service` |
| **Testing & Automation** | `testing.discover` (L0), `testing.list_runs` (L0), `testing.run_suite` (L2), `automation.list_workflows` (L0), `automation.run_workflow` (L3) | 0, 2, 3 | `quality_detection_service`, `test_runner_service`, `automation_service` |
| **Browser Control** | `/api/v1/ai/browser/action` (`open`, `inspect`, `console_errors`, `screenshot`, `click`, `fill`) | Domain-gated + L2/L3 safeguards | `browser_service` (Chrome/Edge CDP) |
