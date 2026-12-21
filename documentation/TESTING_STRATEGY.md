# DevStation — Testing Strategy

---

## 1. Testing Layers

### Backend (`agent/tests/`)
- **Framework:** `pytest` + FastAPI `TestClient` (`httpx`)
- **Isolation:** Each test uses a temporary `tmp_path` SQLite file and log directory via `isolated_env` in `agent/tests/conftest.py` so real user data in `%USERPROFILE%\.devstation` is never touched.
- **Phase 1 Coverage:**
  - `GET /`, `GET /api/v1/health`, `GET /api/v1/version`
  - WebSocket `/ws/v1/events` handshake and ping/pong
  - SQLite initialization, table creation (`app_settings`, `agent_sessions`), and CRUD persistence
  - Default `%USERPROFILE%\.devstation` data directory resolution

### Frontend (`frontend/src/test/`)
- **Framework:** `vitest` + `@testing-library/react` + `@testing-library/jest-dom` + `jsdom`
- **Phase 1 Coverage:**
  - `OverviewPage` rendering with connected agent + SQLite metrics
  - Error banner and retry callback behavior when the agent is unreachable
  - Navigation between Overview and planned module routes
  - Sidebar collapse/expand interaction
  - `agentService` / `apiClient` request handling and error normalization

### Desktop & End-to-End Verification
- Verify `npm run lint` and `npm run build` succeed with zero errors.
- Verify live FastAPI server startup on `http://127.0.0.1:8765`, live `/api/v1/health` + `/api/v1/version` responses, and Electron launch loading the React UI.

---

## 2. Commands

```cmd
npm test              # Backend + Frontend tests
npm run test:backend  # Pytest suite
npm run test:frontend # Vitest suite
npm run lint          # ESLint check
npm run build         # Vite production bundle
```
