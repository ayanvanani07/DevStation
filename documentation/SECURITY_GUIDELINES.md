# DevStation — Security Guidelines

Security controls enforced from Phase 1 onward:

1. **Electron Renderer Isolation**
   - `contextIsolation: true`
   - `nodeIntegration: false`
   - `sandbox: true`
   - `webSecurity: true`, `allowRunningInsecureContent: false`
   - No raw `ipcRenderer`, `fs`, `child_process`, or `require` exposed to the renderer.
   - Preload (`desktop/preload/index.js`) exposes only explicit allowlisted methods on `window.devstationDesktop`.

2. **Navigation & Window Guards**
   - `setWindowOpenHandler` denies new popups by default.
   - `will-navigate` restricts navigation to local dev server origins (`127.0.0.1:5173` / `localhost:5173` in development) or local `file://` application bundles.

3. **Loopback-Only Agent Binding**
   - FastAPI binds strictly to `127.0.0.1:8765` by default (`DEVSTATION_HOST=127.0.0.1`).
   - CORS allows only explicit local origins and disables wildcard credentialed access (`allow_credentials=False`).

4. **Safe Process Lifecycle**
   - Electron's `AgentManager` probes `/api/v1/health` before spawning so duplicate agents are never created, and terminates only the child process tree it spawned.

5. **Input Validation, Logging & Data Isolation**
   - All request/response models are validated via Pydantic v2.
   - Structured logging (`SensitiveDataFilter`) redacts common credential keys (`authorization`, `bearer`, `token`, `password`, `secret`, `api_key`).
   - Unhandled exceptions return generic JSON error payloads without leaking tracebacks.
   - SQLite data lives in `%USERPROFILE%\.devstation\devstation.db` outside the Git repository.

7. **Environment Detection Safeguards (Phase 3)**
   - Never execute arbitrary commands received from the frontend; run only allowlisted detectors from `DetectorRegistry`.
   - Use argument lists (`shell=False`), bounded timeouts (`3–4s`), and truncated captured output (`8192` chars) for all version probes.
   - Never leak sensitive environment variables, tokens, or Git credential values in diagnostics or logs.
   - Never modify `PATH`, activate virtual environments, switch Node versions, start Docker Desktop, or install/uninstall tools automatically.
   - External documentation opening via Electron IPC (`devstation:shell:open-external`) enforces strict `https:` URL validation.

8. **Git Integration Safeguards (Phase 5)**
   - Restrict all Git operations to registered repositories or approved Phase 2 project roots; validate repository root and file subpaths before every command.
   - Validate branch names, tag names, remote aliases, URLs, and commit refs to block `--` option injection and path traversal.
   - Redact embedded HTTP(S) credentials (`https://[REDACTED]@...`) from remote displays, activity logs, and Git error messages.
   - Require explicit confirmation for discarding changes, force-deleting branches, amending commits, and `--force-with-lease` pushes.
   - Never delete repository files on disk when unregistering a repository.

9. **API Workbench Safeguards (Phase 6)**
   - Restrict outbound URLs to `http://` and `https://`; enforce SSRF protections including blocking `169.254.0.0/16` metadata/link-local targets in all contexts and blocking loopback/private ranges for `remote_web` paired clients.
   - Re-resolve DNS and validate IPs before connection and on every HTTP redirect hop (`MAX_REDIRECT_HOPS = 5`).
   - Enforce TLS verification by default and require explicit confirmation (`confirm_insecure_tls: true`) before disabling verification.
   - Encrypt sensitive API environment variables and request credentials using Windows DPAPI (`api_secrets`) and redact credentials from history snapshots, URLs, headers, and logs.
   - Bound execution responses to `2 MB`, treat HTML responses as escaped source text only (never active DOM execution), validate imported Postman/OpenAPI specs without executing imported scripts/requests, and restrict multipart uploads via `devstation:dialog:select-files`.

