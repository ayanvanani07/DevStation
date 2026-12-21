# DevStation — Database Design

---

## 1. Storage Engine, Location & Migrations

- **Engine:** SQLite (via SQLAlchemy 2.1.10)
- **Migrations:** Alembic `1.20.1` (`agent/alembic.ini`, `agent/alembic/versions/`)
  - `0001_phase1_system_tables.py`: `app_settings`, `agent_sessions`
  - `0002_phase2_projects_workspaces.py`: `projects`, `project_technologies`, `workspaces`, `workspace_projects`, `activities`
  - `0003_phase5_git_repositories.py`: `repositories`
- **Runtime Path:** `%USERPROFILE%\.devstation\devstation.db`
- **Pragmas Enabled:** `PRAGMA foreign_keys=ON;` and `PRAGMA journal_mode=WAL;`

---

## 2. Phase 1 Tables

- **`app_settings`**: Persisted key-value preferences (`id`, `key`, `value`, `category`, timestamps).
- **`agent_sessions`**: Tracks FastAPI agent lifecycle sessions (`id`, `session_id`, `host`, `port`, `pid`, `status`, `started_at`, `ended_at`, timestamps).

---

## 3. Phase 2 Tables

### `projects`
Registered local project metadata (never owns or deletes disk files).
- `id` (PK), `name` (indexed), `path` (unique, indexed), `normalized_path` (unique, indexed), `description`, `category` (indexed), `primary_technology` (indexed), `detected_technologies` (JSON), `detected_frameworks` (JSON), `package_manager`, `tags` (JSON), `has_git`, `git_branch`, `git_remote_url`, `is_favorite` (indexed), `last_opened_at` (indexed), `created_at`, `updated_at`.

### `project_technologies`
Normalized detected languages, frameworks, runtimes, package managers, containers, and VCS.
- `id` (PK), `project_id` (FK -> `projects.id`, `ON DELETE CASCADE`), `name`, `category`, `version`, `detection_source`.
- Unique constraint: `uq_project_tech_source(project_id, name, category, detection_source)`.

### `workspaces`
Logical project groups.
- `id` (PK), `name` (unique, indexed), `description`, `is_default` (indexed), `last_used_at` (indexed), `created_at`, `updated_at`.

### `workspace_projects`
Many-to-many association between `workspaces` and `projects`.
- `id` (PK), `workspace_id` (FK -> `workspaces.id`, `ON DELETE CASCADE`), `project_id` (FK -> `projects.id`, `ON DELETE CASCADE`), `added_at`.
- Unique constraint: `uq_workspace_project(workspace_id, project_id)`.

### `activities`
Auditable log of real operations (`project.registered`, `project.updated`, `project.refreshed`, `project.opened_folder`, `project.opened_editor`, `workspace.created`, `workspace.project_added`, `git.commit_created`, `git.pushed`, etc.).
- `id` (PK), `entity_type`, `entity_id`, `project_id` (FK -> `projects.id`, `ON DELETE SET NULL`), `action`, `message`, `created_at`.

### `repositories` (Phase 5)
Registered local Git repositories linked optionally to a `Project` (`ON DELETE SET NULL`). Never stores credentials.
- `id` (PK), `project_id` (FK -> `projects.id`, indexed), `repository_path` (unique, indexed), `normalized_path` (unique, indexed), `repository_name` (indexed), `current_branch`, `default_branch`, `latest_commit_hash`, `latest_commit_message`, `last_scanned_at`, `created_at`, `updated_at`.

---

## 4. Planned Domain Entities (Future Phases)

`ServerConfig`, `ManagedProcess`, `CommandPreset`, `DatabaseConnection`, `HostingConnection`, `HostedProject`, `Deployment`, `AutomationWorkflow`, `AutomationExecution`, `Notification`, `Integration`.
