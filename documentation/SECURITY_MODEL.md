# DevStation Security Model

## Trust Boundaries
1. **Desktop Shell (Electron `desktop/`):** `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, `webviewTag: false`, CSP header (`object-src 'none'`, `frame-ancestors 'none'`), strict `devstation:*` IPC allowlist, HTTPS-only `openExternal`. Desktop generates a per-launch random `DEVSTATION_DESKTOP_TOKEN` passed via child process environment (never CLI args or URLs).
2. **Paired Web Clients:** Never trusted with direct OS/filesystem dialogs (`open-folder`, `open-editor`), backup/restore, network exposure settings, or pairing approvals (all blocked server-side with `403`). Outbound API Workbench requests from paired web clients run under `client_context="remote_web"` blocking private/loopback SSRF targets.
3. **Authentication & Storage Threat Model:**
   - **Access Tokens:** Short-lived (`900s`) HS256 JWTs signed by persistent CSPRNG secret saved in `%USERPROFILE%\.devstation\agent-signing.key` (DPAPI-protected on Windows). Held exclusively in JavaScript memory (`authSessionStore.js`) — never persisted to `localStorage`.
   - **Refresh Sessions:** Opaque 32-byte random tokens stored as SHA-256 hashes in SQLite (`paired_sessions`) and transmitted via `HttpOnly` cookies (`SameSite=Lax` on localhost HTTP, `SameSite=None; Secure` over HTTPS), rotated cleanly on every `/api/v1/auth/refresh`.
   - **CSRF Protection:** Refresh requests require matching `X-CSRF-Token` header against the `devstation_csrf` cookie verified with constant-time `hmac.compare_digest`.
4. **WebSocket Security:** Query-string tokens (`?token=...`) and unlisted `Origin` headers are rejected (`4003`). Non-desktop WebSockets authenticate via the first JSON frame (`{"type":"auth","token":"..."}`) within 5 seconds of connect.
5. **Network Posture:** Agent binds to `127.0.0.1:8765` by default. Enabling `lan_enabled` never modifies Windows Firewall or router UPnP and requires non-loopback browsers to connect via an external TLS reverse proxy with origin allowlisting.
