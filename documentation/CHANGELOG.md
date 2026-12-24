# Changelog

## [1.0.0-rc.2] - 2026-12-24 — Branded Intro & Splash, Universal System Intelligence Phase 1 & AI v1.1

### Added & Updated
- **Desktop Splash & Website Intro System (`desktop/splash/`, `frontend/src/components/intro/`):** Added sandboxed Electron startup splash screen with real agent/renderer readiness tracking, session-scoped Website intro overlay, Settings Intro toggles/replay controls, and IPC module alignment.
- **Universal System Intelligence Phase 1 & Centralized Versioning (`agent/src/system/`, `agent/src/versioning/`, `version.json`):** Added modular platform adapters (`WindowsPlatformAdapter` active + macOS/Linux contracts), capability truth evaluation, Desktop ↔ Agent compatibility handshake, Alembic `0016`, and `/system/*` frontend routes.
- **Version Alignment:** Synchronized `1.0.0-rc.2` across root/frontend manifests, lockfiles, `agent/config.py`, `shared/schemas/agent-contract.json`, Electron IPC/splash fallbacks, and regression suites.

## [1.0.0-rc.1] - 2026-12-22 — V1.0 Release Audit & Stabilization (Phase 15)

### Fixed
- **Card Action Buttons (`DEF-001`):** Fixed `Card.jsx` (`action ?? actions`) so header action buttons in API Workbench, Databases, and Hosting render cleanly.
- **Explicit Empty-Scope Pairing (`DEF-002`):** Fixed `pairing_service.py` so `approved_scopes: []` never falls back to `requested_scopes`.
- **10 MB Payload Cap (`DEF-003`):** Added ingress body size guard returning HTTP `413` in `agent/main.py`.
- **Pydantic Validation JSON (`DEF-004`):** Fixed `validation_exception_handler` so validator `ctx` errors serialize cleanly to JSON `422`.
- **Version Alignment (`DEF-005`):** Synchronized `1.0.0-rc.1` across all manifests, UI footer, agent config, desktop IPC, contract JSON, and tests.

### Added
- `agent/tests/test_v1_integration.py`, `THIRD_PARTY_NOTICES.md`, root `CHANGELOG.md`, and complete V1.0 audit/release suite (`V1_RELEASE_AUDIT.md`, `V1_SECURITY_AUDIT.md`, `V1_PERFORMANCE_AUDIT.md`, `V1_UI_UX_AUDIT.md`, `V1_DATABASE_AUDIT.md`, `V1_TEST_REPORT.md`, `V1_RELEASE_REPORT.md`, `DEPENDENCY_AUDIT.md`, `ARCHITECTURE.md`, `API_REFERENCE.md`, `INSTALLATION.md`).

## [0.2.0 / Phase 14] - 2026-12-22 — Web Pairing & Production Readiness

### Added
- **Database & Migrations (`agent/src/models/security.py`, `agent/alembic/versions/0011_phase14_pairing_security_backup.py`):** Added `PairedDevice`, `PairedSession`, `PairingChallenge`, and `SystemBackupRecord`.
- **Pairing, Authentication & Scopes (`agent/src/security/`, `agent/src/routes/pairing.py`, `auth.py`, `security.py`):** Implemented cryptographic single-use rate-limited pairing challenges requiring explicit desktop approval, HS256 JWT short-lived access tokens (`PyJWT`), rotated hashed `HttpOnly` refresh cookies, double-submit CSRF checks, least-privilege capability scopes revalidated on every call, origin validation, non-desktop SSRF protection in API Workbench, and instant WebSocket revocation via `ws_event_hub.disconnect_device()`.
- **Backup, Integrity, Diagnostics & Updates (`agent/src/services/backup_service.py`, `diagnostics_service.py`, `update_service.py`, `agent/src/routes/system_ops.py`):** Added WAL-safe online `sqlite3.backup()`, SHA-256 checksum & `PRAGMA integrity_check` verification, confirmed restore with automatic pre-restore recovery backups, redacted diagnostics viewer, and honest manual update verification.
- **Desktop Hardening & Windows Packaging (`desktop/`, `scripts/build-agent.py`, `package.json`):** Added runtime CSP headers, per-launch ephemeral `DEVSTATION_DESKTOP_TOKEN`, persistent `desktop.log`, PyInstaller standalone agent bundle (`devstation-agent.exe`), generated monochrome `.ico` asset, and `electron-builder` Windows NSIS installer target (`npm run dist:win`).
- **Frontend (`frontend/src/pages/Settings/`, `frontend/src/components/common/ErrorBoundary.jsx`, `frontend/src/services/authSessionStore.js`):** Added `/settings` (Web Pairing & Devices, Network & Auth Policy, Database Backups, Diagnostics & Updates), automatic HTTP-only silent token refresh, `ErrorBoundary`, and authenticated WebSocket framing (`{"type":"auth"}`).
- **Tests & Docs:** Added `agent/tests/test_phase14_security.py`, `frontend/src/test/SettingsPhase14.test.jsx`, `scripts/test-desktop.js`, `RELEASE_CHECKLIST.md`, `PHASE_14_AUDIT.md`, `WEB_PAIRING.md`, `SECURITY_MODEL.md`, `BACKUP_AND_RECOVERY.md`, `PRODUCTION_DEPLOYMENT.md`, and `WINDOWS_INSTALLATION.md`.

