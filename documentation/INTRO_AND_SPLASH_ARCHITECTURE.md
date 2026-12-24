# DevStation Branded Intro, Splash Screen & Startup Animation Architecture

## 1. Visual Identity & Motion Design
- **Brand Mark (`BrandLogoReveal`):** Sharp minimalist geometric terminal glyph (rounded hairline frame `#27272A`/`#F4F4F5`, inner command prompt chevron `>_` in crisp `#F4F4F5`) rendered via inline vector SVG so zero external asset fetches occur during boot.
- **Wordmark (`BrandNameReveal`):** Uppercase `DEVSTATION` display lettering with subtle letter-spacing reveal (`transform` + `opacity` only), paired with monospace `LOCAL-FIRST DEVELOPER COMMAND CENTER` caption.
- **Palette:** Strict DevStation monochrome (`#09090B` background, `#111113`/`#18181B` surface framing, `#F4F4F5` primary foreground, `#A1A1AA`/`#71717A` secondary, `#27272A` borders, `#F87171` subtle error accent only for genuine failures).
- **Progress Indicator (`IntroProgressIndicator`):** Indeterminate precision hairline scan bar (no fake percentages).
- **Reuse:** Shares `DevStationMotionProvider`, `DURATIONS`, `EASINGS`, `TRANSITIONS`, and `useMotionPreference` cleanly; no additional animation packages introduced.

---

## 2. Desktop Electron Startup State Machine

```text
app.whenReady()
  ├── Read userData/intro-preferences.json
  ├── [showDesktopSplash = true] -> createSplashWindow() (singleton, sandboxed, strict CSP)
  ├── createMainWindow(autoShow = !showDesktopSplash)
  └── Concurrent Readiness Gates:
        1. main_process_ready (immediate)
        2. renderer_ready (mainWindow once 'ready-to-show')
        3. agent_ready (agentManager.ensureStarted() -> /api/v1/health)
        4. timeout guard (18s ceiling so user is never trapped)
           ├── Success (renderer + agent healthy) -> brief crisp settle -> show mainWindow -> close splash
           └── Failure / Timeout -> display IntroErrorState (real error + Retry / Open Anyway / Quit)
```

### Security Isolation
- `desktop/preload/splashPreload.js` exposes ONLY `devstationSplash` (`onStatus`, `getInitialState`, `retryStartup`, `continueAnyway`, `quitApp`).
- `splashWindow` runs with `nodeIntegration: false`, `contextIsolation: true`, `sandbox: true`, `webSecurity: true`, external navigations denied, and strict CSP (`default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'`).

---

## 3. Website Opening Intro Architecture

```text
Website Load -> WebsiteIntroCoordinator
  ├── Checks isDesktopClient() -> suppressed automatically on Electron boot (Desktop splash handles it)
  ├── Checks introPrefs.showWebsiteIntro & sessionStorage('devstation_web_intro_seen')
  ├── Mounts non-blocking overlay while <AppShell /> & routes initialize underneath
  ├── Evaluates readiness:
  │     - DOM shell + root mounted
  │     - document.fonts.ready (bounded non-blocking race, <= 450ms)
  │     - agentState probe (bounded <= 1100ms for paired web; immediate exit on unpaired static site!)
  │     - Hard max duration guard (<= 3500ms)
  └── Smooth exit transition (IntroTransition) -> marks session complete
```

- **Replay & Preferences:** Stored in `localStorage` (`devstation.intro.preferences`) and synced cleanly to Electron `intro-preferences.json` via IPC when running inside Desktop so Desktop startup splash respects changes on the next launch.
