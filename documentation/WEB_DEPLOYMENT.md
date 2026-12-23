# DevStation — Web Hosting & Deployment Guide

DevStation's React + Vite web interface deploys as a static single-page application (SPA) to **Vercel** (or any HTTPS static host) and connects to a user's explicitly paired desktop DevStation Agent.

> [!IMPORTANT]
> **Do not deploy `agent/` (FastAPI) onto Vercel or frontend hosting.** Machine-level operations (filesystems, ConPTY terminals, Git repositories, Docker, SQLite) remain strictly on the user's workstation inside the local DevStation Agent.

---

## 1. Repository Hosting Configuration

- **Recommended Vercel Dashboard Import (`Root Directory = frontend`):** [`frontend/vercel.json`](../frontend/vercel.json)
  - Sets `framework`: `vite`, `installCommand`: `npm ci`, `buildCommand`: `npm run build:web`, `outputDirectory`: `dist`
  - Includes SPA fallback rewrite (`/(.*) -> /index.html`) and HTTP security headers so selecting `frontend` as the standalone Vercel project works out of the box without deploying `agent/`.
- **Repo-Root CLI / Actions Config:** Root [`vercel.json`](../vercel.json)
  - `installCommand`: `if [ -d frontend ]; then cd frontend; fi && npm ci`
  - `buildCommand`: `if [ -d frontend ]; then cd frontend; fi && npm run build:web` (runs `vite build --mode web` with `base: "/"`)
  - `outputDirectory`: `frontend/dist`
  - SPA fallback rewrite (`/(.*) -> /index.html`) so direct navigation and browser refresh on `/projects`, `/terminal`, `/servers`, `/git`, `/api-workbench`, `/databases`, `/docker`, `/quality`, `/documentation`, `/automation`, `/monitoring`, `/assistant`, `/integrations`, and `/settings` render via `BrowserRouter` without 404s.
  - Security response headers: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, `Strict-Transport-Security`, and immutable cache headers (`31536000s`) for hashed `/assets/*`.

---

## 2. Deployment Architecture (Vercel + GitHub + Cloudflare)

1. **Source Control & Automation:** GitHub Actions (`.github/workflows/web-deploy.yml`) validates lint, unit tests, and `build:web`, deploys previews on pull requests, and deploys production only from `main` (or manual `workflow_dispatch`) when `VERCEL_TOKEN`, `VERCEL_ORG_ID`, and `VERCEL_PROJECT_ID` secrets are configured.
2. **Static Edge Hosting (Vercel):** Serves `frontend/dist/` over HTTPS with automatic SPA fallback.
3. **DNS & Custom Domain (Cloudflare + Vercel):**
   - Add domain in Vercel Project → **Settings → Domains** (e.g., `devstation.example.com`).
   - Create Cloudflare DNS `CNAME` pointing to Vercel's assigned target (or `A` record as instructed by Vercel), keeping SSL/TLS mode at **Full (strict)**.
4. **Environment Variables (Vercel Project Settings):**
   - `VITE_CLIENT_MODE=web`
   - `VITE_BASE_PATH=/`
   - `VITE_APP_ENV=production`
   - Leave `VITE_AGENT_API_URL` empty (recommended, so each user pairs cleanly in **Settings → Web Pairing**), or set a dedicated HTTPS tunnel origin if organization-scoped. **Never set `127.0.0.1` in public production env vars.**

---

## 3. Manual CLI Preview & Production Verification

```cmd
:: Validate locally with production web base path
npm --prefix frontend run validate

:: Preview compiled web bundle locally
npm --prefix frontend run preview -- --host 127.0.0.1 --port 4173
```

After deploying to staging/production URL:
1. Open `/` and confirm zero console errors and zero `127.0.0.1` network requests from public domain before pairing.
2. Navigate directly to nested routes (`/projects`, `/git`, `/api-workbench`, `/integrations`, `/settings`) and press `F5` (hard reload) to verify SPA rewrites + `/assets/*` MIME types.
3. Verify security headers using `curl -I https://your-deployed-url/`.
4. Test pairing: in DevStation Desktop **Settings → Network & Auth Policy**, add the deployed `https://...` origin, then pair under **Settings → Web Pairing**. Verify desktop-only endpoints (backups, folder picker, device revocation) clearly show browser restrictions (`403` / Desktop-only notice).

---

## 4. Rollback Procedure

### Vercel Instant Rollback
1. Open **Vercel Dashboard → Project → Deployments** (or run `vercel rollback <previous-deployment-url> --token="$VERCEL_TOKEN"`).
2. Promote the last verified green production deployment.
3. Verify `/` and `/settings` return HTTP `200` and old asset hashes resolve cleanly.

### GitHub Revert Rollback
1. Revert the offending commit on `main` (`git revert <sha>`) and push; `.github/workflows/web-deploy.yml` re-runs validation before updating production.