## [Phase 13] - 2026-12-22 — Monitoring & Activity

### Added
- **Database & Migrations (`agent/src/models/monitoring.py`, `agent/alembic/versions/0010_phase13_monitoring_activity.py`):** Added `ActivityEvent`, `MonitoringAlert`, `MonitoringPreference`, and `SystemMetricSnapshot`.
- **Monitoring & Activity Engine (`agent/src/monitoring/`):** Implemented `system_metrics.py` (`psutil` CPU/RAM/disk/network/uptime), `process_monitor.py` (Windows runtime classification, command-line credential sanitization, protected/external PID `403` enforcement, and DevStation-owned subprocess termination), `server_monitor.py` (honest Phase 4-aware server monitor), `docker_monitor.py` (Phase 9 integration), `health_monitor.py`, `activity_service.py` & `event_registry.py` (unified redacted timeline), `alert_service.py` (deduplication and live-verified alert resolution), `retention.py`, and lifespan-managed `collector.py` pushing `/ws/v1/events`.
- **API & Frontend (`agent/src/routes/monitoring.py`, `frontend/src/pages/Monitoring/`):** Implemented `/api/v1/monitoring/*` and `/monitoring`, `/monitoring/system`, `/monitoring/processes`, `/monitoring/servers`, `/monitoring/docker`, `/monitoring/activity`, `/monitoring/alerts`, `/monitoring/settings`, plus `/activity`.
- **Tests & Docs:** Added `agent/tests/test_monitoring.py`, `frontend/src/test/Monitoring.test.jsx`, `documentation/PHASE_13_AUDIT.md`, `PHASE_13_MONITORING_ACTIVITY.md`, `SYSTEM_MONITORING.md`, `ACTIVITY_TIMELINE.md`, `ALERTS_AND_NOTIFICATIONS.md`, and `MONITORING_SECURITY.md`.

### Fixed
- Aligned `docker_monitor.py` container summary and stats extraction cleanly with Phase 9 `DockerStatusSchema` (`cli_available`, `engine_status`, `troubleshooting`) and `ContainerStatsSchema`.

## [Phase 12] - 2026-12-22 — Workflow Automation

### Added
- **Database & Migrations (`agent/src/models/automation.py`, `agent/alembic/versions/0009_phase12_automation.py`):** Added `AutomationWorkflow`, `AutomationStep`, `AutomationTrigger`, `AutomationVariable`, `AutomationExecution`, `AutomationStepExecution`, and `AutomationApproval`.
- **Automation Engine & Actions (`agent/src/automation/`):** Implemented modular workflow registry, validator, non-executing dry-run builder, safe static variable resolver with DPAPI secrets & output redaction, sequential step executor with concurrency caps/retries/cancellation/WS streaming, scoped approval service, cron/interval/one-time `WorkflowScheduler` wired into FastAPI `lifespan` (skipping stale missed runs), internal `WorkflowEventService`, and 18 action adapters reusing Phases 3, 5, 6, 8, 9, 10, and DevStation notifications.
- **API & Frontend (`agent/src/routes/automation.py`, `frontend/src/pages/Automation/`):** Implemented `/api/v1/automation/*` and `/automation`, `/automation/workflows`, `/automation/workflows/new`, `/automation/workflows/:workflowId`, `/automation/executions`, `/automation/executions/:executionId`, `/automation/templates`, and `/automation/approvals`.
- **Tests & Docs:** Added `agent/tests/test_automation.py`, `frontend/src/test/Automation.test.jsx`, `documentation/PHASE_12_AUDIT.md`, `PHASE_12_WORKFLOW_AUTOMATION.md`, `WORKFLOW_BUILDER.md`, `WORKFLOW_ACTIONS.md`, and `WORKFLOW_SECURITY.md`.

