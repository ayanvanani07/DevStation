# DevStation — Testing Strategy

---

## 1. Testing Layers

### Backend (`agent/tests/`)
- **Framework:** `pytest` + FastAPI `TestClient` (`httpx`)
- **Isolation:** Each test uses a temporary `tmp_path` SQLite file and log directory via `isolated_env` in `agent/tests/conftest.py` so real user data in `%USERPROFILE%\.devstation` is never touched.
- **Phase 1 Coverage:**
  - `GET /`, `GET /api/v1/health`, `GET /api/v1/version`
  - WebSocket `/ws/v1/events` handshake and ping/pong
  - SQLite initialization, table creation (`app_settings`, `agent_sessions`), and CRUD persistence
  - Default `%USERPROFILE%\.devstation` data directory resolution

- **Phase 2 Coverage (`test_projects.py`, `test_workspaces.py`):**
  - Register project, reject duplicate paths (`409`), reject nonexistent/protected directories (`400`)
  - Read-only technology discovery (`package.json`, `requirements.txt`, `Dockerfile`, `.git`) and `unknown` fallback
  - Project update, favorite toggle, and unregistering without touching physical files
  - Path traversal rejection (`403`) and sensitive file (`.env`) preview blocking (`403`)
  - Git CLI inspection endpoint
  - Workspace creation, many-to-many memberships, duplicate membership rejection (`409`), project removal, and workspace deletion preserving projects

- **Phase 3 Coverage (`test_environment.py`):**
  - Default detector registry completeness and extensibility
  - Mocked subprocess tests for missing executables, valid versions, unrecognized version output, timeouts, and permission errors
  - Multiple Python installations (`python`, `python3`, `py -0p`) and project virtual environments
  - Node.js + version manager detection, Git non-credential config checks, Docker CLI vs daemon states
  - Full `/api/v1/environment*` API endpoints, schema validation, TTL cache vs `/scan`, and unknown tool `404`

- **Phase 5 Coverage (`test_git.py`):**
  - Repository discovery inside registered projects (without duplicates), registration validation, and unregistering preserving disk files
  - `git status --porcelain=v2 --branch -z` parsing, staging, unstaging, unified diff retrieval, and path traversal blocking (`403`)
  - Commit creation validation, history pagination, commit inspection, branch creation/checkout/comparison/delete protection
  - Remote credential redaction, local bare remote `fetch`/`push`/`pull` conflict detection, non-fast-forward rejection, and tag CRUD

- **Phase 6 Coverage (`test_api_workbench.py`):**
  - End-to-end execution of `GET`, `POST`, `PUT`, `PATCH`, `DELETE` against a controlled local test server (`ThreadingHTTPServer`) with query params, headers, JSON bodies, form-urlencoded payloads, redirects, HTML notice checks, and declarative assertions
  - Environment variable resolution (`global < environment < collection`), unresolved variable detection, Windows DPAPI secret storage (`api_secrets`), response masking, and history snapshot redaction
  - SSRF blocking (`169.254.169.254` in all contexts, loopback/private IPs in `remote_web`, DNS rebinding checks), redirect hop limit, mid-redirect SSRF rejection, `2 MB` response truncation, timeout mapping (`504`), and TLS opt-out confirmation
  - Collections, folders, saved request reuse/duplication, history CRUD, and Postman v2.1 / OpenAPI 3.x import preview/commit/export

- **Phase 7 Coverage (`test_databases.py`):**
  - Driver availability checks and missing-driver install hints for PostgreSQL/MySQL
  - SQLite path validation (system paths, bad extensions, missing files), connection test/save/connect/disconnect/delete preserving physical `.db` file
  - Windows DPAPI credential storage (`api_secrets`), credential preservation on edit, and password redaction in errors
  - Temporary SQLite database with tables, views, foreign keys, indexes, NULLs, and BLOBs inspected through `/schemas`, `/tables`, `/tables/{name}`, `/columns`, `/indexes`
  - Paginated `SELECT`, multi-statement blocking, read-only connection blocking, destructive SQL confirmation (`409` -> `confirm_destructive: true`), SQL formatting, history persistence, and saved queries CRUD

- **Phase 8 Coverage (`test_hosting.py`):**
  - Provider capability registry (`vercel`, `netlify`, `github_pages`) and status normalization across all canonical states
  - DPAPI token storage, token redaction on expired `401` errors, rate-limit `429` handling, and non-duplicating sync/import (`MockTransport` against Vercel and GitHub Pages REST API schemas)
  - Confirmation guards (`409`) on deployment triggers, remote config updates, and env-var value replacements, plus explicit `501` handling for unsupported GitHub Pages cancel/logs/env-vars actions

