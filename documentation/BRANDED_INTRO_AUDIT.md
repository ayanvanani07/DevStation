# DevStation Branded Intro & Startup Splash — Repository Audit

**Audit Date:** 2026-12-23  
**Platform Audited:** Windows 11 (`x64`) + Electron `45.8.2` + React `19.3.1` + Vite `8.4.5`

---

## 1. Existing Architecture Findings

### Electron Desktop Layer (`desktop/`)
- **`desktop/main/index.js`**: Acquires `app.requestSingleInstanceLock()`, registers IPC handlers, creates `mainWindow` (`createMainWindow`), and spawns the Python FastAPI agent via `agentManager.ensureStarted()`. Currently, `mainWindow` uses `show: false` + `once('ready-to-show')` directly with **no startup splash window**, meaning cold agent or bundle startup lacks immediate branded visual feedback.
- **`desktop/main/window.js`**: Enforces strict BrowserWindow security (`contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, `webSecurity: true`, popup/navigation allowlists, packaged CSP without `'unsafe-eval'`, and `#09090B` dark background).
- **`desktop/preload/index.js`**: Exposes a tight allowlist on `window.devstationDesktop`. Splash windows must remain even more isolated and never inherit desktop agent/dialog/shell privileges.
- **`package.json`**: Electron Builder bundles `desktop/**/*`, `frontend/dist/**/*`, and `build/icon.ico`. Adding `desktop/splash/*` requires zero build pipeline restructuring.

### React Motion & Shell Layer (`frontend/src/`)
- **`frontend/src/motion/`**: A complete centralized motion system already exists:
  - `DevStationMotionProvider` (`MotionContext.jsx`) + `useMotionPreference()`
  - `DURATIONS`, `DURATIONS_MS`, `EASINGS`, `SPRINGS`, `TRANSITIONS`, `MOTION_VARIANTS`
  - `resolveVariants()` honoring `'system' | 'reduced' | 'minimal' | 'balanced'` and OS `prefers-reduced-motion: reduce`.
- **`frontend/src/pages/Settings/SettingsPage.jsx`**: Already includes the `motion` (`Motion & Accessibility`) tab powered by `useMotionContext()`.
- **`frontend/src/styles/tokens.css` & `global.css`**: Monochrome palette (`--bg-primary: #09090B`, `--surface-primary: #18181B`, `--text-primary: #F4F4F5`, `--border-primary: #27272A`) and `'Inter'` + `'JetBrains Mono'` font stacks.

---

## 2. Gaps Addressed by This Implementation

1. **No Cold-Boot Desktop Splash Window:** Add a singleton, sandboxed native Electron splash window that launches immediately, visualizes actual main/renderer/agent readiness without fake % progress, handles startup errors/timeouts with retry/continue options, and transitions smoothly to `mainWindow`.
2. **No Website First-Visit Branded Intro:** Add session-scoped, non-blocking React intro overlay integrated into `frontend/src/motion/` supporting direct internal routes, keyboard Skip (`Escape`), timeout protection, and live replay.
3. **No User Intro Controls in Settings:** Extend Settings -> Motion & Accessibility with persistent Desktop splash and Website intro toggles, animation reduction controls, and Replay triggers synchronized cleanly with Desktop IPC preferences.