### Fixed
- Fixed relative import path to `DocNav.css` in `AutomationNav.jsx`, connected `environment_service.scan()` cleanly in `actions/environment.py`, and satisfied ESLint rules in `WorkflowBuilder.jsx`.

## [Phase 11] - 2026-12-22 — Documentation & Developer Utilities

### Added
- **Database & Migrations (`agent/src/models/documentation.py`, `agent/alembic/versions/0008_phase11_documentation_utilities.py`):** Added `DocumentationHistory`, `CodeSnippet`, `DocumentationTemplate`, and `DocumentationIndex`.
- **Backend Integrations, Services & API (`agent/src/integrations/`, `agent/src/services/`, `agent/src/routes/`):** Implemented safe documentation explorer/search/config inspection, sanitized GFM Markdown previewer & editor with `409` overwrite protection, offline editable doc templates generator, OpenAPI 3.x spec inspector integrated with API Workbench prefill, persistent Code Snippet Manager, and local YAML/Hash/Regex/JWT-decode utility routes.
- **Frontend (`frontend/src/pages/Documentation/`, `Snippets/`, `Utilities/`, `frontend/src/services/`):** Implemented `/documentation/*`, `/snippets/*`, `/utilities/*`, and `/docs` redirect with dedicated local JSON/Encoding/Text/UUID/Timestamp/Cron/Color tools.
- **Tests & Docs:** Added `agent/tests/test_documentation_utilities.py`, `frontend/src/test/DocumentationUtilities.test.jsx`, and `documentation/PHASE_11_DOCUMENTATION_UTILITIES.md`, and updated roadmap, architecture, API, security, and testing docs.

### Fixed
- Updated `localUtilities.js` cron expression field regex to accept stepped wildcard tokens (`*/5`) and removed an unused initializer.

## [Phase 10] - 2026-12-22 — Testing & Code Quality Management

### Added
- **Database & Migrations (`agent/src/models/quality.py`, `agent/alembic/versions/0007_phase10_testing_quality.py`):** Added `TestRun`, `TestFinding`, `CoverageReport`, `QualityFinding`, `QualityProfile`, and `QualityExecution`.
- **Quality Tool Detection, Process Runner & Parsers (`agent/src/integrations/quality/`, `agent/src/core/ws_events.py`):** Implemented read-only tool detection across JavaScript/TypeScript, Python, PHP, Java, Go, and Rust; argument-array subprocess management with `/ws/v1/events` streaming, timeouts, DevStation-owned PID cancellation, secret redaction, and retention bounds; plus JUnit XML, Vitest/Jest JSON, Coverage.py JSON, Cobertura XML, LCOV, ESLint/Ruff/Flake8/Pylint/Clippy/go-vet, and `tsc`/mypy/Pyright/PHPStan parsers.
- **Backend Services & API (`agent/src/routes/quality.py`, `agent/src/services/*`):** Added `/api/v1/quality/*` routes and services for tool discovery/scan, sync & async test execution/cancel/rerun/history, coverage retrieval/execution, lint analysis & findings filtering, confirmation-gated formatting, type checking, reusable quality profiles, and transparent `Healthy` / `Needs Attention` / `Failing` / `Not Checked` dashboard status calculation.
- **Frontend (`frontend/src/pages/Quality/`, `frontend/src/services/qualityService.js`):** Implemented `/quality`, `/quality/projects`, `/quality/projects/:projectId`, `/quality/tests`, `/quality/tests/:runId`, `/quality/coverage`, `/quality/analysis`, `/quality/profiles`, and `/testing` redirect (`QualityDashboardPage`, `ProjectQualityPage`, `TestsWorkspacePage`, `CoverageWorkspacePage`, `AnalysisWorkspacePage`, `QualityProfilesPage`).
- **Tests & Docs:** Added `agent/tests/test_quality.py`, `frontend/src/test/Quality.test.jsx`, and `documentation/PHASE_10_TESTING_CODE_QUALITY.md`, and updated architecture, API, security, roadmap, and testing documentation.

## [Phase 9] - 2026-12-22 — Docker & DevOps Management

