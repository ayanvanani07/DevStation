# DevStation — Phase 8: Hosting & Deployment Management

---

## 1. Repository Audit Findings

Before writing Phase 8 code, the repository (Phases 1–7) was audited:

1. **Navigation & Routing (`frontend/src/routes/navigation.js`, `frontend/src/App.jsx`):**
   - `navigation.js` previously had `{ id: 'hosting', label: 'Deployments', path: '/deployments', phase: 8, implemented: false }`.
   - Phase 8 upgrades navigation cleanly to `/hosting` (`/hosting`, `/hosting/providers`, `/hosting/projects`, `/hosting/projects/:projectId`, `/hosting/deployments`, `/hosting/deployments/:deploymentId`) with a redirect alias from `/deployments` -> `/hosting` so no old links break.
2. **Existing Services Reused:**
   - **DPAPI Vault (`agent/src/utils/secret_vault.py`):** Already encrypts/decrypts secrets using Windows DPAPI (`api_secrets`, `vault:<id>`) and masks/redacts bearer tokens and secrets from URLs/logs. Reused directly for hosting provider API tokens and optional provider variable references—zero plaintext secrets in application tables.
   - **HTTP Client Dependency (`httpx==0.29.0`):** Already installed in `agent/requirements.txt`; used strictly over `https://` for Vercel, Netlify, and GitHub REST APIs with bounded timeouts and rate-limit (`Retry-After` / HTTP 429) handling. No new Python or frontend packages are required.
   - **Local Project Integration (`Project`, `Activity`):** `HostedProject.local_project_id` optionally links to `projects.id` (`ON DELETE SET NULL`), and `Activity` logs auditable deployment triggers, syncs, and config updates.
   - **Desktop Safe External Browser (`window.devstationDesktop.openExternalUrl`):** Already enforces `https:`-only validation inside Electron IPC (`desktop/main/ipc/index.js`).

---

## 2. Supported Hosting Providers & Capabilities Matrix

| Capability | Vercel (`https://api.vercel.com`) | Netlify (`https://api.netlify.com/api/v1`) | GitHub Pages (`https://api.github.com`) |
|---|---|---|---|
| Auth validation & account info | `GET /v2/user` | `GET /user` | `GET /user` |
| List & import projects/sites | `GET /v9/projects` | `GET /sites` | `GET /user/repos` + `/pages` |
| Edit build/branch settings | Yes (`PATCH /v9/projects/{id}`) | Yes (`PATCH /sites/{id}`) | Yes (`PUT /repos/{o}/{r}/pages`) |
| List & refresh deployments | Yes (`GET /v6/deployments`, `/v13/deployments/{id}`) | Yes (`GET /sites/{id}/deploys`, `/deploys/{id}`) | Yes (`GET /repos/{o}/{r}/pages/builds`) |
| Trigger deployment | Yes (`POST /v13/deployments`, branch/redeploy + target) | Yes (`POST /sites/{id}/builds`) | Yes (`POST /repos/{o}/{r}/pages/builds`, legacy branch builds) |
| Cancel active deployment | Yes (`PATCH /v12/deployments/{id}/cancel`) | Yes (`POST /deploys/{id}/cancel`) | **Not supported** (`can_cancel_deployment: false`) |
| View deployment logs | Yes (`GET /v2/deployments/{id}/events`) | Yes (deploy summary messages & error output) | Partial (`error.message` on failed build; raw build stream **not exposed**) |
| Environment variable management | Yes (`GET/POST/PATCH/DELETE /v9/v10/projects/{id}/env`) | Yes (`GET/POST/PATCH/DELETE /accounts/{slug}/env?site_id=`) | **Not supported** (static host only; `can_manage_env_vars: false`) |

---

## 3. Required Provider Permissions & Authentication

- **Vercel:** Personal Access Token (`Authorization: Bearer <token>`). Scope: Read/Write access to projects, deployments, and project environment variables (optional Team ID/Slug supported).
- **Netlify:** Personal Access Token (`Authorization: Bearer <token>`). Permissions: Sites, Deploys, Builds, and Account Environment Variables.
- **GitHub Pages:** Personal Access Token (`Authorization: Bearer <token>`, `X-GitHub-Api-Version: 2022-11-28`). Minimum scopes: `repo` (or `public_repo` + `pages` fine-grained Read/Write permission + `metadata:read`).

---

## 4. Status Normalization

All provider-specific states normalize cleanly into canonical DevStation statuses while keeping `provider_status`:

- `Queued` (Vercel `QUEUED`, Netlify `new`/`enqueued`, GitHub `queued`)
- `Building` (Vercel `INITIALIZING`/`BUILDING`, Netlify `building`/`processing`, GitHub `building`)
- `Deploying` (Netlify `uploading`/`uploaded`/`preparing`)
- `Ready` (Vercel `READY`, Netlify `ready`, GitHub `built`)
- `Failed` (Vercel `ERROR`, Netlify `error`, GitHub `errored`)
- `Canceled` (Vercel `CANCELED`, Netlify `skipped`/`canceled`)
- `Unknown` (unrecognized or missing remote status—never fabricated as `Ready`)

---

## 5. Security Controls & Known Limitations

1. **HTTPS-Only Provider Requests & Token Redaction:** Every adapter communicates exclusively over `https://`, strips credentials from exception messages/logs, and never returns plaintext API tokens or secret env values in API payloads.
2. **Explicit Deployment Confirmation:** Triggering any deployment (production or preview) requires explicit user confirmation (`confirm_deploy: true`) showing project, provider, target branch/ref, and target environment.
3. **Destructive & Production Safeguards:** Deleting/replacing environment variables requires confirmation; removing a `HostedProject` or `HostingConnection` unregisters DevStation metadata and deletes local vault tokens without deleting remote projects at Vercel, Netlify, or GitHub.
4. **No `.env` Auto-Sync & No Secret Persistence in Variables Table:** DevStation never reads or auto-uploads local `.env` files, and `EnvironmentVariableReference` stores metadata/references (`is_secret`, `variable_name`, `environment`), never raw provider secret strings.
5. **Known Limitations:**
   - Automated backend & frontend tests mock provider HTTP responses (`httpx.MockTransport` / service mocks) so real production deployments are never triggered by CI/tests.
   - GitHub Pages repositories built via custom GitHub Actions (`build_type = "workflow"`) rely on GitHub Actions workflow runs rather than `/pages/builds`; DevStation accurately reports that build type and surfaces GitHub's capability constraints.
