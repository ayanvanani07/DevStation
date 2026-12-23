# DevStation — Application Updates & Rollback Strategy

## 1. Versioning Standard

DevStation follows **Semantic Versioning (`SemVer`)**:
- Pre-release candidates: `1.0.0-alpha.1`, `1.0.0-rc.1`
- General availability & patches: `1.0.0`, `1.0.1`, `1.1.0`

Version numbers remain synchronized across:
- `package.json` (`version`)
- `frontend/package.json` (`version`)
- `agent/config.py` (`Settings.app_version`)
- `shared/schemas/agent-contract.json` (`version`)
- `desktop/main/ipc/index.js` fallback & `frontend/src/hooks/useAgentStatus.js` (`EXPECTED_APP_VERSION`)

---

## 2. Update Verification Modes

Implemented in `agent/src/services/update_service.py` (`GET /api/v1/system/updates`) and surfaced in **Settings → Diagnostics & Updates**:
1. **Manual Offline Mode (Default):** When `DEVSTATION_UPDATE_MANIFEST_URL` is blank, DevStation makes **zero** background network calls and displays clear manual upgrade instructions (`update_channel: "manual"`).
2. **Optional Trusted Manifest Check:** When `DEVSTATION_UPDATE_MANIFEST_URL` is explicitly set to an `https://` endpoint (non-HTTPS manifests are rejected at startup and runtime), DevStation fetches version metadata without following arbitrary redirects or downloading/executing unverified binaries automatically.

> [!NOTE]
> Automatic silent in-app self-updates (`autoUpdater`) are intentionally deferred until an Authenticode EV/OV Windows code-signing certificate (`CSC_LINK`) is provisioned. Unverified binaries are never downloaded or installed automatically.

---

## 3. Safe Desktop Upgrade Procedure

1. Open **Settings → Database Backups** and click **Create Verified Backup** (verify `PRAGMA integrity_check: ok`).
2. Close DevStation cleanly (`before-quit` stops the local agent and flushes SQLite WAL).
3. Verify the downloaded installer SHA-256 against `DevStation-<version>-CHECKSUMS.sha256` (`certutil -hashfile "DevStation Setup <version>.exe" SHA256`).
4. Run the newer `DevStation Setup <version>.exe` installer (installs application files only; never touches `%USERPROFILE%\.devstation\`).
5. Launch DevStation — Alembic automatically takes a `pre-migration-*.db` safety backup if new revisions exist and upgrades existing data cleanly.

---

## 4. Rollback Procedures

### Desktop Application Rollback
1. Close the new DevStation version cleanly.
2. Restore the pre-upgrade database backup in `%USERPROFILE%\.devstation\backups\` if schema downgrade is needed (`copy <backup.db> %USERPROFILE%\.devstation\devstation.db` after removing stale `-wal`/`-shm` files).
3. Uninstall the newer version via Windows **Installed Apps** and reinstall the previous verified `DevStation Setup <previous>.exe`.

### Web Frontend Rollback (Vercel)
1. Use Vercel Dashboard **Deployments → Instant Rollback** (or `vercel rollback`) to restore the previous immutable production deployment immediately, or `git revert` on `main`.