### Added
- **Docker CLI & Compose Adapters (`agent/src/integrations/docker/`):** Implemented controlled `subprocess.run(..., shell=False)` integrations (`base.py`, `client.py`, `environment.py`, `container_adapter.py`, `image_adapter.py`, `volume_adapter.py`, `network_adapter.py`, `compose_adapter.py`) with identifier validation, sensitive container env redaction, Windows named-pipe daemon status classification, and read-only Compose file discovery.
- **Backend Services & API (`agent/src/`):** Added `/api/v1/docker/*` routes (`docker.py`), schemas (`docker_schema.py`), and seven services (`docker_environment_service`, `docker_container_service`, `docker_stats_service`, `docker_image_service`, `docker_volume_service`, `docker_network_service`, `docker_compose_service`) with explicit `409` confirmation guards and `activity_logs` auditing.
- **Frontend (`frontend/src/`):** Implemented `/docker`, `/docker/containers`, `/docker/containers/:containerId`, `/docker/images`, `/docker/volumes`, `/docker/networks`, `/docker/compose`, and `/docker/compose/:projectId` (`DockerDashboardPage`, `ContainersPage`, `ContainerDetailPage`, `ImagesPage`, `VolumesPage`, `NetworksPage`, `ComposePage`, `DockerNav`, and `dockerService.js`).
- **Tests & Docs:** Added `agent/tests/test_docker.py`, `frontend/src/test/Docker.test.jsx`, and `documentation/PHASE_9_DOCKER_DEVOPS.md`, and updated architecture, API, security, roadmap, and testing documentation.

### Fixed
- Fixed `<Card action={...}>` prop naming across Phase 9 Docker pages (`Compose`, `ContainerDetail`, `Containers`, `DockerDashboard`, `Images`) so card header controls render and function properly.

## [Phase 8] - 2026-12-22 — Hosting & Deployment Management

### Added
- **Database & Migrations (`agent/alembic/versions/0006_phase8_hosting_deployment.py`):** Added `HostingConnection`, `HostedProject`, `Deployment`, `DeploymentLogReference`, and `EnvironmentVariableReference`.
- **Hosting Provider Adapters (`agent/src/integrations/hosting/`):** Added modular capability-driven adapters for **Vercel**, **Netlify**, and **GitHub Pages** (`base.py`, `registry.py`, `vercel_adapter.py`, `netlify_adapter.py`, `github_pages_adapter.py`) with normalized deployment statuses, HTTPS enforcement, rate-limit handling, and token redaction.
- **Backend Services & API (`agent/src/`):** Implemented `/api/v1/hosting/*` routes for provider capability discovery, DPAPI-encrypted account connections, project sync/import, remote config editing, confirmation-gated deployment triggers, refresh/cancel/logs, and remote env-var management.
- **Frontend (`frontend/src/`):** Added `/hosting`, `/hosting/providers`, `/hosting/projects`, `/hosting/projects/:projectId`, `/hosting/deployments`, and `/hosting/deployments/:deploymentId` (`HostingDashboardPage`, `HostingProvidersPage`, `HostedProjectsPage`, `HostedProjectDetailPage`, `DeploymentsPage`, `DeploymentDetailPage`, `TriggerDeployModal`, `DeploymentStatusBadge`, `hostingService.js`).
- **Tests & Docs:** Added `agent/tests/test_hosting.py`, `frontend/src/test/Hosting.test.jsx`, and `documentation/PHASE_8_HOSTING_DEPLOYMENT.md`.

## [Phase 7] - 2026-12-22 — Database Management

### Added
- **Database & Migrations (`agent/alembic/versions/0005_phase7_database_management.py`):** Added `DatabaseConnection`, `DatabaseQueryHistory`, and `SavedQuery` tables.
- **Database Drivers & Adapters (`agent/src/integrations/databases/`):** Added `SQLiteAdapter`, `PostgreSQLAdapter` (`psycopg[binary]`), `MySQLAdapter` (`PyMySQL`), `registry.py`, SQL single-statement analyzer, destructive verb confirmation gate, read-only session guards, query cancellation, and SQLite path validation.
- **Backend Services & API (`agent/src/`):** Added `/api/v1/databases/*` endpoints for driver status, DPAPI-backed connection CRUD/test/connect/disconnect, schema/table/column/index/FK inspection, paginated SQL execution/cancellation/formatting, history, and folder-organized saved queries.
- **Frontend (`frontend/src/`):** Added `/databases`, `/databases/:connectionId`, and `/databases/:connectionId/query` (`DatabasesDashboardPage`, `DatabaseWorkspacePage`) with `ConnectionFormModal`, `SchemaExplorerTree`, `TableInspectorPanel`, `SqlEditor`, and `QueryResultsViewer` (sort, column resize, cell/row copy, CSV/JSON export, pagination, destructive SQL confirmation).
- **Tests & Docs:** Added `agent/tests/test_databases.py`, `frontend/src/test/Databases.test.jsx`, and `documentation/PHASE_7_DATABASE_MANAGEMENT.md`.