- **Phase 9 Coverage (`test_docker.py`):**
  - Live non-destructive `docker status` diagnostic check verifying real Windows 11 Docker CLI discovery and honest `daemon_stopped` / `running` / `not_installed` state without starting Docker Desktop or mutating resources
  - Identifier validation (rejecting shell/flag injection and invalid image/exec shell values), subprocess timeout mapping (`504`), and sensitive environment variable masking
  - `daemon_stopped` `503` reporting across container/image/volume/network operations and context switch `409` confirmation gating
  - Mocked CLI integration tests covering container lifecycle (`start`/`stop`/`restart`/`pause`/`unpause`/force-remove confirmation), bounded logs, real stats parsing, in-container exec, image pull/inspect/remove, volume permanent data-loss confirmation, network IPAM inspection/removal, and Compose discovery, validation, `up`/`down` confirmation, and logs

- **Phase 10 Coverage (`test_quality.py`):**
  - Controlled Python + pytest fixture integration testing real `pytest` execution, JUnit XML failure parsing, secret redaction in stdout, `Not Checked` → `Failing` → `Healthy` status calculation, re-run, and history filtering/deletion
  - Real async `pytest` subprocess cancellation (`POST /tests/{run_id}/cancel`), path traversal blocking, shell injection rejection, and `409` custom command confirmation gate
  - Verification that config files (`ruff.toml`, `package.json`) without installed executables report `installed: false` and return `400` instead of faking passes
  - Direct parser tests for LCOV, Coverage.py JSON, Cobertura XML, ESLint JSON, and TypeScript (`tsc`) errors, plus mocked JS/TS pipeline covering `format/check` vs confirmed `format/run`, empty-output `Unknown` status handling, and Quality Profile creation & execution

- **Phase 11 Coverage (`test_documentation_utilities.py`):**
  - Documentation discovery respecting default/custom ignored dirs while excluding `.env`, binary files, and oversized docs (`>512 KB`)
  - Path traversal blocking (`400`), `.env` secret read blocking (`403`), config inspector excluding `.env` secrets while parsing `.env.example`, and documentation search excluding secrets
  - Markdown preview XSS sanitization (`<script>`, `javascript:`, external images blocked), offline README template generation with project metadata, and `409` overwrite protection on existing files
  - OpenAPI 3.x validation (rejecting Swagger 2.0 / invalid specs and generating Phase 6 prefill payloads), Code Snippet CRUD/filter/export, and YAML/Hash/Regex/JWT-non-verification server utility endpoints

- **Phase 12 Coverage (`test_automation.py`):**
  - Validation rejecting unregistered actions, unsafe variable expressions (`{{__import__...}}`), and retries on irreversible operations (`hosting.trigger_deployment`)
  - Real end-to-end execution combining Phase 3 `env.check_tools` → Phase 10 real `pytest` (`quality.run_tests`) → Phase 12 `notification.emit` (`Activity`), verifying step output passing, DPAPI secret redaction, non-executing dry-run previews, and history-preserving retries
  - Scoped approval gate workflows (pausing at `Waiting for Approval`, blocking deployment on rejection, resuming safely on explicit approval), async workflow cancellation, custom command shell-injection rejection, and template install without auto-execution
  - Cron validation (`validate_cron_expression`, `compute_next_cron_run`), disabled trigger isolation, missed-run backlog skipping (`tick_once()`), and internal event trigger dispatch (`POST /events/emit`)

- **Phase 13 Coverage (`test_monitoring.py`):**
  - Real `psutil` system resource collection (CPU, RAM, drives, network, host info), graceful degradation when counters raise `PermissionError`, and deterministic snapshot persistence (`/system/sample` & `/system/history`)
  - Command-line secret redaction (`sanitize_command_line`), DevStation-owned PID tracking vs `403` rejection for protected Windows/external processes, `409` confirmation gate, and real owned subprocess stop + activity logging
  - Active Phase 4 local server state (`/monitoring/servers` wired to real `LocalServer` SQLite records), Phase 9 Docker summary & container stats mapping, component health diagnostics, cross-module unified activity pagination & secret redaction, alert deduplication & verified resolution (`409` when still breached), preference ordering validation, retention pruning, and `/ws/v1/events` live WebSocket broadcast
- **Phase 4 Coverage (`test_phase4_terminal_servers.py`):**
  - Windows shell availability probing (`cmd`, `powershell`, `pwsh`, `git_bash`, `wsl`), interactive terminal session create/rename/resize/execute/interrupt/close, unapproved startup-script rejection (`400`), secret redaction in command history, preset CRUD, and `/ws/v1/terminal/{session_uid}` WebSocket stream
  - Read-only project server discovery (Vite + FastAPI), real local HTTP server startup, health check pass, port conflict & ownership tracking, rotating log tailing, `ServerGroup` cycle rejection + dependency-ordered startup/shutdown, crash detection raising `MonitoringAlert`, and security scope/path enforcement

- **Phase 14 Coverage (`test_phase14_security.py`):**
  - Single-use short-lived pairing code lifecycle, expiration (`410`), brute-force locking & rate limits (`429`), premature exchange blocking (`409`), explicit desktop approval with scope narrowing, and replay rejection
  - Mandatory auth (`401`), bad Origin blocking (`403`), desktop-only blocking (`403`), least-privilege scope enforcement & instant scope revocation, CSRF validation & refresh token rotation, WebSocket `?token=` rejection & first-message auth + live WebSocket closure on device revocation
  - SQLite `PRAGMA integrity_check`, online `sqlite3.backup()`, SHA-256 verification, confirmed restore creating automatic pre-restore recovery snapshots, redacted log diagnostics, and honest manual update check

