# DevStation — Project Specification

**Version:** 0.1.0  
**Target Platform:** Windows 11 (initial), cross-platform compatible architecture

---

## 1. Product Vision

DevStation is a local-first, desktop-first Personal Developer Command Center designed to consolidate daily software engineering workflows—without relying on cloud lock-in or mandatory AI services.

### Core Principles
1. Integrate established tools (Git CLI, Docker CLI, database drivers, Python/Node toolchains) rather than reimplementing them.
2. Core functionality works completely offline/locally without AI or paid services.
3. Security and least privilege are built in from Phase 1.
4. No fake metrics, placeholder success states, or simulated results.
5. Modular, phased delivery where each phase is verified before starting the next.

---

## 2. Technology Stack

| Layer | Technologies |
|---|---|
| Desktop Shell | Electron 45, `electron-builder`, `contextBridge`, IPC allowlists |
| Frontend | React 19, Vite 8, JavaScript, React Router v7, Plain CSS, Lucide React, Axios |
| Backend Agent | Python 3.13, FastAPI, Pydantic v2, `pydantic-settings`, SQLAlchemy 2.x, SQLite, WebSockets, `psutil` |
| Testing | Pytest + HTTPX (`TestClient`), Vitest + React Testing Library + jsdom |

---

## 3. Target Module Catalog (Phases 1–15)

1. **Overview Dashboard** *(Phase 1 Active)* — Live agent health, SQLite status, host diagnostics, desktop runtime status, module readiness.
2. **Projects & Workspaces** *(Phase 2)* — Project registration, workspace grouping, technology detection, safe folder opening.
3. **Development Environment Manager** *(Phase 3)* — Runtime/package manager detection (Python, Node.js, npm, Git, Java, Docker).
4. **Terminal & Command Center** *(Phase 4)* — Approved command presets, history, working-directory execution, cancellation.
5. **Local Server Management** *(Phase 4)* — Dev server discovery, managed start/stop/restart, port conflict detection, log streaming.
6. **Git Management** *(Phase 5)* — Branching, status, diff, commit, fetch/pull/push, remotes via Git CLI.
7. **API Workbench** *(Phase 6)* — Request builder, headers, params, auth, collections, environment variables, timing/inspection.
8. **Database Management** *(Phase 7)* — SQLite, PostgreSQL, MySQL connection profiles, schema browser, guarded query editor.
9. **Hosting & Deployment** *(Phase 8)* — Provider connections, project-to-host mapping, deployment triggers and logs.
10. **Docker & DevOps** *(Phase 9)* — Containers, images, Compose discovery, logs, lifecycle actions.
11. **Testing & Code Quality** *(Phase 10)* — Test runners, linters, formatters, execution history.
12. **Documentation & Knowledge** *(Phase 11)* — Project Markdown viewer/editor and technical notes.
13. **Developer Utilities** *(Phase 11)* — JSON, Base64, UUID, timestamp, regex, hash, and URL tools.
14. **System Monitoring** *(Phase 13)* — CPU, RAM, disk, network, processes, agent diagnostics.
15. **Workflow Automation** *(Phase 12)* — Trigger-action pipelines with explicit user approval.
16. **Activity & Notifications** *(Phase 13)* — Operational audit log and system warnings.
17. **Integrations & Settings** *(Phase 14)* — Credentials, pairing, preferences, data management.
18. **Optional AI Assistant** *(Phase 15)* — Strictly optional assistance layer.
