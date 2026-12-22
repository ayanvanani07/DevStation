# Security Architecture — Phase 4 Terminal & Local Servers

## 1. Electron Renderer Isolation
- BrowserWindow runs with `contextIsolation: true`, `nodeIntegration: false`, and `sandbox: true`.
- Renderer never accesses Node `child_process`, native TTY binaries, or arbitrary filesystem APIs. All terminal PTY I/O and local server subprocesses run inside the local FastAPI agent.

## 2. Subprocess Execution & Path Validation
- Local Server commands are parsed via `shlex.split(..., posix=False)` with executable verification (`Path.is_file()` / `shutil.which()`) and executed via `subprocess.Popen(..., shell=False)`.
- Terminal and Server working directories must pass `validate_project_directory()` (allowing the user's home directory when intentionally selected as a default shell root, while rejecting drive roots and protected OS directories such as `C:\Windows`, `Program Files`, and `SystemRoot`).

## 3. Authentication & Capability Scopes (`src/security/scopes.py`)
| Scope | Risk Level | Grants |
|---|---|---|
| `terminal.read` | `read` | List shells, sessions, profiles, presets, redacted command history, and attach read-only terminal view |
| `terminal.execute` | `high_risk` | Spawn interactive ConPTY terminals, send PTY input/resize/Ctrl+C signals, manage profiles & presets |
| `servers.read` | `read` | Inspect registered local servers, server groups, health check status, and logs |
| `servers.manage` | `high_risk` | Register, configure, start, stop, restart local servers and execute dependency-ordered server groups |
| `ports.read` | `read` | View listening ports and run conflict checks |

Web clients without explicit desktop grant of `terminal.execute` / `servers.manage` are denied high-risk terminal input or server execution both on HTTP routes and over `/ws/v1/terminal/{session_uid}`.

## 4. Credential & Secret Protection
- `TerminalCommandHistory` strips secret CLI flags (`--token`, `--password`, `--api-key`), secret environment assignments, `Bearer` tokens, and `https://user:pass@` URLs into `[REDACTED]` before database storage.
- Terminal and Server processes inherit a minimal Windows baseline environment (`_SAFE_ENV_KEYS`) plus explicitly configured variables rather than leaking parent tokens blindly.
- Profile startup scripts require explicit `startup_approved: true` confirmation and do not auto-execute unless explicitly authorized.