### Frontend (`frontend/src/test/`)
- **Framework:** `vitest` + `@testing-library/react` + `@testing-library/jest-dom` + `jsdom`
- **Phase 1–5 Coverage:**
  - `OverviewPage` rendering with connected agent + SQLite metrics, error/retry states, routing, sidebar toggle (`App.test.jsx`, `agentService.test.js`)
  - `ProjectsPage` & `ProjectDetailsPage` rendering, search, technology filtering, project registration flow, error states, and detail tabs (`Projects.test.jsx`)
  - `WorkspacesPage` & `WorkspaceDetailsPage` creation, adding/removing projects (`Workspaces.test.jsx`)
  - `EnvironmentPage` loading, error/retry, summary cards, search, filters, diagnostics toggle, and manual scan (`Environment.test.jsx`)
  - `GitOverviewPage`, `GitRepositoryPage`, `GitChangesPage`, `GitHistoryPage`, `GitBranchesPage`, `GitRemotesPage`, `GitTagsPage` rendering, `DiffViewer`, error states, and destructive confirmation dialogs (`Git.test.jsx`)
  - `APIWorkbenchPage`, `CollectionsPage`, `EnvironmentsPage`, `HistoryPage`, and `ImportExportPage` rendering, request editing, execution/error states, secret masking, clear-history confirmation, and import preview (`APIWorkbench.test.jsx`)
  - `DatabasesDashboardPage` and `DatabaseWorkspacePage` rendering, test-before-save workflow, explorer inspection, non-auto-executing saved query load, SQL execution + NULL/pagination display, and destructive confirmation dialog (`Databases.test.jsx`)
  - `HostingDashboardPage`, `HostingProvidersPage`, `HostedProjectsPage`, `HostedProjectDetailPage`, `DeploymentsPage`, and `DeploymentDetailPage` rendering, explicit deployment confirmation modal, error states, and disabled unsupported provider actions (`Hosting.test.jsx`)
  - `DockerDashboardPage`, `ContainersPage`, `ContainerDetailPage`, `ImagesPage`, `VolumesPage`, `NetworksPage`, and `ComposePage` rendering, context switch confirmation, running-container force-remove confirmation, redacted env vars, logs/stats/exec terminal, volume permanent deletion confirmation, and Compose `up` confirmation workflow (`Docker.test.jsx`)
  - `QualityDashboardPage`, `ProjectQualityPage`, `TestsWorkspacePage`, `CoverageWorkspacePage`, `AnalysisWorkspacePage`, and `QualityProfilesPage` rendering, detected/missing tool display, formatting `ConfirmDialog`, test failure stack trace rendering, coverage breakdown metrics, analysis findings, and profile execution (`Quality.test.jsx`)
  - `DocumentationDashboardPage`, `DocumentationExplorerPage`, `MarkdownEditorPage` (unsaved indicator + overwrite confirm), `DocumentationGeneratorPage`, `ApiDocumentationViewerPage` (validation + API Workbench handoff), `SnippetsManagerPage`, all 6 dedicated utility pages, plus direct local utility unit assertions (`DocumentationUtilities.test.jsx`)
  - `AutomationDashboardPage`, `WorkflowsListPage` (search & delete confirmation), `WorkflowBuilderPage` (step sequence & dry-run preview), `ExecutionsPage` (step logs), `TemplatesPage`, and `ApprovalsPage` (approve/reject controls) (`Automation.test.jsx`)
  - `MonitoringDashboard`, `SystemMonitor`, `ProcessMonitor` (owned subprocess stop confirmation), `ServerMonitor`, `DockerMonitor`, `ActivityTimeline`, `AlertsPage` (verified alert resolution), and `MonitoringSettings` (`Monitoring.test.jsx`)
  - `TerminalWorkspacePage`, `ServersDashboardPage`, `ServerGroupsPage`, `PortsPage`, and `ProcessesPage` (`Phase4TerminalServers.test.jsx`)
  - Desktop & Web `SettingsPage` (pairing code generation, incoming approval, device revocation confirm, backup restore confirm, browser pairing flow) and `ErrorBoundary` recovery (`SettingsPhase14.test.jsx`), plus Node desktop security tests (`scripts/test-desktop.js`)

### Desktop & End-to-End Verification
- Verify `npm run lint` and `npm run build` succeed with zero errors.
- Verify live FastAPI server startup on `http://127.0.0.1:8765`, live `/api/v1/health` + `/api/v1/version` responses, and Electron launch loading the React UI.

---

## 2. Commands

```cmd
npm test              # Backend + Frontend tests
npm run test:backend  # Pytest suite
npm run test:frontend # Vitest suite
npm run lint          # ESLint check
npm run build         # Vite production bundle
```
