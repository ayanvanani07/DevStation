# DevStation — Development Environment Manager (Phase 3)

---

## 1. Overview

The Environment Manager detects, inspects, and reports real host development runtimes, package managers, version control, containers, code editors, build tools, databases, and Windows runtime utilities without modifying PATH, switching versions, or auto-starting daemons.

---

## 2. Supported Tools (28 Detectors Across 8 Categories)

| Category | Tools |
|---|---|
| `language` | Python, Node.js, Java, Go, Rust, PHP |
| `package_manager` | npm, npx, pnpm, yarn, pip, uv, Poetry, Cargo, Composer |
| `version_control` | Git |
| `container` | Docker, Docker Compose |
| `editor` | VS Code, Cursor, Visual Studio |
| `build_tool` | Maven, Gradle |
| `database` | PostgreSQL, MySQL, SQLite |
| `runtime_tool` | PowerShell, Windows Terminal |

Additional tools can be added by subclassing `BaseToolDetector` or instantiating `GenericToolDetector` and registering it in `build_default_registry()` (`agent/src/integrations/environment/registry.py`).

---

## 3. Detection & Health Classification

| Health State | Meaning |
|---|---|
| `available` | Executable found on PATH (or verified install), responded cleanly with parsed version (and Docker daemon running for Docker) |
| `warning` | Partial availability: e.g., Docker CLI installed while daemon is stopped; `python -m pip` works without `pip` on PATH; SQLite embedded in Python without `sqlite3` CLI; executable outside PATH; unrecognized version string |
| `missing` | Executable was not found on PATH or standard install locations |
| `error` | Version probe timed out, failed, or permission was denied |
| `unknown` | Detection result could not be determined reliably |

### Notable Windows-Specific Safeguards
- **Python:** Probes `python`, `python3`, `py -0p`, standard `%LOCALAPPDATA%\Programs\Python` folders, and registered project virtual environments (`venv`, `.venv`, `agent/venv`) without assuming `python`, `python3`, and `py` point to the same binary.
- **Node.js:** Detects `nvm-windows`, `fnm`, and `Volta` read-only without modifying PATH or switching active Node versions.
- **Docker:** Distinguishes missing CLI, CLI installed with daemon stopped (`warning`), and CLI + running daemon (`available`) without starting Docker Desktop automatically.
- **Visual Studio & Windows Terminal:** Queries `vswhere.exe` JSON and `Get-AppxPackage Microsoft.WindowsTerminal` rather than launching `devenv.exe` or `wt.exe` GUI windows.

---

## 4. Caching & Refresh

`EnvironmentService` maintains an in-memory 30-second TTL cache (`cache_ttl_seconds = 30`) so repeated navigation does not re-spawn 28 subprocesses unnecessarily. `POST /api/v1/environment/scan` and `GET /api/v1/environment/tools/{tool_id}?refresh=true` bypass the cache and run a fresh scan. Temporary scan results are not persisted to SQLite.

---

## 5. Known Limitations

- Installed GUI applications lacking CLI shims on PATH or standard locations (for example, portable installations in custom directories) may report `missing` unless their directory is on `PATH`.
- `windows_terminal` reports `warning` when `wt.exe` AppExecutionAlias exists but `Get-AppxPackage` does not return a package version under the active user context.
- Installation guidance is informational only; DevStation never installs, uninstalls, or modifies system software automatically.