## [Phase 6] - 2026-12-22 — API Workbench & HTTP Request Management

### Added
- **Database (`agent/alembic/versions/0004_phase6_api_workbench.py`):** Added `ApiSecret`, `ApiCollection`, `ApiFolder`, `ApiSavedRequest`, `ApiEnvironment`, `ApiEnvironmentVariable`, and `ApiRequestHistory`.
- **Vault & HTTP Security (`agent/src/utils/secret_vault.py`, `agent/src/integrations/http/`):** Implemented Windows DPAPI credential storage, URL/header/body credential redaction, DNS-rebinding-aware SSRF validation, `remote_web` vs `local_desktop` network separation, bounded redirect loop (`5` hops), `2 MB` response cap, `global < environment < collection` variable resolver, and safe response parser.
- **Backend Services & API (`agent/src/services/`, `agent/src/routes/api_workbench*.py`):** Implemented `/api/v1/api-workbench/*` endpoints for execution, validation, collections, nested folders, saved requests, environments, redacted history (capped to 500 entries), declarative assertions, and Postman v2.1 / OpenAPI 3.x import-export.
- **Desktop IPC (`desktop/`):** Added allowlisted `devstation:dialog:select-files` channel (`window.devstationDesktop.selectFiles()`).
- **Frontend (`frontend/src/`):** Added `/api-workbench`, `/api-workbench/collections/:collectionId`, `/api-workbench/requests/:requestId`, `/api-workbench/environments`, `/api-workbench/history`, and `/api-workbench/import-export` with `APIWorkbenchPage`, `CollectionsPage`, `EnvironmentsPage`, `HistoryPage`, `ImportExportPage`, and modular `components/api-workbench/*`.
- **Tests & Docs:** Added `agent/tests/test_api_workbench.py`, `frontend/src/test/APIWorkbench.test.jsx`, and `documentation/API_WORKBENCH.md`.

## [Phase 5] - 2026-12-22 — Git & Version Control Management

### Added
- **Database (`agent/alembic/versions/0003_phase5_git_repositories.py`):** Added `Repository` model (`repositories` table) linked optionally to `Project`.
- **Git CLI Integration (`agent/src/integrations/git/`):** Added `git_runner.py`, `repository_detector.py`, `status_parser.py` (`--porcelain=v2 --branch -z`), `diff_parser.py`, and `git_errors.py` (ref/remote validators and URL credential redaction).
- **Backend Service & API (`agent/src/`):** Implemented `/api/v1/git/repositories*` endpoints covering discovery, registration, working tree changes, unified diffs, stage/unstage/discard, commits/history, branches/compare, remotes, fetch/pull/push, and tags.
- **Frontend (`frontend/src/`):** Added `/git` and `/git/:repositoryId/*` pages (`GitOverview`, `GitRepository`, `GitChanges`, `GitHistory`, `GitBranches`, `GitRemotes`, `GitTags`), `DiffViewer`, `ChangesList`, `CommitList`, `BranchList`, `RemoteList`, `RepositoryCard`, `GitNavTabs`, and `gitService.js`.
- **Tests & Docs:** Added `agent/tests/test_git.py`, `frontend/src/test/Git.test.jsx`, and `documentation/GIT_VERSION_CONTROL.md`.

## [Phase 3] - 2026-12-22 — Development Environment Manager

### Added
- **Environment Detection Engine (`agent/src/integrations/environment/`):** Modular `DetectorRegistry` with 28 tool detectors across Languages, Package Managers, Version Control, Containers, Code Editors, Build Tools, Databases, and System Utilities.
- **Specialized Probes:** Multi-interpreter Python & project virtualenv discovery (`python_detector.py`), Node.js + version managers (`node_detector.py`), Java (`java_detector.py`), Git non-credential config (`git_detector.py`), Docker CLI vs daemon separation (`docker_detector.py`), PostgreSQL/MySQL/SQLite (`database_detector.py`), VS Code/Cursor/Visual Studio via `vswhere` (`editor_detector.py`), and PowerShell/Windows Terminal (`generic_detector.py`).
- **Environment Service & API (`agent/src/`):** `/api/v1/environment`, `/summary`, `/tools`, `/tools/{tool_id}`, `/scan`, `/diagnostics`, `/python/interpreters`, `/node/versions`, and `/system` with 30s TTL caching.
- **Electron IPC (`desktop/`):** Added HTTPS-only `devstation:shell:open-external` channel (`window.devstationDesktop.openExternalUrl()`).
- **Frontend (`frontend/src/`):** Added `/environment` route, `EnvironmentPage`, `EnvironmentSummary`, `EnvironmentFilters`, `ToolList`, `ToolDetails`, `environmentService.js`, and `useEnvironment.js`.
- **Tests & Docs:** Added `agent/tests/test_environment.py`, `frontend/src/test/Environment.test.jsx`, and `documentation/ENVIRONMENT_MANAGER.md`.

