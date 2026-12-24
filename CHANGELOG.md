# Changelog

## [1.0.0-rc.2] — Branded Intro & Splash, Universal System Foundation & AI v1.1 (2026-12-24)

### Added & Improved
- **Branded Intro & Startup Splash System (`desktop/splash/`, `frontend/src/components/intro/`):** Added sandboxed Electron startup splash window (`480x320`, `script-src 'self'`, singleton guard, real agent readiness & timeout/error recovery), session-scoped Web intro overlay integrated with existing DevStation motion profiles, `favicon.svg`, and Settings Intro controls.
- **Universal System Intelligence Phase 1 & Version Governance (`agent/src/system/`, `agent/src/versioning/`, Alembic `0016`):** Added `WindowsPlatformAdapter`, `MacOSPlatformAdapter` & `LinuxPlatformAdapter` contracts, `CapabilityRegistry`, centralized `version.json` + `scripts/sync-version.js`, Desktop ↔ Agent compatibility handshake (`/api/v1/system/compatibility`), release channels, and `/system/*` views.

## [1.0.0-rc.1+ui-motion] — UI/UX Performance & Motion Engineering Upgrade (2026-12-23)

### Added & Improved
- **Centralized Motion System (`frontend/src/motion/`):** Integrated `motion` (`MotionConfig`, `AnimatePresence`, `AnimatedPage`, `AnimatedModal`, `AnimatedDrawer`, `AnimatedDropdown`, `AnimatedAccordion`, `AnimatedTabs`, `ToastProvider`, `TopProgressBar` via `nprogress`, `EmptyState` with lazy `dotLottie`, `AnimatedCounter`, and domain skeleton variants).
- **Code Splitting & Bundle Optimization (`App.jsx`, `vite.config.js`):** Lazy-loaded module routes with Rollup vendor chunking, reducing the primary entry JS chunk from `1,354.13 KB` down to `76.91 KB` with zero Vite chunk size warnings.
- **Public Product Showcase (`/showcase`):** Lazy-loaded `GSAP + ScrollTrigger` storytelling route respecting reduced-motion settings and cleaning up contexts cleanly.
- **Runtime Performance:** Consolidated duplicate `/ws/v1/events` WebSockets onto `useLiveEvents.js`, batched terminal fallback updates (`32ms`), cached `nvidia-smi` GPU probing (`15s` TTL), and decoupled Electron window creation from synchronous agent startup blocking.
- **Accessibility:** Added user-selectable `System Default | Reduced | Minimal | Balanced` motion profiles under Settings alongside OS `prefers-reduced-motion` support and Escape/focus-restoring dialogs.

## [1.0.0-rc.1+phase21-universal] — Phase 21 Universal AI: Free, Local-First Developer & Software Control (2026-12-22)

### Added
- **Zero-Mandatory-Paid-API & Local Engine Manager (`agent/src/ai/local_engine_manager.py`, `llamacpp_adapter.py`, `lmstudio`):** Probes Ollama (`11434`), LM Studio (`1234`), and llama.cpp server (`8080`), inspects real host CPU/RAM and NVIDIA GPU VRAM (`nvidia-smi`), gives conservative model sizing guidance (never overstating 4 GB VRAM capacity), supports Ollama memory load/unload (`keep_alive`), and prioritizes local free engines ahead of optional free-tier hosted endpoints with `offline_mode`.
- **10-Stage Autonomous Task Orchestrator (`orchestrator_service.py`):** Structured `AITask` / `AITaskStep` lifecycle (`understand -> classify -> gather_context -> plan -> validate_permissions -> await_approval -> execute -> observe -> verify -> report`) across `Ask`, `Observe`, `Assist`, and `Agent` modes with Beginner/Intermediate/Advanced explanation levels, small-model JSON action protocol fallback, bounded retries, and cancellation.
- **Universal Tool Registry, Risk Levels 0–3, Retrieval & Memory (`tools_service.py`, `retrieval_service.py`, `memory_service.py`):** Expanded toolset across Projects/FS (`files.mkdir`, `files.create`, `files.rename`, `files.delete` with `.bak` backup), Terminal, Servers/Ports, Git, read-only SQL DB queries, API Workbench, Tests, and Automation Workflows with immutable Level 3 confirmation, execution audit log (`ai_tool_executions`), `.gitignore`-aware local project chunk retrieval, and credential-rejecting `AIMemory`.
- **Website CDP Control, Software Connectors & MCP (`browser_service.py`, `integrations_service.py`):** Allowlist-restricted Chrome/Edge CDP inspection/screenshots/safe DOM actions blocking cookies & password fields, real probes for VS Code/Git/Docker/Terminal/DB/Browser, and HTTP/Stdio MCP server tool discovery.
- **Database `0014` & Unified `/assistant/*` UI:** Alembic `0014_universal_ai.py` and dedicated routes `/assistant/tasks`, `/assistant/models`, `/assistant/tools`, `/assistant/permissions`.

## [1.0.0-rc.1+phase21] — Phase 21: Optional & Modular AI Developer Assistant (2026-12-22)

