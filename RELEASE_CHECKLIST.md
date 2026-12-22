# DevStation Release Checklist (`1.0.0-rc.1`)

## Product & Feature Gates
- [x] All implemented modules (Phases 1–3, 5–14) open cleanly with unified monochrome UI.
- [x] `<Card>` header controls verified across API Workbench, Databases, and Hosting (`DEF-001` resolved).
- [x] No fabricated telemetry or placeholder controls on active pages; Phase 4 & Phase 15+ remain honestly labeled Planned.

## Security & Pairing Gates
- [x] Electron renderer isolated (`contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, `webviewTag: false`) + CSP headers.
- [x] Preload APIs (`desktop/preload/index.js`) strictly allowlisted (`devstation:*` only).
- [x] Local agent defaults to loopback (`127.0.0.1:8765`), 10 MB ingress limit (`DEF-003`), sanitized 422 validator JSON (`DEF-004`).
- [x] Browser pairing requires explicit desktop approval; empty scopes `[]` honored without fallback (`DEF-002`).
- [x] Paired sessions use short-lived HS256 JWTs (`PyJWT`) + rotated HTTP-only refresh cookies + CSRF double-submit protection.
- [x] Live permission enforcement & instant WebSocket disconnection on device revocation.

## Data, Packaging & Testing Gates
- [x] SQLite WAL + `PRAGMA foreign_keys=ON` + Alembic `0001 -> 0011` upgrade compatibility verified preserving user rows.
- [x] Online `sqlite3.backup()`, SHA-256 checksum verify, and pre-restore safety recovery verified.
- [x] Standalone PyInstaller agent (`devstation-agent.exe`) + `1.0.0-rc.1` Windows NSIS installer generated without `venv`, `.env`, or dev DBs.
- [x] Code signing limitation documented cleanly (installer unsigned until publisher `CSC_LINK` certificate supplied).
