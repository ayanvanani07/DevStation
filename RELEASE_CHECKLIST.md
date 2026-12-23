# DevStation Release Checklist (`1.0.0-rc.1`)

See [`documentation/RELEASE_CHECKLIST.md`](./documentation/RELEASE_CHECKLIST.md) for the complete release readiness gate register.

## Summary Gates
- [x] Phases 1–15 and Optional Phase 21 AI implemented without mock shortcuts or placeholder telemetry.
- [x] Electron sandbox/CSP/preload isolation, dynamic loopback port fallback, and rotating redacted desktop logs verified (`scripts/test-desktop.js`).
- [x] FastAPI live CORS + persisted SQLite network policy, startup config validation, 10 MB ingress cap, and DPAPI secret vault verified (`test_production_readiness.py`, `test_phase14_security.py`).
- [x] SQLite WAL, `PRAGMA foreign_keys=ON`, Alembic `0001 -> 0014` migrations, automatic pre-migration safety backups, and online restore verified.
- [x] Separate Desktop (`base: './'`) and Web (`base: '/'`, `vercel.json`) frontend builds + `71/71` Vitest specs + `0` ESLint issues verified.
- [x] CI/CD workflows (`.github/workflows/{ci,web-deploy,desktop-release,security}.yml`) added.
- [ ] Windows publisher Authenticode signing (`CSC_LINK` not supplied — builds are unsigned).
- [ ] Live Vercel web hosting & clean Windows VM installer QA (requires external hosting secrets / clean test VM).
