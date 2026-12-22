# Third-Party Notices & Open-Source Licenses

DevStation incorporates open-source software components from the Python and Node.js ecosystems. All included runtime dependencies carry permissive open-source licenses (MIT, BSD-3-Clause, Apache-2.0, ISC, LGPL-3.0-or-later for optional PostgreSQL driver `psycopg[binary]`).

## Python Agent Runtime (`agent/requirements.txt`)
- **FastAPI / Starlette** (MIT License) — HTTP/WebSocket API server framework
- **Uvicorn** (BSD-3-Clause) — ASGI server runtime
- **Pydantic / Pydantic Settings** (MIT License) — Schema and environment validation
- **SQLAlchemy / Alembic** (MIT License) — SQLite persistence and schema migrations
- **PyJWT** (MIT License) — HS256 paired browser token signing and verification
- **HTTPX** (BSD-3-Clause) — Controlled HTTP request execution and hosting provider API client
- **psutil** (BSD-3-Clause) — Host system resource and process telemetry
- **PyYAML** (MIT License) — YAML parsing and OpenAPI inspection
- **python-dotenv** (BSD-3-Clause) — Local environment configuration support
- **websockets** (BSD-3-Clause) — WebSocket event hub transport
- **PyMySQL** (MIT License) — Optional MySQL database driver
- **psycopg[binary]** (LGPL-3.0-or-later) — Optional PostgreSQL database driver

## Desktop & Web Frontend (`package.json`, `frontend/package.json`)
- **Electron** (MIT License) — Cross-platform sandboxed desktop shell
- **React / React DOM / React Router DOM** (MIT License) — User interface and routing
- **Axios** (MIT License) — HTTP client
- **Lucide React** (ISC License) — Iconography

## Build Tooling (Excluded from User Application Data, Bundled Tooling Notices)
- **PyInstaller** (GPL-2.0-or-later with Bootloader Exception — allows distributing compiled executables cleanly)
- **Vite / electron-builder / ESLint / Vitest / pytest** (MIT / Apache-2.0 build & test tooling)
