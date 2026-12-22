# Phase 10: Testing & Code Quality Management — Audit & Implementation Plan

## 1. Repository Audit Findings

### Completed Architecture (Phases 1–9)
- **Desktop (`desktop/`):** Electron shell with strict `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, and allowlisted IPC (`selectDirectory`, `selectFiles`). Renderer cannot run OS commands directly.
- **Frontend (`frontend/`):** React 19 + Vite 8 + React Router v7 (`HashRouter`), Lucide icons, Axios (`apiClient.js`), shared UI primitives (`Card`, `Button`, `Badge`, `ConfirmDialog`, `Modal`), and plain CSS monochrome tokens (`#09090B`, `#18181B`, `#F4F4F5`, `#27272A`). Navigation item `id: 'testing'` existed as a planned Phase 10 slot (`/testing`) ready to activate cleanly under `/quality`.
- **Backend Agent (`agent/`):** Python 3.13 + FastAPI + SQLAlchemy 2 + Alembic (revisions `0001` through `0006`) + SQLite in `%USERPROFILE%\.devstation\devstation.db`. Thin route handlers in `agent/src/routes/`, business services in `agent/src/services/`, adapters in `agent/src/integrations/`, shared `Activity` audit model, Windows DPAPI/redaction helpers in `agent/src/utils/secret_vault.py`, and path traversal protection in `agent/src/utils/path_security.py`.
- **WebSocket Event Bus:** `/ws/v1/events` is already exposed in `agent/main.py` (`events_websocket`). No real process execution hub or streaming broadcaster existed yet for test runs, so Phase 10 introduces a lightweight `ws_events` broadcast hub on `/ws/v1/events` alongside controlled argument-array process management.
- **Dependencies:** `pytest`, `httpx`, `SQLAlchemy`, `alembic`, `PyYAML`, `psutil` are already installed in `agent/venv`; no unnecessary Python or npm packages are needed. Standard library `xml.etree.ElementTree`, `tomllib` (Python 3.13), `json`, `re`, `shutil`, and `subprocess` cover structured test/coverage parsing (`JUnit XML`, `pytest`, `Vitest`/`Jest`, `Cobertura XML`, `LCOV`, `Coverage.py JSON`) cleanly.

### Host System Probe (Non-Destructive)
- Detected on host: `python`, `pytest` (`9.2.0` in `agent/venv` and global Python 3.13), `node`, `npm`, `npx`, `java`, plus DevStation workspace local binaries (`frontend/node_modules/.bin/vitest`, `eslint`).
- Not installed globally on host: `ruff`, `flake8`, `pylint`, `black`, `mypy`, `pyright`, `go`, `cargo`, `php`, `mvn`, `gradle`. Detection reports missing tools honestly instead of assuming presence from config files.

---

## 2. Implementation Plan

### Backend Integration Layer (`agent/src/integrations/quality/`)
- `base.py`: Normalized dataclasses/constants (`Queued`, `Running`, `Passed`, `Failed`, `Canceled`, `Error`, `Unknown`), finding severity levels, project root & target path validation (`resolve_safe_subpath`), custom command allowlist/confirmation gate, and sensitive output redaction.
- `process_manager.py`: Thread-safe process manager running `subprocess.Popen(..., shell=False)` inside validated project roots, tracking DevStation-owned PIDs/runs, applying timeouts, streaming bounded stdout/stderr over `/ws/v1/events`, enforcing output size caps + history retention, and killing only DevStation-owned process trees on cancel/timeout.
- `registry.py` & Ecosystem Detectors:
  - `javascript.py`: `vitest`, `jest`, `playwright`, `cypress`, `mocha`, `eslint`, `biome`, `prettier`, `tsc` (checking `node_modules/.bin`, `package.json`, and PATH).
  - `python.py`: `pytest`, `unittest`, `pytest-cov`, `coverage`, `ruff`, `flake8`, `pylint`, `black`, `mypy`, `pyright` (checking project `.venv`/`venv`/`env` and PATH without auto-activating or executing scripts).
  - `php.py`: `phpunit`, `phpstan`, `php-cs-fixer`, `phpcs`.
  - `java.py`: `junit` (Maven/Gradle), `checkstyle`, `spotbugs`.
  - `go.py`: `go test`, `go vet`, `golangci-lint`, `gofmt`.
  - `rust.py`: `cargo test`, `clippy`, `rustfmt`.
