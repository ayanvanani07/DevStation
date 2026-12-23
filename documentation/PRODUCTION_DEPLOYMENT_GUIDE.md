# DevStation — Production Deployment Guide

## 1. Local Windows 11 Desktop Installer (`npm run dist:win`)

Builds the complete self-contained Windows application without requiring end users to install Python, FastAPI, Node.js, or npm:

```cmd
:: Step 1: Run complete tests & lint gates
npm run lint
npm --prefix frontend run test
agent\venv\Scripts\pytest.exe agent\tests -v
node scripts\test-desktop.js

:: Step 2: Build desktop frontend + standalone agent binary + NSIS installer
npm run dist:win
```

Outputs in `dist/`:
- `DevStation Setup 1.0.0-rc.1.exe` (NSIS interactive installer with Start Menu/Desktop shortcuts & uninstaller)
- `DevStation Setup 1.0.0-rc.1.exe.blockmap` & `latest.yml`
- `win-unpacked\DevStation.exe` & `win-unpacked\resources\agent-bin\devstation-agent.exe`
- Checksums manifest: `DevStation-1.0.0-rc.1-CHECKSUMS.sha256`

To attach an Authenticode signing certificate in CI or local release shells, provide `CSC_LINK` and `CSC_KEY_PASSWORD` environment variables prior to `npm run dist:win`. Without them, the installer builds cleanly as **unsigned** (Windows SmartScreen warning expected).

---

## 2. Web Frontend Production Deployment (Vercel)

Detailed steps in [`documentation/WEB_DEPLOYMENT.md`](./WEB_DEPLOYMENT.md):
1. Connect GitHub repository to Vercel (or run `vercel --prod` using root [`vercel.json`](../vercel.json)).
2. Configure environment variables (`VITE_CLIENT_MODE=web`, `VITE_BASE_PATH=/`, `VITE_APP_ENV=production`, `VITE_AGENT_API_URL` empty or HTTPS tunnel).
3. In Cloudflare DNS, create `CNAME` to Vercel and enforce **Full (strict)** SSL/TLS.
4. On DevStation Desktop (**Settings → Network & Auth Policy**), add the deployed `https://...` origin (persisted cleanly in SQLite and applied live to CORS).
5. Complete device pairing under **Settings → Web Pairing & Devices**.

---

## 3. Optional Cloud Infrastructure

Currently **OPTIONAL / NOT DEPLOYED**. Core local DevStation workflows run completely offline. Refer to [`documentation/CLOUD_ARCHITECTURE.md`](./CLOUD_ARCHITECTURE.md) before introducing optional sync or PostgreSQL metadata hosting.
