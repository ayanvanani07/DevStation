# DevStation Process Management Guide

## Process Monitoring & Ownership Model
DevStation tracks OS and development processes cleanly via `agent/src/monitoring/process_monitor.py` (`GET /api/v1/processes` and `GET /api/v1/monitoring/processes`) with UI pages at `/processes` and `/monitoring/processes`.

### Categories & Filters
- **All Processes**
- **DevStation Owned Only** (`owned_by_devstation: true`): Child processes directly spawned by DevStation Terminal sessions (`source_module="terminal"`), Local Servers (`source_module="servers"`), or Quality runners (`source_module="quality"`).
- **Development**, **Node.js**, **Python**, **Java**, **Docker**, **Database**

### Safety Boundaries
- DevStation **never terminates Windows system processes** (`PID 0`, `PID 4`, `System`, `smss.exe`, `csrss.exe`, `wininit.exe`, `services.exe`, `lsass.exe`, `svchost.exe`, `explorer.exe`) or external applications it does not own (`403 Forbidden`).
- Stopping an owned process (`POST /api/v1/processes/{pid}/stop`) requires explicit user confirmation (`confirm: true`), attempts graceful termination before escalating if requested, and logs the action to unified `ActivityEvent`.
- Command lines returned by the API pass through `sanitize_command_line()` to strip tokens, passwords, and URL credentials.