### Added
- **Multi-Provider AI Engine (`agent/src/ai/providers/`):** Modular adapters for local Ollama (`/api/tags`, `/api/chat`), OpenAI, OpenAI-compatible endpoints, Anthropic Claude, and Google Gemini using Windows DPAPI encryption (`secret_vault.py`) for API keys, honest live model discovery, sanitized provider error reporting, SSE streaming, cancellation, and token/latency tracking (`ai_usage_records`).
- **Project-Aware Context, Specialized Modes & Tool Approvals:** Controlled context retrieval across registered projects, workspaces, files, Git diffs, terminal output, local server logs, test results, and docs with secret scanning (`redact_ai_secrets`), `.env`/binary/traversal exclusions, `<untrusted_project_context>` prompt boundaries, 8 specialized modes, read-only inspection tools (`projects.list`, `projects.read_file`, `projects.search`, `git.*`, `servers.list`, `servers.logs`, `tests.recent`, `databases.list_connections`, `api.list_collections`, `automation.list_workflows`), and mandatory human approval gates with unified diff previews + `%USERPROFILE%\.devstation\ai-backups\` backups for file edits and side-effect tools.
- **Database Schema `0013` & Web Scopes:** Alembic `0013_ai_assistant.py` (`ai_provider_configs`, `ai_settings`, `ai_conversations`, `ai_messages`, `ai_usage_records`, `ai_approval_requests`) and Phase 14 paired scopes (`ai.read`, `ai.chat`, `ai.execute`, `ai.manage`).
- **AI Assistant UI (`/assistant*`):** `AssistantWorkspacePage`, `ProvidersPage`, `HistoryUsagePage`, and `AssistantSettingsPage` in monochrome plain CSS with conversation sidebar, context preview modal, approval cards, and privacy toggles.

## [1.0.0-rc.1+phase4] — Phase 4 Completion: Terminal Workspace, Local Servers, Groups & Ports (2026-12-22)

### Added
- **Interactive Terminal Workspace (`/terminal`):** Multi-session ConPTY (`pywinpty`) + `@xterm/xterm` + `@xterm/addon-fit` workspaces streaming over `/ws/v1/terminal/{session_uid}`, Windows shell probing (CMD, Windows PowerShell, PowerShell 7, Git Bash, WSL distros), split layouts, tab rename/reorder, approval-gated terminal profiles, technology presets, and secret-redacted command history.
- **Local Server Manager & Server Groups (`/servers`, `/server-groups`):** Read-only project dev-script discovery, controlled argument-array process launch & tree termination, Alembic `0012` persistence, rotating bounded logs (`2 MB` x 3) + live SSE streaming/export, periodic HTTP/HTTPS/TCP health checks integrated into Phase 13 alerts, and topologically sorted dependency stacks.
- **Ports & Owned Process Controls (`/ports`, `/processes`):** Real listening TCP/UDP socket mapping, non-destructive port conflict checks suggesting free ports, and confirmation-gated stopping strictly restricted to DevStation-owned subprocesses.
- **Project, Workspace & Monitoring Integration:** Live `/api/v1/monitoring/servers` wired to SQLite `LocalServer` state plus Terminal & Server controls embedded in `ProjectDetails` and `WorkspaceDetails`.

## [1.0.0-rc.1] — Phase 15: V1.0 Release Audit, Stabilization & Release Candidate (2026-12-22)

### Fixed
- **UI Card Action Rendering (`DEF-001`):** Fixed `Card.jsx` (`action ?? actions`) so all header action buttons across API Workbench (`Collections`, `Environments`, `History`), Database Management (`DatabasesDashboard`), and Hosting & Deployment (`HostingDashboard`, `HostedProjects`, `HostedProjectDetail`, `Deployments`, `DeploymentDetail`) render and function cleanly.
- **Zero-Scope Pairing Approval (`DEF-002`):** Fixed `pairing_service.py` (`approve_pairing`) so explicitly granting an empty scope array `[]` stays `[]` instead of falling back to `requested_scopes`.
- **Ingress Payload Cap (`DEF-003`):** Added a 10 MB request size limit middleware (`413 Payload Too Large`) in `agent/main.py`.
- **Validation Error Serialization (`DEF-004`):** Fixed `validation_exception_handler` in `agent/src/core/exceptions.py` to stringify Pydantic v2 `ctx` objects cleanly so validator errors return `422` JSON instead of `500 TypeError`.
- **Version Alignment (`DEF-005`):** Synchronized `1.0.0-rc.1` across `package.json`, `frontend/package.json`, `agent/config.py`, `shared/schemas/agent-contract.json`, `Sidebar.jsx`, `useAgentStatus.js`, `desktop/main/ipc/index.js`, and tests.

### Added
- Cross-module V1.0 integration test suite (`agent/tests/test_v1_integration.py`) covering Projects, Git, Quality, Docs, API Workbench, SQLite DBs, Automation, Monitoring, Security, Payload Limits, and `0001 -> 0011` Alembic upgrades.
- Complete release documentation: `V1_RELEASE_AUDIT.md`, `V1_SECURITY_AUDIT.md`, `V1_PERFORMANCE_AUDIT.md`, `V1_UI_UX_AUDIT.md`, `V1_DATABASE_AUDIT.md`, `V1_TEST_REPORT.md`, `DEPENDENCY_AUDIT.md`, `V1_RELEASE_REPORT.md`, `THIRD_PARTY_NOTICES.md`, and `documentation/{ARCHITECTURE,API_REFERENCE,INSTALLATION}.md`.

For earlier phase history (Phases 1–14), see [`documentation/CHANGELOG.md`](./documentation/CHANGELOG.md).