10. **Database Management Safeguards (Phase 7)**
   - Store database passwords exclusively in the Windows DPAPI vault (`credential_reference = "vault:<id>"`); never persist plaintext passwords or expose them in API responses or history logs.
   - Validate SQLite database file paths against protected OS/system directories, drive roots, user home root directly, and non-SQLite extensions.
   - Enforce single-statement execution (`;` batching rejected), configurable connection read-only mode (enforced both in executor and DB/session modes), bounded query timeouts (`1s–120s`), and bounded result sets (`<= 5,000` fetched rows, `<= 500` per page).
   - Require explicit confirmation (`409` -> `confirm_destructive: true`) for `DROP`, `TRUNCATE`, `ALTER`, `DELETE`, `UPDATE`, `REPLACE`, `DETACH`, and mutating CTEs.

11. **Hosting & Deployment Safeguards (Phase 8)**
   - Encrypt all hosting provider API tokens via Windows DPAPI (`api_secrets`) and redact tokens from HTTP errors and logs; never return tokens or secret env values in API payloads.
   - Communicate exclusively with provider REST APIs over `https://` with timeouts (`15s`) and rate-limit (`429`) handling; validate provider IDs against traversal/control chars.
   - Require explicit confirmation (`409` -> `confirm_deploy: true` / `confirm_cancel: true` / `confirm_provider_update: true` / `confirm_replace: true`) for deployments, cancellations, remote config mutations, and env-var replacements.
   - Never auto-deploy on registration, never auto-sync local `.env` files, and never delete remote sites/accounts when removing local associations.

12. **Docker & DevOps Safeguards (Phase 9)**
   - Execute Docker and Docker Compose CLI operations strictly via `subprocess.run(..., shell=False)` with validated identifier regexes, allowlisted exec shells (`sh`, `ash`, `bash`, `pwsh`), execution timeouts, and bounded log output.
   - Never auto-start Docker Desktop, never silently switch active Docker contexts, and never expose unrestricted host shell access through container exec.
   - Redact sensitive container environment variable values by default (`is_sensitive_key`) and never expose arbitrary host filesystem browsing through volume mountpoint metadata.
   - Discover Compose files read-only inside registered DevStation project roots (`compose.yaml`, `compose.yml`, `docker-compose.yaml`, `docker-compose.yml`) without automatically executing or pulling services.
   - Require explicit confirmation (`409` -> confirmation flags) before context switching, container removal / force-removal, image removal, permanent volume deletion, network removal, and `docker compose up` / `down`.

