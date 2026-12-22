# DevStation — API Workbench & HTTP Request Management (Phase 6)

---

## 1. Overview

DevStation's **API Workbench** (`/api-workbench`) lets developers build, organize, validate, execute, and inspect real HTTP requests against local or remote APIs without leaving the desktop workspace. All requests execute through the local Python FastAPI agent (`httpx`), never through simulated responses.

---

## 2. Capabilities & Supported Features

### Supported HTTP Methods
- `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `HEAD`, `OPTIONS`

### Request Configuration
- **Query Parameters:** Key-value pairs with per-row enable/disable toggles.
- **Request Headers:** Key-value pairs merged with body content-type and resolved auth headers.
- **Body Types:**
  - `none`
  - `json` (format/minify helpers, inline line/column syntax error reporting, copy action)
  - `raw` (arbitrary UTF-8 text payload)
  - `form_urlencoded` (`application/x-www-form-urlencoded` UTF-8 encoding supporting repeated keys)
  - `multipart` (text fields + file attachments selected safely via Electron `window.devstationDesktop.selectFiles()`)
- **Settings:** Configurable timeout (`1s–60s`), `follow_redirects` (up to 5 hops with DNS revalidation on each hop), and `verify_tls` (enabled by default; disabling requires explicit `confirm_insecure_tls: true`).

### Authentication Methods
- **No Authentication (`none`)**
- **Bearer Token (`bearer`)** — literal secret stored in Windows DPAPI vault (`api_secrets`) or referenced via `{{variable}}` template
- **Basic Authentication (`basic`)** — username + vault-encrypted password or variable reference
- **API Key (`api_key`)** — header-based (`X-API-Key`, etc.) or query-parameter placement
- **OAuth 2.0** — marked explicitly as **Planned**; not claimed as implemented until full authorization/callback flow exists

### Environment Variables & Precedence
Variables use `{{variable_name}}` syntax in URLs, query parameters, headers, JSON/raw/form bodies, and auth fields.
- **Resolution Precedence:** `global < active environment < collection-bound environment`
- **Sensitive Variables:** Marked `is_sensitive = true`, encrypted via Windows DPAPI, masked in API responses (`••••••••` + suffix), and redacted before history logging.
- **Unresolved Variables:** Detected by `/api-workbench/validate` and `/api-workbench/execute` and surfaced cleanly without leaking resolved secrets.

### Collections, Nested Folders & Request Reuse
- Organize saved requests into collections (`ApiCollection`) and nested folders (`ApiFolder`).
- Create, edit, search, duplicate, and delete collections, folders, and saved requests.
- `ApiSavedRequest` stores credentials by `secret_ref` (`api_secrets.id`), never raw tokens/passwords.

### Response Inspector
- Displays HTTP status code, status phrase, duration (`ms`), total size, content type, and redacted final URL.
- Response tabs: **Pretty** (collapsible JSON tree + search/copy), **Raw**, **Preview** (HTML displayed safely as escaped source text—never executed or injected into active DOM; binary responses expose size/type metadata and safe download), **Headers**, and **Cookies**.
- Responses larger than `2 MB` (`2,097,152` bytes) are truncated with a clear size notice.

### Request History & Retention
- Records execution history in `api_request_history` bounded automatically to the latest **500** entries.
- Redacts passwords, tokens, secret environment variable values, and sensitive headers/query parameters (`token`, `api_key`, `password`, `authorization`, `secret`, etc.) before database persistence.
- Supports inspect snapshot, re-run in Workbench, save as saved request, delete single entry, and clear all history (with confirmation).

### Declarative API Assertions
Supports safe declarative response checks (zero arbitrary JavaScript execution):
- `status_code`
- `response_time_ms`
- `header_exists`
- `json_field_exists`
- `json_field_equals`
- `json_field_type` (`object`, `array`, `string`, `number`, `boolean`, `null`)

### Import / Export Compatibility
- **Import:** Postman Collection v2.1 (JSON) and OpenAPI 3.x (JSON or YAML) with mandatory preview mode (`preview_only: true`), unsupported feature notices (such as Postman test scripts), and zero automatic request execution.
- **Export:** Postman Collection v2.1 JSON and OpenAPI 3.0.3 JSON (exports omit encrypted secret values).

---

## 3. Network Security & Restrictions

1. **Client Context Distinction:** Trusted desktop requests (`127.0.0.1` / `::1` without `X-DevStation-Client: remote-web`) run as `local_desktop`, allowing local API testing on loopback/LAN. Paired remote browser clients (`remote_web`) are blocked from targeting loopback, private RFC1918, or `.local` / `.internal` hostnames.
2. **Metadata / Link-Local Blocking (All Contexts):** Cloud metadata, link-local (`169.254.0.0/16`, `fe80::/10`), multicast, and unspecified IPs are blocked for **every** client context, both initially and across every redirect hop.
3. **DNS Rebinding Mitigation:** Hostnames are resolved via `socket.getaddrinfo` before sending and re-validated on every HTTP redirect (`MAX_REDIRECT_HOPS = 5`).
4. **Scheme Allowlist:** Only `http://` and `https://` are permitted (`file://`, `ftp://`, `javascript:`, etc. rejected).
5. **Multipart Upload Guard:** Only approved files (<= 10 MB, non-sensitive filenames) accessible to local desktop context can be attached.

---

## 4. Known Limitations

- **OAuth 2.0:** Authorization code / PKCE / callback flows are not yet implemented; OAuth is surfaced as **Planned** while Bearer/Basic/API Key cover token and header workflows.
- **Credential Encryption Scope:** Secret encryption relies on Windows DPAPI (`CryptProtectData` tied to the current Windows user account); cross-OS vault portability is outside the Windows 11 target scope.
- **HTML & Binary Previews:** HTML bodies render strictly as escaped source text (never rendered inside iframes or active DOM) to eliminate XSS risk from untrusted API endpoints.
