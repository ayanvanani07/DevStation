# DevStation — Security Audit & Hardening Report

**Audit & Verification Date:** 2026-12-23  
**Release Target:** `1.0.0-rc.1` / `1.0.0`

---

## 1. Electron Desktop Shell Controls

Verified in `desktop/main/window.js`, `desktop/main/ipc/index.js`, `desktop/preload/index.js`, `desktop/main/agentManager.js`, and automated via `scripts/test-desktop.js`:
- **Renderer Isolation:** `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, `webSecurity: true`, `allowRunningInsecureContent: false`, `webviewTag: false`.
- **Content Security Policy:** Runtime CSP attached on `webRequest.onHeadersReceived`. Production packaged builds enforce `default-src 'self'`, `script-src 'self'` (zero `unsafe-eval`), `object-src 'none'`, `frame-ancestors 'none'`, and dynamically permit only the active loopback agent HTTP/WS port.
- **Navigation & Popups:** `setWindowOpenHandler -> deny`; `will-navigate` restricts packaged windows to `file://`; `devstation:shell:open-external` strictly validates `https:` URLs only.
- **IPC Preload Surface:** Exposes only explicit `ipcRenderer.invoke` wrappers (`getAppInfo`, `getAuthContext`, `getAgentStatus`, `restartAgent`, `selectDirectory`, `selectFiles`, `openExternalUrl`). Zero Node modules (`fs`, `child_process`, `ipcRenderer.on`) exposed.
- **Desktop Token:** `AgentManager` generates a per-launch 32-byte random hex `desktopToken` (`DEVSTATION_DESKTOP_TOKEN`), kept strictly in Electron main memory, agent child env, and IPC (`getAuthContext`).
- **Port Hijack Protection (Stage B Fix):** `AgentManager.probeHealth()` strictly verifies JSON `service === "DevStation Agent"` before attaching, and dynamically allocates an unused loopback port if `8765` is occupied by an unrelated app.

---

## 2. Frontend Security

- **XSS & Sanitization:** Markdown editor preview (`Documentation`) sanitizes rendered HTML and blocks unsafe image sources/scripts. React renders JSX safely without raw `dangerouslySetInnerHTML` HTML injection paths.
- **Credential Handling:** Web paired access tokens stay exclusively in memory (`frontend/src/services/authSessionStore.js`), paired with `HttpOnly` refresh cookies (`Path=/api/v1/auth`) and constant-time double-submit CSRF tokens (`X-CSRF-Token`).
- **Localhost Isolation in Web Builds:** Remote web origins (`isWebAgentConfigured()`) do not fire blind requests to `127.0.0.1` unless explicitly configured or running on loopback.
- **HTTP Hosting Headers:** `vercel.json` enforces `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, and `Strict-Transport-Security`.

---

## 3. FastAPI Local Agent & Network Policy

- **Startup Validation (`config.validate_startup_config`):** Fails clearly on invalid `DEVSTATION_ENV`, wildcard `*` origins, non-HTTPS `update_manifest_url`, or unsafe non-loopback production binding without `DEVSTATION_REQUIRE_AUTH=true`.
- **Dynamic & Persistent CORS / Origin Policy:** `security_policy_middleware` evaluates live `is_origin_allowed(origin)` on preflight `OPTIONS` and standard requests (zero wildcards) and persists `Network & Auth Policy` edits in SQLite `app_settings` across restarts.
- **Payload Ingress Limit:** Rejects request payloads `> 10 MB` with structured HTTP `413 Payload Too Large`.
- **WebSocket Security:** `/ws/v1/events` and `/ws/v1/terminal/{session_uid}` validate `Origin`, explicitly forbid URL `?token=` query leaks (`4003`), authenticate via desktop token, Bearer header, or first auth frame, enforce read vs execute scopes, and disconnect immediately (`4001`) on device revocation.
- **Subprocess & Filesystem Safety:** Zero `shell=True`, `eval()`, or `exec()`. Registered project/Git/doc handlers canonicalize paths (`resolve()`) and prevent `..` traversal and secret-file previews. API Workbench enforces stricter SSRF private-IP rules in `remote_web` context.

---

## 4. Secrets, Encryption & High-Risk Gates

- **Vault & Keys:** DB credentials, API Workbench secrets, hosting tokens, automation secret variables, and AI API keys are encrypted via Windows DPAPI (`CryptProtectData`) inside `api_secrets` (`vault:<id>`). JWT signing secret lives DPAPI-protected in `%USERPROFILE%\.devstation\agent-signing.key`.
- **Log Redaction (`SensitiveDataFilter` + `redactDesktopLog`):** Redacts `Bearer <jwt>`, URI userinfo passwords (`://user:pass@`), `token=`/`password=`/`secret=`/`api_key=` across both `agent.log` (including `%s`-formatted args) and rotating `desktop.log`.
- **Explicit Confirmation Gates:** Removing projects/devices/Docker volumes, force-removing containers, destructive SQL (`DROP`/`TRUNCATE`/`DELETE` without safe constraints), force-pushing Git tags/branches, workflow approvals, AI side-effect approvals (`Level 1–3`), and SQLite backup restores require explicit confirmation.

---

## 5. Known Residual Security Limitations

1. **Unsigned Windows Binaries (`P3`):** Until a publisher code-signing certificate (`CSC_LINK`) is supplied during `dist:win`, Windows SmartScreen prompts users about an unknown publisher.
2. **External HTTPS Proxy Responsibility:** The local agent binds plain HTTP/WS on `127.0.0.1`. Any off-machine web access requires user-managed HTTPS termination (Cloudflare Tunnel / Tailscale / TLS reverse proxy).
3. **Host User Privileges:** DevStation runs under the signed-in Windows user account without OS-level appcontainer sandboxing for arbitrary project test suites/scripts initiated manually by the user.
