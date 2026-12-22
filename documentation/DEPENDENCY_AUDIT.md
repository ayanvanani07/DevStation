# DevStation — Dependency Audit (`1.0.0-rc.1`)

## 1. Python Backend (`agent/requirements.txt` & `agent/requirements-build.txt`)
Verified via `agent\venv\Scripts\pip.exe check`: **No broken requirements found.**

| Package | Version | Purpose | License |
|---|---|---|---|
| `fastapi` / `starlette` | `0.168.4` / `1.11.2` | Local REST & WebSocket API | MIT |
| `uvicorn` | `0.58.0` | ASGI server | BSD-3-Clause |
| `pydantic` / `pydantic-settings` | `2.14.4` / `2.16.4` | Schema validation & settings | MIT |
| `SQLAlchemy` | `2.1.10` | ORM & SQLite connection pooling | MIT |
| `alembic` | `1.20.1` | Schema migrations | MIT |
| `websockets` | `17.4` | WebSocket protocol support | BSD-3-Clause |
| `psutil` | `7.2.2` | Host CPU/RAM/disk/network/process inspection | BSD-3-Clause |
| `python-dotenv` | `1.2.4` | `.env` configuration support | BSD-3-Clause |
| `PyYAML` | `6.0.5` | OpenAPI YAML & config parsing | MIT |
| `PyJWT` | `2.15.1` | Paired browser HS256 JWT signing/verification | MIT |
| `httpx` | `0.29.0` | API Workbench & hosting HTTP client | BSD-3-Clause |
| `psycopg[binary]` | `3.3.10` | Optional PostgreSQL driver | LGPL-3.0-or-later |
| `PyMySQL` | `1.2.4` | Optional MySQL driver | MIT |
| `pytest` | `9.2.0` | Backend test runner (dev/test only; excluded from packaged app) | MIT |
| `PyInstaller` | `6.22.3` | Build-only standalone agent packager (`requirements-build.txt`) | GPL-2.0-with-bootloader-exception |

## 2. Node.js Desktop & Frontend (`package.json`, `frontend/package.json`)
- Verified via `npm audit --omit=dev`: **0 vulnerabilities** (root & frontend runtime).
- Runtime frontend dependencies (`axios`, `lucide-react`, `react`, `react-dom`, `react-router-dom`) are permissive MIT-licensed packages.
- Build/dev tooling (`electron`, `electron-builder`, `vite`, `vitest`, `@testing-library/*`, `eslint`) stays isolated to `devDependencies` / electron runtime packaging.
