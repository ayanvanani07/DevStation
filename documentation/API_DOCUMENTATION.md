# DevStation — API Documentation (v1)

**Base URL:** `http://127.0.0.1:8765`  
**HTTP Prefix:** `/api/v1`  
**WebSocket Prefix:** `/ws/v1`

---

## 1. HTTP Endpoints

### `GET /`
Lightweight root probe returning service identity and contract prefixes.

**Response (`200 OK`):**
```json
{
  "service": "DevStation Agent",
  "version": "0.1.0",
  "api_prefix": "/api/v1",
  "ws_events": "/ws/v1/events"
}
```

### `GET /api/v1/health`
Returns live agent status, SQLite connectivity check (`SELECT 1`), runtime storage path, and non-blocking `psutil` host metrics.

**Response (`200 OK`):**
```json
{
  "status": "healthy",
  "service": "DevStation Agent",
  "version": "0.1.0",
  "environment": "development",
  "pid": 12345,
  "uptime_seconds": 4.12,
  "timestamp": "2026-12-22T01:15:00+00:00",
  "data_dir": "C:\\Users\\user\\.devstation",
  "database": {
    "connected": true,
    "dialect": "sqlite",
    "path": "C:\\Users\\user\\.devstation\\devstation.db",
    "error": null
  },
  "system": {
    "platform": "Windows-11-...",
    "python_version": "3.13.13",
    "cpu_percent": 3.5,
    "memory_percent": 42.1,
    "memory_used_mb": 6890.2,
    "memory_total_mb": 16384.0,
    "disk_percent": 55.4
  }
}
```

### `GET /api/v1/version`
Returns service version, API/WebSocket prefixes, and runtime platform metadata.

**Response (`200 OK`):**
```json
{
  "name": "DevStation Agent",
  "version": "0.1.0",
  "api_prefix": "/api/v1",
  "ws_prefix": "/ws/v1",
  "python_version": "3.13.13",
  "platform": "Windows-11-..."
}
```

---

## 2. WebSocket Endpoints

### `WS /ws/v1/events`
Local event channel for real-time agent state updates.
- On connect: sends `{"type": "agent.connected", "version": "0.1.0", "timestamp": "..."}`.
- On `"ping"` text frame: replies with `{"type": "pong", "timestamp": "..."}`.

---

## 3. Standard Error Format

All HTTP, validation, and internal errors are normalized by `register_exception_handlers`:

```json
{
  "error": {
    "code": "http_error | validation_error | internal_error",
    "message": "Human-readable error description"
  }
}
```

Internal exceptions never return raw stack traces to the client.