- Parsers (`parsers.py`): JUnit XML, Vitest/Jest JSON, Coverage.py JSON, Cobertura XML, LCOV, ESLint/Ruff/tsc/mypy/Flake8/Pylint/Go/Rust normalized parsers. Marks metrics unavailable when no structured output exists rather than parsing brittle terminal ASCII alone.

### Database & Migrations (`agent/src/models/quality.py`, `agent/alembic/versions/0007_phase10_testing_quality.py`)
- `TestRun`, `TestFinding`, `CoverageReport`, `QualityFinding`, `QualityProfile`, `QualityExecution`, plus `ToolScanSnapshot` / indexed relationships and retention trimming on `TestRun` logs.

### Services & API (`agent/src/services/`, `agent/src/routes/quality.py`)
- Services: `quality_detection_service.py`, `test_runner_service.py`, `test_result_parser_service.py`, `coverage_service.py`, `lint_service.py`, `formatter_service.py`, `type_check_service.py`, `quality_profile_service.py`, `quality_dashboard_service.py`.
- Routes under `/api/v1/quality/*` supporting synchronous or background (`async_run=true`) test execution, live polling/WebSocket updates, cancellation, re-run, coverage inspection, lint findings, confirmation-gated formatting, type checking, profiles, and transparent `Healthy` / `Needs Attention` / `Failing` / `Not Checked` status calculation.

### Frontend (`frontend/src/pages/Quality/`, `frontend/src/services/qualityService.js`)
- Routes: `/quality`, `/quality/projects`, `/quality/projects/:projectId`, `/quality/tests`, `/quality/tests/:runId`, `/quality/coverage`, `/quality/analysis`, `/quality/profiles` (plus `/testing` redirect).

---

## 3. Supported Tool Matrix & Coverage Formats

| Ecosystem | Testing | Linting | Formatting | Type Checking | Coverage |
|---|---|---|---|---|---|
| JavaScript / TypeScript | Vitest, Jest, Playwright, Cypress, Mocha | ESLint, Biome | Prettier, Biome | `tsc` | Vitest / Jest JSON summary, LCOV |
| Python | `pytest`, `unittest` | Ruff, Flake8, Pylint | Black, Ruff format | mypy, Pyright | `pytest-cov`, `coverage.py` JSON, Cobertura XML |
| PHP | PHPUnit | PHP_CodeSniffer | PHP CS Fixer | PHPStan | LCOV / Cobertura XML (disk discovery) |
| Java | JUnit (Maven / Gradle wrapper or CLI) | Checkstyle, SpotBugs | — | — | Cobertura / XML reports (disk discovery) |
| Go | `go test` | `go vet`, `golangci-lint` | `gofmt` | Go compiler via `go vet` | — |
| Rust | `cargo test` | Clippy | `rustfmt` | Cargo compiler via Clippy | — |

## 4. Security Model & Known Limitations
- Project tests, linters, type checkers, and custom scripts execute **as the current Windows user inside the validated project directory**. DevStation validates roots, blocks path traversal, disables `shell=True`, tracks only DevStation-owned PIDs, requires explicit confirmation for custom commands and formatting mutations, and redacts sensitive tokens from logs — **it does not run untrusted test suites inside an OS container/sandbox unless the user runs them inside Docker**.
- **Known Limitations:** Formatter diff previews reflect CLI check output (`black`/`ruff format` `--check --diff`, `prettier --check`, `gofmt -l`) rather than computing full synthetic git diffs for formatters that only emit file names; long-running tests executed without `--reporter=json` or `--junitxml` report raw terminal output cleanly with `parsed_available = false`.