13. **Testing & Code Quality Safeguards (Phase 10)**
   - Restrict all test, coverage, lint, format, and type-check invocations to registered DevStation project roots (`validate_project_directory`) and validate optional file/directory targets via `resolve_safe_subpath`.
   - Execute commands strictly using argument arrays (`subprocess.Popen(..., shell=False)`); reject shell metacharacters (`;`, `&`, `|`, `>`, `<`, `$`, `` ` ``) and enforce custom command allowlisting against detected project tools plus explicit `409` user confirmation (`confirm_custom_command: true`).
   - Never run project scripts or quality profiles automatically during project registration or tool discovery, and never mark missing executables as installed from config files alone.
   - Require explicit `409` confirmation (`confirm_format: true`) before formatter writes modify source files.
   - Track DevStation-owned subprocess PIDs exclusively for cancellation/timeout termination, bound retained stdout/stderr excerpts (`128 KB` per stream, max `100` runs per project), and redact tokens/passwords from logs and outputs.
   - **Execution Boundary Disclosure:** Project tests and linters run with the current local Windows user's permissions without an OS sandbox; treat untrusted test suites accordingly (or execute them inside Docker).

14. **Documentation & Developer Utilities Safeguards (Phase 11)**
   - Restrict documentation discovery, reading, editing, generating, OpenAPI reading, and config inspection strictly to registered project roots via `validate_project_directory` and `resolve_safe_subpath`.
   - Exclude `.env`, `.env.*` secrets (while allowing `.env.example`/`.env.sample`/`.env.template`), private keys, certificates, SQLite databases, binary files, and dependency/build folders (`node_modules`, `.git`, `venv`, `.venv`, `dist`, `build`, `__pycache__`) from discovery, reading, config inspection, and `DocumentationIndex`.
   - Bound document reads (`512 KB`), writes (`1 MB`), and OpenAPI specs (`2 MB`), require explicit `409` confirmation (`confirm_overwrite: true`) before overwriting existing files, and never execute snippets or imported OpenAPI specs automatically.
   - Sanitize rendered Markdown HTML on the backend (escaping raw HTML tags, stripping `<script>`, event handlers, and `javascript:` URIs, and blocking external `http(s)://` images by default unless explicitly permitted).
   - Process all utilities locally without external network transmission, and explicitly warn that JWT structure decoding does NOT verify cryptographic signatures.

15. **Workflow Automation Safeguards (Phase 12)**
   - Allow only registered `action_type` identifiers from `WorkflowActionRegistry`; reject arbitrary Python/JS evaluation, shell metacharacters, and unregistered action types.
   - Require scoped single-execution approval (`AutomationApproval`) before irreversible or destructive steps (`hosting.trigger_deployment`, `git.commit`, `docker.compose` `down`, custom commands, or approval-flagged steps).
   - Store sensitive workflow variables via Windows DPAPI (`api_secrets`), return masked values in API payloads, redact secrets across execution logs/outputs, forbid retries on non-idempotent steps, enforce per-workflow/global concurrency limits, and skip stale missed schedules (`>90s`) on restart.

16. **Monitoring & Process Safety Safeguards (Phase 13)**
   - Block stopping protected Windows system PIDs/names (`PID 0`, `PID 4`, `System`, `smss.exe`, `csrss.exe`, `wininit.exe`, `services.exe`, `lsass.exe`, `svchost.exe`, `explorer.exe`) and external non-DevStation processes with **HTTP 403**, and reject stopping the Agent itself (`409`); require explicit `{ "confirm": true }` to stop DevStation-owned child processes.
   - Sanitize process command-line arguments and structured `ActivityEvent` fields to strip tokens, passwords, Bearer headers, cookie secrets, and URL credentials (`[REDACTED]`).
   - Require live metric/status re-verification before marking resource or Docker alerts resolved (`POST /api/v1/monitoring/alerts/{id}/resolve` returns `409` while threshold/condition remains active).

17. **Web Pairing, Session Auth & Packaging Safeguards (Phase 14)**
   - Enforce Content Security Policy (`object-src 'none'`, `frame-ancestors 'none'`) inside `desktop/main/window.js` and generate a per-launch `DEVSTATION_DESKTOP_TOKEN` in Electron main memory; enforce `DEVSTATION_REQUIRE_AUTH=true` in packaged production builds.
   - Require single-use rate-limited pairing challenges (`180s` TTL, stored as `SHA-256` hashes) and explicit desktop approval before issuing scoped short-lived HS256 JWTs + HTTP-only rotated refresh cookies + CSRF double-submit verification.
   - Enforce implemented scopes server-side on every request and WebSocket frame (`?token=` URL queries rejected with `403`, device revocation immediately terminates active WebSockets), block desktop-only endpoints (`backups`, `pairing approve`, `devices`, `open-folder`, `open-editor`) from web clients (`403`), and ship `devstation-agent.exe` without `venv`, `.env`, or dev databases.

18. **Terminal Workspace & Local Server Safeguards (Phase 4)**
   - Run all ConPTY (`pywinpty`) terminal sessions and local server processes strictly inside the FastAPI agent; the sandboxed Electron renderer never accesses Node `child_process` or arbitrary local binaries.
   - Launch local servers using `shlex.split(..., posix=False)` argument arrays and `subprocess.Popen(..., shell=False)` inside validated non-system directories; validate executable existence before launch.
   - Redact tokens, passwords, env secrets, and URL credentials (`[REDACTED]`) before saving commands to `TerminalCommandHistory`, require explicit `startup_approved: true` confirmation on profile startup scripts, and never auto-kill external processes on port conflicts.
   - Protect Phase 4 HTTP routes and `/ws/v1/terminal/{session_uid}` with dedicated scopes (`terminal.read`, `terminal.execute`, `servers.read`, `servers.manage`, `ports.read`). For full details see [SECURITY_TERMINAL_SERVER.md](./SECURITY_TERMINAL_SERVER.md).

19. **Future Phase Controls**
   - Restrict filesystem operations to user-approved project roots with path traversal validation.
   - Never expose arbitrary shell execution endpoints to the renderer.
   - Never execute project scripts automatically during project discovery.
   - Require explicit confirmation for destructive database, Git, Docker, or system operations.
   - Store provider tokens using Windows DPAPI / OS credential vault rather than plaintext config files.
