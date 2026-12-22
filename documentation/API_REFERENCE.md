# DevStation V1.0 API Reference

All HTTP endpoints live under `/api/v1` and WebSocket telemetry lives at `/ws/v1/events`.

See [`API_DOCUMENTATION.md`](./API_DOCUMENTATION.md) for the full endpoint catalog across all implemented modules:
- **System & Health:** `/health`, `/version`, `/system/backups*`, `/system/integrity`, `/system/diagnostics`, `/system/updates`
- **Pairing, Auth & Security:** `/pairing/*`, `/auth/{session,refresh,logout}`, `/security/{scopes,devices*,network}`
- **Projects & Workspaces:** `/projects*`, `/workspaces*`
- **Environment:** `/environment*`
- **Git Management:** `/git/repositories*`
- **API Workbench:** `/api-workbench*`
- **Database Management:** `/databases*`
- **Hosting & Deployment:** `/hosting*`
- **Docker & DevOps:** `/docker*`
- **Testing & Code Quality:** `/quality*`
- **Documentation & Utilities:** `/documentation*`, `/snippets*`, `/utilities*`
- **Workflow Automation:** `/automation*`
- **Monitoring & Activity:** `/monitoring*`
