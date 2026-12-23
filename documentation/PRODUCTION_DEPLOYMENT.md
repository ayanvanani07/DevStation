# Production Web & Desktop Deployment Guide

See [`documentation/PRODUCTION_DEPLOYMENT_GUIDE.md`](./PRODUCTION_DEPLOYMENT_GUIDE.md), [`documentation/WEB_DEPLOYMENT.md`](./WEB_DEPLOYMENT.md), and [`documentation/WINDOWS_INSTALLATION.md`](./WINDOWS_INSTALLATION.md) for complete environment, hosting, rollback, and installation instructions (`1.0.0-rc.1`).

## Quick Reference
- **Windows Desktop Installer:** `npm run dist:win` → outputs `dist/DevStation Setup 1.0.0-rc.1.exe` with bundled standalone `devstation-agent.exe` (`resources/agent-bin/`) and `frontend/dist/`.
- **Web Frontend Bundle (Vercel / Static HTTPS):** `npm --prefix frontend run build:web` via [`vercel.json`](../vercel.json) (`base: "/"`, `BrowserRouter` SPA fallback rewrites, security headers). Add the deployed HTTPS origin under **Settings → Network & Auth Policy** inside DevStation Desktop before pairing.
- **Optional Cloud Sync:** `OPTIONAL / NOT DEPLOYED`. Core DevStation runs 100% locally offline.
