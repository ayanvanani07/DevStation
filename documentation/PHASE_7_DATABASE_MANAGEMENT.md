# DevStation — Phase 7: Database Management (Audit, Architecture & Reference)

---

## 1. Repository Audit Findings

Before implementing Phase 7, the existing repository (Phases 1–6) was inspected across desktop, frontend, backend, database, and security layers:

1. **Navigation & Routing Shell:**
   - `frontend/src/routes/navigation.js` already declares the `databases` item (`/databases`, `Database` icon, `phase: 7`, `implemented: false`).
   - `frontend/src/App.jsx` renders `DevStationRoutes`, currently routing `/databases` to `ModulePlaceholderPage`.
   - `frontend/src/pages/OverviewPage.jsx` summarizes active modules.
2. **Backend Agent Architecture & Storage:**
   - `agent/database/connection.py` manages Alembic migrations cleanly (`0001`–`0004`, with automatic table inspection stamping when upgrading existing SQLite databases) in `%USERPROFILE%\.devstation\devstation.db`.
   - `agent/src/utils/secret_vault.py` already provides Windows DPAPI encryption (`CryptProtectData` / `CryptUnprotectData`), `api_secrets` vault persistence (`store_secret`, `resolve_secret`, `delete_secret`), and credential redaction helpers. Reusing this vault guarantees unified DPAPI credential security without storing database passwords in plaintext tables.
   - `agent/src/utils/path_security.py` validates registered project roots and blocks protected OS/drive-root paths (`C:\`, `%USERPROFILE%`, Windows system directories). Note: `is_sensitive_filename()` intentionally flags `.db`/`.sqlite`/`.sqlite3` for Project *code browsing*, so Phase 7 validates SQLite database files via a dedicated safe path validator (`validate_sqlite_path`) bound to registered project roots, `%USERPROFILE%\.devstation`, or explicit Electron file-picker / approved local paths (excluding system/OS roots and symlink escapes).
   - `agent/src/routes/__init__.py` mounts modular routers under `/api/v1`.
3. **Desktop IPC:**
   - `desktop/main/ipc/index.js` and `desktop/preload/index.js` expose `selectDirectory()` and `selectFiles()` via strict `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`. Adding an optional `filters` argument (or separate safe SQLite filter preset) works cleanly with `selectFiles()`.
4. **Driver Availability Check (at audit time):**
   - `sqlite3` (Python stdlib) + `SQLAlchemy 2.1.10`: Available.
   - `psycopg` / `psycopg2` and `pymysql`: Not present at initial audit time; adapter registry checks driver availability at runtime, supports `psycopg` / `psycopg2` for PostgreSQL and `pymysql` for MySQL, and provides explicit driver diagnostic & install instructions whenever a driver is absent.

---

## 2. Database Architecture & Design Plan

### A. Supported Database Engines & Driver Model
| Engine | Driver / Dialect | Auth & SSL | Notes |
|---|---|---|---|
| **SQLite** | Python stdlib `sqlite3` (`sqlite+pysqlite`) | Local file path; `read_only` mode via `file:...?mode=ro&uri=true`; `busy_timeout` + `PRAGMA query_only` | No external server required. Restricted against protected system roots and drive roots. |
| **PostgreSQL** | `psycopg` (v3) / fallback `psycopg2` (`postgresql+psycopg` / `+psycopg2`) | Host, port (`5432`), database, username, DPAPI-encrypted password, SSL (`disable`, `allow`, `prefer`, `require`, `verify-ca`, `verify-full`) | `statement_timeout` & `default_transaction_read_only=on` (when read-only enabled); TLS verification enforced when `verify-ca` / `verify-full` selected. |
| **MySQL** | `pymysql` (`mysql+pymysql`) | Host, port (`3306`), database, username, DPAPI-encrypted password, SSL modes | Session read-only (`SET SESSION TRANSACTION READ ONLY`) and bounded `MAX_EXECUTION_TIME` where supported. |

### B. Adapter & Service Separation (`agent/src/`)
- `src/integrations/databases/`:
  - `base.py`: Abstract `DatabaseAdapter` contract, standardized metadata dataclasses, driver capability checks, SQL statement analyzer (single-statement enforcement, `DROP`/`TRUNCATE`/`ALTER`/`DELETE`/`UPDATE` destructive detection + confirmation requirement, row limit wrapping, SQL formatting helper), and safe value serialization (handling `NULL`, binary bytes, dates/timestamps, long text truncation).
  - `sqlite_adapter.py`: SQLite adapter using SQLAlchemy inspection + `PRAGMA` / `sqlite_master` metadata (tables, views, columns, indexes, PKs, FKs, constraints, safe capped row counts, query cancellation via `conn.interrupt()`).
  - `postgresql_adapter.py`: PostgreSQL adapter using `information_schema`, `pg_catalog`, `pg_stat_user_tables` estimates, SSL args, and backend PID cancellation (`pg_cancel_backend`).
  - `mysql_adapter.py`: MySQL adapter using `information_schema` (`TABLES`, `COLUMNS`, `STATISTICS`, `KEY_COLUMN_USAGE`), SSL args, and thread cancellation (`KILL QUERY`).
  - `registry.py`: Adapter factory + driver availability diagnostics (`GET /api/v1/databases/drivers`).
- `src/models/database_manager.py` & `alembic/versions/0005_phase7_database_management.py`:
  - `DatabaseConnection` (`database_connections`)
  - `DatabaseQueryHistory` (`database_query_history`)
  - `SavedQuery` (`saved_queries`)
- `src/services/`:
  - `database_connection_service.py`: Connection CRUD, connection testing (pre-save & saved), DPAPI credential storage (`vault:<id>`), redacted error handling, live session connect/disconnect state registry, read-only default enforcement option.
  - `database_explorer_service.py`: Schema listing, object search, table/view listing, column/index/FK/constraint inspection, relationship graph metadata.
  - `database_query_service.py`: Controlled query execution with timeout, pagination (`page`, `page_size` capped at 500 rows/page, `max_rows`), single-statement enforcement, explicit confirmation gate for destructive SQL (`confirm_destructive: true`), active query cancellation tracking, CSV/JSON export helpers, and SQL formatting.
  - `database_history_service.py`: Persistent query execution history (capped at 500 entries, credentials/parameters never logged).
  - `saved_query_service.py`: Folder-organized saved queries (`GET/POST/PATCH/DELETE`), search, and persisted reuse (never auto-executed on open).

---

## 3. Security Controls & Limitations

1. **No Plaintext Credentials:** Passwords are encrypted via Windows DPAPI in `api_secrets` (`credential_reference = "vault:<id>"`). Connection records, API responses, connection strings, history entries, and error summaries never expose plaintext passwords. Updating a connection preserves the stored credential unless `password` is supplied or `clear_password` is explicitly set.
2. **SQLite Filesystem Validation:** Paths are canonicalized and validated to reject empty paths, directory paths, drive roots, Windows/system directories, user-home root directly, and non-SQLite system config paths; allowed SQLite extensions (`.db`, `.sqlite`, `.sqlite3`, `.s3db`, `.db3`) or explicitly user-selected existing SQLite files within non-system folders are required, and a toggleable project-root / DevStation-data-dir boundary policy protects against arbitrary filesystem traversal.
3. **Destructive SQL Confirmation:** Statements containing top-level destructive verbs (`DROP`, `TRUNCATE`, `ALTER`, `DELETE`, `UPDATE`, `REPLACE`) or CTE/DDL equivalents fail with structured HTTP `409 Conflict` (`requires_confirmation: true`) unless the user explicitly confirms execution (`confirm_destructive: true`) in the UI dialog. Keyword inspection is paired with configurable **read-only connection mode** (`is_read_only`) enforced at the DB/session/driver level (`mode=ro`, `PRAGMA query_only=ON`, read-only transactions) so read-only connections block writes inside the engine itself.
4. **No Accidental Multi-Statement Execution:** Semicolon-separated multi-statements are rejected by the SQL splitter/validator (`allow_multiple_statements` is disabled) to prevent piggybacked SQL injection or unintended batch mutations.
5. **Bounded Memory & Timeouts:** Query execution clamps page sizes (`<= 500` rows), overall row caps (`<= 5,000` rows), binary/long-cell previews, and query timeouts (`1s–120s`, default `15s`).
6. **Known Limitations:**
   - Live integration verification covers SQLite end-to-end; live PostgreSQL and MySQL servers are optional on a developer workstation unless running locally, so adapter SQL/TLS/error-handling paths without an active remote daemon are verified via unit tests and driver inspection, with live PostgreSQL/MySQL server suites documented accordingly.
   - Multi-statement DDL migration scripts must be executed one statement at a time in DevStation by design.
