# DevStation — Diagnostics, Logging & Crash Recovery

## 1. Local Diagnostic Files

All runtime diagnostics live strictly outside the installation directory inside `%USERPROFILE%\.devstation\` (or `DEVSTATION_DATA_DIR`):

| Artifact | Location | Rotation / Retention | Privacy / Redaction |
|---|---|---|---|
| **Agent Logs** | `%USERPROFILE%\.devstation\logs\agent.log` | Rotating (`2 MB × 3` backups) | Redacts `Bearer` tokens, URI passwords, `token=`, `secret=`, `password=`, `api_key=` across formatted log records (`SensitiveDataFilter`). |
| **Desktop Shell Logs** | `%USERPROFILE%\.devstation\logs\desktop.log` | Rotating (`2 MB × 3` backups) | `redactDesktopLog()` strips credentials/tokens before disk append. |
| **Active SQLite DB** | `%USERPROFILE%\.devstation\devstation.db` | SQLite WAL + `foreign_keys=ON` | Contains encrypted `vault:<id>` DPAPI references (never plaintext secrets). |
| **Verified Backups** | `%USERPROFILE%\.devstation\backups\*.db` + `.meta.json` | Bounded automatic retention (`10` auto pre-migration/pre-restore snapshots; manual backups kept) | Verified via SHA-256 + `PRAGMA integrity_check`. |

---

## 2. Live Diagnostics & Self-Health Inspection

Inside **Settings → Diagnostics & Updates** (or `GET /api/v1/system/diagnostics`):
- Inspect `app_version`, `agent_version`, `api_version`, `schema_version`, `environment`, live `host_binding:port`, `lan_enabled`, `auth_enforced`, Python version, SQLite integrity & size, active WebSocket connections, active paired devices, and the last 40 double-redacted log lines with one-click copy.

---

## 3. Common Troubleshooting & Recovery

### Agent Fails to Start or Shows Offline
1. Check **Overview** banner → click **Restart Agent** (Desktop mode) to relaunch `AgentManager`.
2. Inspect `%USERPROFILE%\.devstation\logs\desktop.log` and `agent.log` for startup config errors (e.g. invalid `DEVSTATION_ENV` or malformed `DEVSTATION_UPDATE_MANIFEST_URL`).
3. **Port Conflict:** If another service holds `127.0.0.1:8765`, DevStation Desktop automatically selects an ephemeral loopback port (`desktop.log` logs `assigned dynamic loopback port <port>`). Wait 2 seconds or click **Retry**.

### Unexpected Crash / Orphaned Terminal or Server States
- On next startup, `lifespan` runs `reconcile_terminal_sessions(db)` and `reconcile_server_states(db)` to mark stale prior-PID terminal/server rows cleanly instead of reporting dead processes as running.
- Electron binds `before-quit` to terminate managed agent trees cleanly on exit.

### Database Integrity or Upgrade Failure Recovery
1. Automatic pre-migration snapshots (`pre-migration-<from>-to-<head>-*.db`) are written to `backups/` whenever Alembic applies new revisions on an existing DB.
2. Open **Settings → Database Backups** → **Verify** a healthy snapshot → **Restore** (requires confirmation; automatically saves a `pre-restore-safety-*` snapshot before overwriting active DB).
3. If the UI cannot start due to corrupted DB state: close DevStation completely, copy the verified `.db` backup file over `%USERPROFILE%\.devstation\devstation.db`, remove stale `-wal` / `-shm` sidecar files if mismatched, and relaunch.
