# DevStation Universal System Intelligence — Repository Audit

**Audit Date:** 2026-12-23  
**Baseline Audited:** `1.0.0-rc.1` (with uncommitted AI Assistant v1.1 changes and Alembic revision `0015`)  
**Host Platform During Audit:** Windows 11 (`x64`)

---

## 1. Executive Summary

DevStation is a local-first Electron + React + FastAPI + SQLite developer command center originally built with Windows 11 as the primary runtime target. While much of the core FastAPI business logic, SQLite/SQLAlchemy persistence, API Workbench, Git CLI integration, and database drivers are inherently cross-platform Python, OS assumptions exist across five concrete boundaries:

1. **Terminal & Shell Management** (`winpty` / ConPTY and Windows shell probes)
2. **Secret Storage** (`Windows DPAPI` via `ctypes.windll.crypt32`)
3. **Environment, Browser, GPU & System Action Detection** (`%LOCALAPPDATA%`, `%ProgramFiles%`, `explorer.exe`, Chrome/Edge Windows paths, `nvidia-smi`)
4. **Electron & Packaging Lifecycle** (`devstation-agent.exe`, `venv/Scripts/python.exe`, `taskkill`, NSIS installer scripts, `build/icon.ico`)
5. **Version & Schema Tracking Fragmentation** (duplicate hardcoded version strings across desktop, agent, frontend, and stale `schema_version = "0014"` despite Alembic `0015`)

This audit catalogs the exact files and discrepancies observed so the Universal System Intelligence expansion can introduce a clean cross-platform abstraction layer and centralized version/update architecture without breaking the existing Windows build.

---

## 2. Windows-Specific & Platform-Coupled Code Inventory

| Area | File Path | Observed Dependency / Assumption | Cross-Platform Impact |
|---|---|---|---|
| **Python Runtime Deps** | `agent/requirements.txt` | `pywinpty==3.1.2; sys_platform == "win32"` | Already platform-guarded for pip install; POSIX needs `pty`/`termios` adapter. |
| **Secret Vault** | `agent/src/utils/secret_vault.py` | Uses `ctypes.windll.crypt32` (`CryptProtectData` / `CryptUnprotectData`), non-Windows falls back to raw base64 (`scheme = "b64"`). | Production macOS/Linux require native OS keychain adapters (`SecKeychain` / Secret Service) or explicit strong encryption warning rather than unencrypted base64. |
| **Terminal PTY Session** | `agent/src/terminal/pty_session.py` | Imports `winpty.PtyProcess` with piped fallback; `_SAFE_ENV_KEYS` is Windows-centric (`COMSPEC`, `APPDATA`, `USERPROFILE`, `WINDIR`). | POSIX needs `SHELL`, `LANG`, `XDG_*` env passthrough and POSIX `pty` support. |
| **Shell Detector** | `agent/src/terminal/shell_detector.py` | Detects `cmd.exe`, `powershell.exe`, `pwsh.exe`, Git Bash, and `wsl.exe` with UTF-16LE handling and Windows paths. | Needs macOS/Linux `zsh`, `bash`, `fish`, `sh`, and `/etc/shells` probes. |
| **Environment Detectors** | `agent/src/integrations/environment/registry.py`, `editor_detector.py`, `node_detector.py`, `python_detector.py`, `generic_detector.py` | Uses `%ProgramFiles%`, `%LOCALAPPDATA%`, `%USERPROFILE%`, `vswhere`, `.exe`/`.cmd` fallback paths, and `WindowsTerminalDetector`. | Non-Windows probes need `/usr/local`, `/opt/homebrew`, `~/.nvm`, `.app` bundles cleanly separated into platform adapters. |
| **Docker CLI Fallback** | `agent/src/integrations/docker/client.py` | `%ProgramFiles%\Docker\Docker\resources\bin\docker.exe`. | macOS (`/Applications/Docker.app/...`) and Linux (`/usr/bin/docker`, daemon socket permissions) differ. |
| **System Actions** | `agent/src/services/system_actions.py` | Launches `explorer.exe` for folder open and checks `%LOCALAPPDATA%`/`%ProgramFiles%` for IDEs. | Needs macOS `open` and Linux `xdg-open` plus app bundle/desktop entry lookup. |
| **Local AI GPU Probe** | `agent/src/ai/local_engine_manager.py` | Uses `nvidia-smi` only and disk drive fallback `"C:\\"`. | Needs Apple Silicon Unified Memory / Metal awareness, Linux sysfs/rocm-smi/vulkan detection, and OS-safe disk anchors. |
| **Browser Automation** | `agent/src/ai/browser_service.py` | Hardcodes `C:\Program Files\...\chrome.exe` and `msedge.exe` before `shutil.which`. | Needs macOS `.app` binary paths and Linux `chromium`/`google-chrome` lookup. |
| **Process & Port Monitors** | `agent/src/monitoring/process_monitor.py`, `agent/src/servers/port_service.py` | Protected process sets list Windows services (`svchost.exe`, `lsass.exe`, `csrss.exe`, `dwm.exe`) and `.exe` names. | POSIX equivalents (`launchd`, `systemd`, `init`, PID 1) should be protected cleanly per OS. |
| **Path Security** | `agent/src/utils/path_security.py` | Checks `SystemRoot`, `WINDIR`, `ProgramFiles`, `ProgramData` alongside POSIX `/bin`, `/usr`, `/System`, `/Library`. | Already includes POSIX baseline paths; needs macOS/Linux `/opt`, `/Applications`, `/private/etc` hardening cleanly tested. |
| **Electron Lifecycle** | `desktop/main/agentManager.js`, `desktop/main/window.js` | Selects `devstation-agent.exe` vs `devstation-agent`, `venv/Scripts/python.exe` vs `venv/bin/python`, `taskkill /T /F` on Win32 vs `SIGTERM`, `build/icon.ico`. | Needs `build/icon.icns` / `.png` handling and unified cross-platform bundle/installer pipeline. |
| **PyInstaller Build Script** | `scripts/build-agent.py` | Expects `--icon build/icon.ico` and `dist/devstation-agent/devstation-agent.exe` with Windows `;` `--add-data` separator. | Needs `os.pathsep` for `--add-data` and OS-specific binary extension/icon selection. |

