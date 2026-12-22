# Database Backup & Recovery Procedure

## Overview
All persistent state (projects, workspaces, DPAPI vault references, databases, workflows, alerts, paired devices) lives inside `%USERPROFILE%\.devstation\devstation.db` (SQLite WAL mode).

## Creating & Verifying Backups
1. Open **Settings → Database Backups** inside DevStation Desktop (or `POST /api/v1/system/backups`).
2. DevStation executes `sqlite3.Connection.backup()` to produce a crash-consistent online snapshot under `%USERPROFILE%\.devstation\backups\devstation-backup-<timestamp>.db`, computes its `SHA-256` hash, runs `PRAGMA integrity_check;`, and writes a `.meta.json` sidecar + `SystemBackupRecord` entry.
3. Click **Verify** (`GET /api/v1/system/backups/{backup_id}/verify`) to re-check file existence, live `SHA-256` match, and SQLite structural integrity.

## Safe Recovery Procedure
1. **Do NOT manually delete `devstation.db` unless advised.** Startup never silently resets an existing database on failure.
2. Select a verified backup in **Settings → Database Backups** and click **Restore**.
3. Confirm the explicit prompt (`confirm_restore: true`, guarded with `HTTP 409`).
4. Before overwriting the active database, DevStation:
   - Re-verifies the target backup's `SHA-256` checksum and `PRAGMA integrity_check`.
   - Automatically captures a pre-restore safety snapshot (`pre-restore-safety-<timestamp>.db`).
   - Disposes active SQLAlchemy engine pools, restores via `sqlite3.backup()`, and runs `alembic upgrade head` so older backups migrate cleanly to the current schema.
