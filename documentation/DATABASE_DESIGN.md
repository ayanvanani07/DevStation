# DevStation — Database Design

---

## 1. Storage Engine & Location

- **Engine:** SQLite (via SQLAlchemy 2.1.x)
- **Runtime Path:** `%USERPROFILE%\.devstation\devstation.db` (resolved via `Path.home() / ".devstation" / "devstation.db"`)
- **Pragmas Enabled on Connection:**
  - `PRAGMA foreign_keys=ON;`
  - `PRAGMA journal_mode=WAL;`
- **Repository Policy:** Production databases are never stored inside `d:\DevStation` and `*.db` files are excluded in `.gitignore`.

---

## 2. Phase 1 Implemented Tables

### `app_settings`
Stores local user/application preferences in key-value form.

| Column | Type | Constraints |
|---|---|---|
| `id` | Integer | Primary Key, autoincrement |
| `key` | String(120) | Unique, Not Null, Indexed |
| `value` | Text | Not Null |
| `category` | String(64) | Not Null, Default `'general'`, Indexed |
| `created_at` | DateTime(TZ) | Not Null |
| `updated_at` | DateTime(TZ) | Not Null |

### `agent_sessions`
Tracks FastAPI agent startup/shutdown lifecycle records.

| Column | Type | Constraints |
|---|---|---|
| `id` | Integer | Primary Key, autoincrement |
| `session_id` | String(64) | Unique, Not Null, Indexed |
| `host` | String(64) | Not Null |
| `port` | Integer | Not Null |
| `pid` | Integer | Not Null |
| `status` | String(32) | Not Null, Default `'running'` |
| `started_at` | DateTime(TZ) | Not Null |
| `ended_at` | DateTime(TZ) | Nullable |
| `created_at` | DateTime(TZ) | Not Null |
| `updated_at` | DateTime(TZ) | Not Null |

---

## 3. Planned Domain Entities (Phases 2–15)

When persistent models for later phases are introduced, Alembic migrations will manage schema evolution for:
- `Project`, `ProjectTechnology`, `Workspace`, `WorkspaceProject` (Phase 2)
- `ServerConfig`, `ManagedProcess`, `CommandPreset` (Phase 4)
- `Repository` (Phase 5)
- `DatabaseConnection` (Phase 7)
- `HostingConnection`, `HostedProject`, `Deployment` (Phase 8)
- `AutomationWorkflow`, `AutomationExecution` (Phase 12)
- `Activity`, `Notification` (Phase 13)
- `Integration` (Phase 14)