---

## 3. Version Management & Compatibility Gaps

Inspection across the codebase revealed the following version & update gaps:

1. **Duplicate Version Constants:** `1.0.0-rc.1` is duplicated independently across:
   - `package.json` (`"version": "1.0.0-rc.1"`)
   - `frontend/package.json` (`"version": "1.0.0-rc.1"`)
   - `agent/config.py` (`app_version: str = "1.0.0-rc.1"`)
   - `frontend/src/hooks/useAgentStatus.js` (`EXPECTED_APP_VERSION = '1.0.0-rc.1'`)
   - `frontend/src/components/layout/Sidebar.jsx` (`v1.0.0-rc.1` and badge `"1.0"`)
   - `scripts/test-desktop.js` (mock `getVersion() => '1.0.0-rc.1'`)
   - Legacy `"DevStation/0.1.0"` User-Agent in `agent/src/integrations/hosting/base.py:214`
2. **Stale Schema Version Constant:**
   - `agent/config.py` declares `schema_version: str = "0014"`, whereas Alembic migrations already include `0015_ai_assistant_v1_1.py` (`database/connection.py` stamps `0015`). Runtime schema queries in `backup_service.py` read `alembic_version` dynamically, but fallback metadata in `Settings` is out of sync.
3. **Lack of Structured Handshake & Compatibility Contract:**
   - `useAgentStatus.js` checks only exact string equality (`version.version !== EXPECTED_APP_VERSION`), lacking API contract negotiation, schema compatibility verification, build metadata (`commit`, `build_timestamp`, `target_platform`, `arch`), release channel management (`stable`, `rc`, `beta`, `nightly`, `manual`), or migration-safety status.
4. **Update Service Scope:**
   - `agent/src/services/update_service.py` supports checking a static HTTPS `update_manifest_url`, returning hardcoded Windows installer instructions (`MANUAL_UPGRADE_STEPS`), with no channel persistence, artifact checksum/signature verification metadata, OS-specific installer asset matching, rollback readiness assessment, or changelog/release notes history.

---

## 4. Database & Test Baseline Preserved

- **Alembic Head at Audit:** `0015` (`0015_ai_assistant_v1_1.py`).
- **Pre-Migration Auto-Backup Behavior:** `agent/database/connection.py` automatically snapshots SQLite to `backups/pre-migration-<from>-to-<to>-<timestamp>.db` when upgrading between Alembic revisions; tests in `agent/tests/test_production_readiness.py` and `agent/tests/test_v1_integration.py` explicitly verify revision upgrades.
- **Health & Security Assertions:** `agent/tests/test_health.py` and `agent/tests/test_phase14_security.py` verify `/api/v1/health`, `/api/v1/version`, `/api/v1/system/diagnostics`, and `/ws/v1/events` handshake version fields.

---

## 5. Security Boundaries Observed

- **Desktop vs Web Scopes:** `agent/src/security/scopes.py` enforces fail-closed authorization (`resolve_required_policy`) separating `desktop_only` administrative actions (`/system/backups`, `/security/devices`, `/security/network`, `/open-folder`, `/open-editor`) from paired web scopes (`system.read`, `projects.read`, etc.).
- **Any new `/api/v1/system/*` capability, compatibility, or update endpoints must register explicit least-privilege policies** (`system.read` for read-only platform/capability/version inspection; desktop-only or `system.manage` for release channel mutations or maintenance actions).
- **Least Privilege Principle:** DevStation runs as a normal unprivileged user process and must never request automatic app-wide elevation on Windows, macOS, or Linux.
