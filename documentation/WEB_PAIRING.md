# Web Pairing Architecture & Setup Guide

## How Browser-to-Desktop Pairing Works
1. **Desktop Code Initiation (`POST /api/v1/pairing/initiate`):** The DevStation Desktop app requests a single-use 8-character pairing code (`XXXX-XXXX`, 180s TTL). Only the SHA-256 digest (`code_hash`) is stored in `pairing_challenges`.
2. **Browser Request (`POST /api/v1/pairing/request`):** From a browser running the shared DevStation web frontend (`http://127.0.0.1:5173`, `http://localhost:4173`, or an explicitly allowed web origin), enter the agent URL, pairing code, and requested permission scopes (`DEFAULT_SAFE_WEB_SCOPES` by default). Rate-limited to 8 attempts per minute per client IP; 5 invalid guesses invalidate pending codes.
3. **Desktop Approval (`POST /api/v1/pairing/approve/{challenge_id}`):** Desktop receives the incoming request (`pairing.requested` over WebSocket), shows the device name, browser origin, and requested scopes, and lets the desktop user approve (optionally narrowing scopes) or reject.
4. **Single-Use Token Exchange (`POST /api/v1/pairing/exchange`):** Once approved, the browser exchanges `(challenge_id, claim_secret)` once for a 15-minute HS256 JWT access token (kept strictly in browser memory) plus an `HttpOnly` rotated 14-day refresh cookie (`devstation_refresh`) and double-submit `devstation_csrf` cookie.

## Device Revocation & Live Scope Updates
- Updating a paired device's scopes (`PUT /api/v1/security/devices/{device_id}/scopes`) takes effect on the next API request because `verify_access_token` checks live `PairedDevice.allowed_scopes` in SQLite.
- Revoking a device (`POST /api/v1/security/devices/{device_id}/revoke`) sets `PairedDevice.status = "revoked"`, invalidates all `PairedSession` records, and invokes `ws_event_hub.disconnect_device(device_id)` to close active WebSockets immediately.