## [Phase 2] - 2026-12-22 — Projects & Workspaces

### Added
- **Alembic Migrations (`agent/alembic/`):** Added `0001_phase1_system_tables` and `0002_phase2_projects_workspaces` with automatic stamping for Phase 1 databases.
- **Database Models (`agent/src/models/`):** Added `Project`, `ProjectTechnology`, `Workspace`, `WorkspaceProject`, and `Activity`.
- **Backend Services & Routes (`agent/src/`):**
  - Read-only project discovery (`discovery_service.py`), Git CLI inspection (`git_service.py`), safe path validation and traversal/secret protection (`path_security.py`), and host folder/editor launching (`system_actions.py`).
  - Full `/api/v1/projects/*` and `/api/v1/workspaces/*` REST endpoints.
- **Electron IPC (`desktop/`):** Added allowlisted `devstation:dialog:select-directory` channel exposed as `window.devstationDesktop.selectDirectory()`.
- **Frontend (`frontend/src/`):** Added `ProjectsPage`, `ProjectDetailsPage`, `WorkspacesPage`, `WorkspaceDetailsPage`, `ProjectFormModal`, `WorkspaceFormModal`, `StructureBrowser`, `ProjectCard`, `ConfirmDialog`, and `Modal`.
- **Tests:** Added backend (`test_projects.py`, `test_workspaces.py`) and frontend (`Projects.test.jsx`, `Workspaces.test.jsx`) test suites.

## [0.1.0] - 2026-12-22 — Phase 1: Foundation and Application Shell

### Added
- **Repository Hygiene:** Added root `.gitignore`, `README.md`, `shared/schemas/agent-contract.json`, and removed stray empty setup folders (`--`, `--template`, `create`, `react`, `testsnpm`, `vite@latest`).
- **Backend Agent (`agent/`):**
  - FastAPI application (`main.py`), `pydantic-settings` config (`config.py`), structured logging with token redaction, and centralized exception handling.
  - `/api/v1/health`, `/api/v1/version`, `/`, and `/ws/v1/events` WebSocket handshake.
  - SQLAlchemy 2.x + SQLite foundation (`database/`) storing data in `%USERPROFILE%\.devstation\devstation.db` with `AppSetting` and `AgentSession` models.
  - Pytest suite (`agent/tests/`) covering endpoints, WebSocket, and SQLite initialization.
- **Desktop Shell (`desktop/` & `scripts/`):**
  - Electron main entrypoint, hardened `BrowserWindow` (`contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`), strict IPC allowlist, and `AgentManager` lifecycle handler.
  - Preload bridge exposing `window.devstationDesktop`.
  - `scripts/launch-electron.js` launcher clearing `ELECTRON_RUN_AS_NODE` for reliable startup from IDE integrated terminals.
- **Frontend (`frontend/`):**
  - Dark monochrome CSS design system (`styles/tokens.css`, `styles/global.css`), reusable UI primitives (`Card`, `Button`, `Badge`, `StatusIndicator`), collapsible `Sidebar`, `Header`, and `AppShell`.
  - Centralized Axios API client (`services/apiClient.js`, `services/agentService.js`) and `useAgentStatus` hook with live health, loading, error, and retry states.
  - Vitest + React Testing Library test suite (`frontend/src/test/`).
- **Documentation (`documentation/`):** Complete Phase 1 documentation suite (`PROJECT_AUDIT.md`, `PROJECT_SPECIFICATION.md`, `PROJECT_ARCHITECTURE.md`, `DATABASE_DESIGN.md`, `API_DOCUMENTATION.md`, `SECURITY_GUIDELINES.md`, `UI_UX_GUIDELINES.md`, `DEVELOPMENT_ROADMAP.md`, `TESTING_STRATEGY.md`, `CHANGELOG.md`).
