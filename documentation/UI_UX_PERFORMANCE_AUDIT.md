# DevStation — UI/UX & System Performance Audit (Stage A & B Baseline)

## 1. Existing Architecture Inspection

### Frontend (`frontend/src/`)
- **Stack:** React `19.3.1`, Vite `8.4.5`, React Router `7.18.8`, Axios `1.22.0`, Lucide React `1.94.0`, `@xterm/xterm` `6.0.0`, plain CSS + CSS tokens (`styles/tokens.css`, `styles/global.css`). No SCSS.
- **Bottleneck #1 — Single Monolithic JS Bundle:** `App.jsx` statically imports all 40+ route modules (including heavy Terminal xterm, Automation, Databases, Monitoring, Hosting, Docker, and AI Assistant pages). Cold production build (`npm run build`, `1,772.6 ms`) outputs one **`1,354.13 KB` (`343.05 kB` gzip)** JS file triggering Vite's >500 kB chunk warning.
- **Bottleneck #2 — Duplicate WebSockets:** `Executions.jsx` (line 64) and `TestsWorkspace.jsx` (line 112) instantiate separate raw `new WebSocket(wsUrl)` connections to `/ws/v1/events` instead of sharing `hooks/useLiveEvents.js`.
- **Bottleneck #3 — Unbatched Terminal Chunk State Updates:** `TerminalXtermPanel.jsx` executes `setFallbackLog((prev) => (prev + text).slice(-16000))` on every incoming PTY WebSocket message instead of batching high-frequency chunks via `requestAnimationFrame` or interval buffering.
- **Bottleneck #4 — Missing Route Splitting, Nav Progress, Drawers, Toasts & Reduced-Motion Settings:** No `React.lazy` route splitting or `nprogress` route loading feedback; no mobile responsive sidebar drawer; `Modal.jsx` has no exit animation or trigger focus restoration; no user-selectable motion preference (`system | reduced | minimal | balanced`).

### Electron Desktop (`desktop/main/`)
- **Security Posture (Must Preserve):** `window.js` enforces `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, strict CSP headers, and navigation blocking.
- **Bottleneck #5 — Blocking Startup Window Creation:** `desktop/main/index.js` awaits `await agentManager.ensureStarted()` *before* calling `createMainWindow(PROJECT_ROOT)`, preventing the user from seeing any window during Python/Uvicorn/SQLite startup or agent boot failures. Launching the BrowserWindow immediately (`show: false` -> `ready-to-show`) while spawning the agent concurrently removes blank startup dead-time while preserving real backend connection state UI.

### Backend (`agent/`)
- **Measured Baseline Latency (`TestClient` isolated SQLite `0014`):**
  - App cold startup lifespan: `620.13 ms`
  - `GET /api/v1/health`: `28.8 ms`
  - `GET /api/v1/projects`: `24.66 ms`
  - `GET /api/v1/monitoring/dashboard`: **`433.94 ms`** (synchronously probes Docker/PSUtil metrics uncached per call)
  - `GET /api/v1/ai/hardware`: **`105.75 ms`** (spawns `nvidia-smi` subprocess on every request cleanly without short-lived TTL caching)
  - `GET /api/v1/ai/tools`: `6.48 ms`

---

## 2. Preserved Invariants

- Monochrome palette (`#09090B`, `#111113`, `#18181B`, `#202023`, `#F4F4F5`, `#A1A1AA`, `#71717A`, `#27272A`, `#3F3F46`) and plain CSS architecture.
- All existing routes (`/`, `/projects`, `/workspaces`, `/environment`, `/terminal`, `/servers`, `/git`, `/api-workbench`, `/databases`, `/hosting`, `/docker`, `/quality`, `/documentation`, `/snippets`, `/utilities`, `/automation`, `/monitoring`, `/activity`, `/assistant/*`, `/settings`) remain 100% functional.
- Electron security flags (`contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, allowlisted preload IPC) remain untouched.
