# Production Web & Desktop Deployment Guide

## 1. Local Desktop Build (Windows 11)
- Run `npm run dist:win` from repository root (`d:\DevStation`).
- Steps executed automatically:
  1. `npm run build` compiles the Vite production frontend bundle into `frontend/dist/`.
  2. `scripts/build-agent.py` compiles the standalone PyInstaller agent into `agent/dist/devstation-agent/devstation-agent.exe` with `alembic/` migrations and SQLite/PostgreSQL/MySQL drivers bundled.
  3. `electron-builder --win nsis` packages Electron + frontend + bundled agent (`resources/agent-bin`) into `dist/DevStation Setup 0.2.0.exe` and `dist/win-unpacked/`.

## 2. Shared Web Frontend Hosting
1. Copy `frontend/.env.example` to `frontend/.env.production` and set `VITE_CLIENT_MODE=web` and `VITE_AGENT_API_URL=https://your-agent-tunnel.example` (or `http://127.0.0.1:8765` for same-machine browser usage).
2. Run `npm --prefix frontend run build` and deploy `frontend/dist/` to any static HTTPS host (Netlify, Vercel, Nginx, Caddy).
3. On the user's desktop DevStation app (**Settings → Network & Auth Policy**), add the hosted HTTPS origin to **Allowed Web Origins** (wildcards rejected).
4. Pair the browser via **Settings → Web Pairing & Devices**.

## 3. Known Infrastructure Limitations
- No public cloud relay server is operated by DevStation; remote access outside localhost/LAN requires the developer's own HTTPS reverse proxy / VPN / Cloudflare Access / Tailscale tunnel.
- Code signing certificates are not bundled in repository CI; unsigned installers display standard Windows SmartScreen warnings until signed by the publisher's certificate (`CSC_LINK`).
- Remote update manifest polling stays inactive (`update_channel: "manual"`) unless `DEVSTATION_UPDATE_MANIFEST_URL` is configured with an HTTPS release manifest.
