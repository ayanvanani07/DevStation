# Changelog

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
