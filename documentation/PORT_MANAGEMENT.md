# DevStation Port Management & Conflict Diagnostics Guide

## Listening Port Discovery (`GET /api/v1/ports`)
DevStation enumerates active listening TCP and unbound listening UDP sockets via `psutil.net_connections(kind="inet")` and maps each socket to:
- **Port & Protocol (`TCP` / `UDP`) and Local Bind Address**
- **Owning PID, Process Name, and Executable Path** (when OS permissions permit)
- **DevStation Ownership Flag (`owned_by_devstation`)**
- **Associated Local Server & Project** when matching an active managed server

If the host OS/sandbox restricts Windows `GetExtendedTcpTable`, DevStation falls back cleanly without crashing and still probes individual TCP ports on demand via socket connect/bind diagnostics.

## Non-Destructive Conflict Resolution (`GET /api/v1/ports/{port}/check`)
- Before starting a Local Server on an `expected_port`, DevStation verifies whether the port is already bound.
- When a conflict is detected, DevStation returns HTTP `409 Conflict` with the occupying process name/PID (when accessible) and a verified open `alternative_port`.
- **No Auto-Kill:** DevStation never terminates external processes occupying a conflicting port; developers choose either to start using the suggested free port (`override_port`) or stop the external tool themselves.
