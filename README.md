# DevStation

**Version:** 0.1.0 (Phase 1 — Foundation and Application Shell)  
**Platform:** Windows 11 (initial target)  
**Architecture:** Electron + React (Vite) + Python (FastAPI) + SQLite

DevStation is a local-first, modular personal developer command center that unifies projects, workspaces, runtimes, servers, Git, APIs, databases, Docker, monitoring, and automation into a single desktop workspace.

---

## Current Phase Status

DevStation is currently at **Phase 1 (Foundation and Application Shell)**:
- Electron desktop shell with strict sandbox/preload isolation and managed local agent startup
- FastAPI loopback agent (`http://127.0.0.1:8765`) with `/api/v1/health`, `/api/v1/version`, and `/ws/v1/events`
- SQLite runtime database initialized in `%USERPROFILE%\.devstation\devstation.db`
- React monochrome shell with routing, Overview Dashboard, live agent health, and error/retry states
- Backend (`pytest`) and frontend (`vitest`) test suites

Modules scheduled for Phases 2–15 are clearly marked **Planned** in the UI.

---

## Project Structure

```text
DevStation/
├── desktop/        # Electron main process, window management, IPC, and preload
├── frontend/       # React 19 + Vite 8 monochrome UI
├── agent/          # Python 3.13 + FastAPI + SQLAlchemy local agent
├── shared/         # Shared API/schema contracts
├── documentation/  # Architecture, specs, database, security, API, and test docs
├── scripts/        # Helper automation scripts
└── package.json    # Root orchestration scripts
```

---

## Quick Start (Development)

### Option 1 — Run Full Desktop App (Recommended)

From the root directory (`d:\DevStation`):

```cmd
npm run dev
```

This starts the Vite frontend dev server (`http://127.0.0.1:5173`), waits for it to be ready, launches Electron, and Electron automatically starts (or attaches to) the local FastAPI agent on `http://127.0.0.1:8765`.

### Option 2 — Run Components Independently

1. **Backend Agent:**
   ```cmd
   cd agent
   venv\Scripts\activate.bat
   uvicorn main:app --reload --host 127.0.0.1 --port 8765
   ```
2. **Frontend Dev Server:**
   ```cmd
   npm run dev:frontend
   ```
3. **Desktop Window (requires frontend server running):**
   ```cmd
   npm run dev:desktop
   ```

---

## Testing & Build Commands

```cmd
npm test             # Run both backend (pytest) and frontend (vitest) suites
npm run test:backend # Run FastAPI + SQLite pytest suite
npm run test:frontend# Run React + Vitest unit tests
npm run lint         # Run ESLint across frontend
npm run build        # Build production frontend bundle (frontend/dist)
npm run pack:desktop # Build frontend and package unpacked desktop app via electron-builder
```

---

## Documentation

See [`documentation/`](./documentation) for the full specification, architecture, database design, API reference, security guidelines, UI/UX system, roadmap, and testing strategy.
