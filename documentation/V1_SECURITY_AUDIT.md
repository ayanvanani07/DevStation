# DevStation — V1.0 Security Audit

**Audit Date:** 2026-12-22  
**Release Candidate:** `1.0.0-rc.1`

## 1. Electron Shell Security
- `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, `webSecurity: true`, `allowRunningInsecureContent: false`, `webviewTag: false` verified in `desktop/main/window.js`.
- Runtime Content Security Policy injected via `session.defaultSession.webRequest.onHeadersReceived`: production policy enforces `default-src 'self'`, `script-src 'self'`, `object-src 'none'`, `frame-ancestors 'none'`.
- Popups blocked (`setWindowOpenHandler -> deny`); navigation restricted to `file://` in packaged builds; `devstation:shell:open-external` strictly allows `https:` URLs only.
- Preload (`desktop/preload/index.js`) exposes only explicit invoke channels; zero raw `ipcRenderer` or Node modules exposed.

## 2. FastAPI & Web Pairing Security
- Zero `shell=True`, zero `eval()`, zero `exec()` in backend agent (`agent/src/`).
- HTTP policy middleware (`enforce_http_policy`) validates `Origin` (no wildcards), requires authentication when `DEVSTATION_REQUIRE_AUTH=true`, on non-loopback hosts, or for `X-DevStation-Client: web`.
- Fixed **DEF-002** (`approve_pairing`) so explicitly granting `[]` scopes never falls back to requested scopes.
- Added **DEF-003** HTTP request payload size enforcement (`10 MB` cap returning `413 Payload Too Large` on oversized uploads/bodies).
- Fixed **DEF-004** Pydantic validation exception serializer so validator errors cleanly serialize as JSON `422` without traceback leakage.
- WebSocket `/ws/v1/events` rejects `?token=` query params (`4003`), validates `Origin`, requires header/auth-frame token, and closes sockets immediately (`code=4001`) upon device revocation.

## 3. Secrets, Database, Filesystem & Integrations
- Database passwords, API secrets, hosting tokens, and automation sensitive variables use Windows DPAPI (`CryptProtectData`) via `api_secrets` (`vault:<id>`), while HS256 JWT signing secret is DPAPI-protected in `%USERPROFILE%\.devstation\agent-signing.key`.
- Paired browser access tokens live in React memory only (never `localStorage`); refresh sessions rotate SHA-256 hashes inside `HttpOnly` cookies with constant-time CSRF (`X-CSRF-Token`) validation.
- Paired web clients run API Workbench outbound checks in `remote_web` SSRF context (blocking loopback/private ranges) and receive `403` on desktop-only endpoints (`/system/backups`, `/pairing/approve`, `/security/devices`, `/open-folder`, `/open-editor`).

## 4. Residual Security Limitations
- **Unsigned Windows Installer:** Without a publisher `CSC_LINK` certificate, Windows SmartScreen displays an unknown publisher prompt.
- **No Built-in TLS Termination / Public Relay:** Local agent speaks plain HTTP on `127.0.0.1:8765`. Remote/LAN browser access requires user-managed HTTPS reverse proxy / VPN / SSH tunnel.
- **Local Test/Workflow Privilege:** Project tests (`pytest`, `vitest`, linters) execute with the signed-in Windows user's permissions without an OS container sandbox unless executed in Docker.
