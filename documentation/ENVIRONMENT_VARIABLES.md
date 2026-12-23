# DevStation — Environment Variables Reference

DevStation separates environment configuration across **Development**, **Testing**, **Staging**, and **Production** while strictly prohibiting public frontend secret exposure and unsafe development defaults in production.

Templates provided in the repository:
- Root / Local Agent: [`.env.example`](../.env.example), [`.env.development.example`](../.env.development.example), [`.env.staging.example`](../.env.staging.example), [`.env.production.example`](../.env.production.example)
- Web / Frontend: [`frontend/.env.example`](../frontend/.env.example), [`frontend/.env.development.example`](../frontend/.env.development.example), [`frontend/.env.staging.example`](../frontend/.env.staging.example), [`frontend/.env.production.example`](../frontend/.env.production.example)

> [!CAUTION]
> Never commit `.env`, `.env.local`, `.env.production`, signing keys, or provider tokens. `.gitignore` allows only `*.example` templates.

---

## 1. FastAPI Local Agent Variables (`DEVSTATION_*`)

Defined and validated in `agent/config.py` (`Settings` + `validate_startup_config()`):

| Variable | Default | Allowed / Type | Required in Prod | Purpose |
|---|---|---|---|---|
| `DEVSTATION_ENV` | `development` | `development \| testing \| staging \| production` | Yes (`production`) | Controls OpenAPI docs visibility (`/docs`, `/redoc` disabled in production) and production safety checks. |
| `DEVSTATION_HOST` | `127.0.0.1` | IP / hostname | Yes (`127.0.0.1`) | Bind host. Defaults strictly to loopback. Non-loopback in `production` fails startup unless `DEVSTATION_REQUIRE_AUTH=true`. |
| `DEVSTATION_PORT` | `8765` | Integer `1..65535` | No | Local HTTP/WebSocket port. Desktop `AgentManager` automatically falls back to a free dynamic loopback port if `8765` is occupied by an unrelated app. |
| `DEVSTATION_LOG_LEVEL` | `INFO` | `DEBUG \| INFO \| WARNING \| ERROR` | No | Logging threshold for `agent.log` (`2 MB x 3` rotating, credential-redacted). |
| `DEVSTATION_REQUIRE_AUTH` | `false` (`true` when packaged) | Boolean | Recommended `true` | Requires desktop token or paired JWT on all protected HTTP & WebSocket endpoints even on loopback. |
| `DEVSTATION_DESKTOP_TOKEN` | Ephemeral per launch | 64-char hex string | Electron-injected | Generated dynamically by Electron `AgentManager` and shared solely via child process env + allowlisted IPC. Never persist to `.env`. |
| `DEVSTATION_LAN_ENABLED` | `false` | Boolean | No | Explicitly enables configured non-loopback web origins alongside strict CORS checks. Persisted cleanly in SQLite `app_settings`. |
| `DEVSTATION_ALLOWED_WEB_ORIGINS` | Local Vite origins | JSON array of URLs | When pairing external web | Strict CORS & WebSocket `Origin` allowlist (wildcards `*` are rejected at startup and runtime). Persisted across restarts in SQLite. |
| `DEVSTATION_UPDATE_MANIFEST_URL` | `""` (empty) | HTTPS URL or blank | No | Optional HTTPS release metadata manifest URL for `GET /api/v1/system/updates`. Non-HTTPS values fail startup validation. |
| `DEVSTATION_BACKUP_RETENTION_COUNT` | `10` | Integer `>= 1` | No | Maximum retained automatic `pre-migration-*` and `pre-restore-safety-*` SQLite snapshots. |
| `DEVSTATION_DATA_DIR` | `%USERPROFILE%\.devstation` | Filesystem path | No | Directory holding `devstation.db`, DPAPI signing key, `backups/`, and logs. |
| `DEVSTATION_DB_PATH` | `<data_dir>\devstation.db` | File path | No | Optional direct SQLite file path override (used for isolated testing). |
| `DEVSTATION_LOG_DIR` | `<data_dir>\logs` | Filesystem path | No | Optional directory for rotating `agent.log`. |

---

## 2. Frontend Build & Runtime Variables (`VITE_*`)

Vite embeds `VITE_*` variables into static frontend JS bundles at build time. **Never place secrets or API keys in `VITE_*` variables.**

| Variable | Default | Purpose |
|---|---|---|
| `VITE_CLIENT_MODE` | `auto` | Runtime mode hint (`auto \| desktop \| web`). Set `web` for online Vercel/static hosting. |
| `VITE_BASE_PATH` | `./` (`/` in `--mode web`) | Asset base path (`./` for Electron `file://` ASAR loading; `/` for web SPA hosting with nested path rewrites). |
| `VITE_AGENT_API_URL` | `""` (`http://127.0.0.1:8765` on localhost/desktop) | Optional default paired agent HTTPS endpoint in web hosting builds. Leave blank so users pair explicitly in **Settings → Web Pairing**. |
| `VITE_APP_ENV` | `development` | Public display/environment label (`development \| staging \| production`). |

---

## 3. Electron Main Process Overrides (`scripts/` / Packaging)

| Variable | Default | Purpose |
|---|---|---|
| `DEVSTATION_USE_BUILD` | `false` | Forces unpackaged Electron (`npm run dev:desktop`) to load `frontend/dist/index.html` instead of Vite `:5173`. |
| `DEVSTATION_USE_BUNDLED_AGENT` | `false` | Forces unpackaged Electron to launch `agent/dist/devstation-agent/devstation-agent.exe` instead of `agent/venv`. |
| `CSC_LINK` / `CSC_KEY_PASSWORD` | Unset (unsigned) | Optional Windows Authenticode `.pfx` certificate & password for `electron-builder` release signing in CI/release builds. |
