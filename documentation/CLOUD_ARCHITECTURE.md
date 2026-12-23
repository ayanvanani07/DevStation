# DevStation — Optional Cloud Architecture

**Current Deployment Status:** **OPTIONAL / NOT DEPLOYED** (Local-first core operates 100% offline with zero cloud accounts, databases, or paid AI credits required.)

---

## 1. Architectural Boundaries

| Capability | Execution Plane | Storage | Required? |
|---|---|---|---|
| Projects, Workspaces, Git, Terminal, Local Servers, Databases, Docker, Quality, Docs, Automation, Monitoring | **Local FastAPI Agent** (`devstation-agent.exe` on `127.0.0.1`) | Local SQLite (`%USERPROFILE%\.devstation\devstation.db`) + Windows DPAPI vault | **Core (Mandatory offline-ready)** |
| Web Browser UI (remote/tablet/secondary browser access) | **Static Web SPA** (Vercel HTTPS) + Web Pairing JWT/CSRF | Browser memory only (`authSessionStore.js`) + paired Desktop agent | **Optional** |
| Future Cloud Sync / Account Metadata (if enabled later) | Dedicated Cloud API (e.g., Render / Railway) + Managed PostgreSQL | PostgreSQL (settings metadata, encrypted sync blobs only) | **Optional / Not Implemented** |

> [!CAUTION]
> **Never move the local agent into the cloud.** Cloud servers cannot access a developer's local files, ConPTY shells, Git working trees, or local Docker Engine. Remote access must always remain an authenticated, explicitly desktop-approved tunnel/proxy to the workstation's paired local agent.

---

## 2. Hosting & Infrastructure Provider Considerations

If you later deploy optional cloud synchronization or a team metadata backend:

- **Frontend Hosting (Vercel Hobby/Pro):** Free Hobby tier suits personal/non-commercial previews; commercial production apps require Pro. Check current regional/bandwidth caps before production rollout.
- **Cloud Backend API (Render / Railway):** Verify free-tier spin-down behavior (cold-start latency and ephemeral filesystem behavior on free instances — never store SQLite files on ephemeral container disks!).
- **Cloud PostgreSQL (Neon / Supabase / Render Postgres):** Require managed TLS (`sslmode=require`), connection pooling, scheduled snapshots, and Alembic migrations isolated from local SQLite desktop schemas.
- **DNS & Edge Security (Cloudflare):** Free plan provides authoritative DNS, WAF rules, and edge TLS proxy. Do not expose raw `http://127.0.0.1:8765` ports publicly; use Cloudflare Access / Zero Trust Tunnel (`cloudflared`) or Tailscale HTTPS proxies paired with DevStation's `DEVSTATION_ALLOWED_WEB_ORIGINS` allowlist and pairing approval flow.

---

## 3. Security Rules for Future Cloud Extensions

1. Every cross-device sync or remote-access endpoint must authenticate explicitly via paired device/account tokens, enforce scoped permissions, support immediate revocation, and apply rate limits.
2. Local-first desktop workflows, backups, Git, terminal, servers, API Workbench, and local Ollama AI must continue functioning normally when offline or logged out of cloud features.
3. No paid cloud provider or API credit balance may ever become mandatory to install or run DevStation.
