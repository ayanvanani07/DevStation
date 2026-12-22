# DevStation Release Checklist (v0.2.0)

## Pre-Release Security Checklist
- [x] Electron renderer has `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, `webviewTag: false`.
- [x] Preload APIs (`desktop/preload/index.js`) strictly allowlisted (`devstation:*` only).
- [x] Runtime Content Security Policy applied in `desktop/main/window.js` (`object-src 'none'`, `frame-ancestors 'none'`).
- [x] Local agent defaults to loopback (`127.0.0.1:8765`).
- [x] Packaged Electron mode enables `DEVSTATION_REQUIRE_AUTH=true` and passes ephemeral `DEVSTATION_DESKTOP_TOKEN`.
- [x] Pairing requires explicit desktop approval (`awaiting_approval` -> `approved`) with single-use 3-minute rate-limited codes stored hashed (`SHA-256`).
- [x] Paired sessions use short-lived HS256 JWTs (`PyJWT`) in memory + rotated HTTP-only refresh cookies + CSRF double-submit verification.
- [x] Device revocation immediately invalidates sessions and terminates live WebSocket connections.
- [x] Permission scopes are revalidated server-side on every request and WebSocket frame; desktop-only routes reject web clients (`403`).
- [x] CORS has zero wildcards; untrusted origins rejected (`403`); query-string WS tokens rejected (`403`).
- [x] Logs and diagnostic payloads redact tokens, cookies, headers, and passwords.
- [x] SQLite online backups use `sqlite3.backup()`, SHA-256 checksums, `PRAGMA integrity_check`, `409` confirmation, and automatic safety backups before restore.
- [x] Installer packages `agent/dist/devstation-agent` (`devstation-agent.exe`) without `venv/`, tests, `.env`, or dev databases.
- [x] Manual release upgrade instructions preserved when no auto-update server is configured.

## Verification Gates
- [x] Backend unit, integration, regression & security tests (`agent/venv/Scripts/pytest.exe agent/tests -v`)
- [x] Frontend Vitest suite (`npm run test:frontend`) & ESLint (`npm run lint`)
- [x] Desktop security unit check (`node scripts/test-desktop.js`)
- [x] Standalone agent executable boot check & health verification (`dist/win-unpacked/resources/agent-bin/devstation-agent.exe`)
- [x] Windows NSIS installer generated under `dist/` (`dist/DevStation Setup 0.2.0.exe`, 151,665,190 bytes) and verified free of secrets/dev artifacts
