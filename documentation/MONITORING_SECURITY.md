# Monitoring Security & Process Safety

## Process Termination Safeguards
- DevStation **never** permits terminating arbitrary external or Windows OS processes from the frontend or HTTP API.
- Protected OS processes (`PID 0`, `PID 4`, `System`, `smss.exe`, `csrss.exe`, `wininit.exe`, `services.exe`, `lsass.exe`, `winlogon.exe`, `svchost.exe`, `explorer.exe`, `dwm.exe`, `fontdrvhost.exe`, `audiodg.exe`) are unconditionally blocked with **HTTP 403**.
- Stopping the DevStation Agent itself via the monitor endpoint is blocked with **HTTP 409**.
- Only explicitly registered DevStation child processes (e.g., Phase 10 managed `TestRun` subprocesses or explicitly registered worker PIDs) can be stopped, and only when `{ "confirm": true }` is supplied (returns **HTTP 409** without confirmation).

## Secret & Credential Redaction
- Process command lines (`sanitize_command_line`) redact `--token`, `--password`, `--passwd`, `--secret`, `--api-key`, `KEY=VALUE` secret patterns, and embedded URL credentials (`scheme://user:pass@host`) before reaching the API response.
- Structured `ActivityEvent` details and unified timeline messages strip sensitive JSON keys (`token`, `secret`, `password`, `auth`, `cookie`, `credential`, `api_key`, `private_key`, `passphrase`) and Bearer/URI credentials.
- API Workbench headers/bodies and DB query bound parameters remain excluded from the activity feed.
