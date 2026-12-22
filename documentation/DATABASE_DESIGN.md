# DevStation — Database Design

---

## 1. Storage Engine, Location & Migrations

- **Engine:** SQLite (via SQLAlchemy 2.1.10)
- **Migrations:** Alembic `1.20.1` (`agent/alembic.ini`, `agent/alembic/versions/`)
  - `0001_phase1_system_tables.py`: `app_settings`, `agent_sessions`
  - `0002_phase2_projects_workspaces.py`: `projects`, `project_technologies`, `workspaces`, `workspace_projects`, `activities`
  - `0003_phase5_git_repositories.py`: `repositories`
  - `0004_phase6_api_workbench.py`: `api_secrets`, `api_collections`, `api_folders`, `api_saved_requests`, `api_environments`, `api_environment_variables`, `api_request_history`
  - `0005_phase7_database_management.py`: `database_connections`, `database_query_history`, `saved_queries`
  - `0006_phase8_hosting_deployment.py`: `hosting_connections`, `hosted_projects`, `deployments`, `deployment_log_references`, `environment_variable_references`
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

### API Workbench Tables (Phase 6)
- **`api_secrets`**: Stores Windows DPAPI-encrypted secret blobs (`id`, `encrypted_blob`, `masked_hint`, timestamps). Never exposes raw values in queries or JSON responses.
- **`api_collections`**: Saved HTTP request collections (`id`, `name`, `description`, `workspace_id` FK -> `workspaces.id` `ON DELETE SET NULL`, timestamps).
- **`api_folders`**: Self-referential folder tree inside collections (`id`, `collection_id` FK -> `api_collections.id` `ON DELETE CASCADE`, `parent_folder_id` FK -> `api_folders.id` `ON DELETE CASCADE`, `name`, `position`, timestamps).
- **`api_saved_requests`**: Reusable HTTP request specs (`id`, `collection_id` FK -> `api_collections.id` `ON DELETE CASCADE`, `folder_id` FK -> `api_folders.id` `ON DELETE SET NULL`, `name`, `method`, `url`, `request_configuration` JSON storing `secret_ref`, `position`, timestamps).
- **`api_environments`**: Variable scopes (`id`, `name`, `description`, `is_active`, `scope` [`global` | `environment` | `collection`], `collection_id` FK -> `api_collections.id` `ON DELETE CASCADE`, timestamps).
- **`api_environment_variables`**: Scoped variables (`id`, `environment_id` FK -> `api_environments.id` `ON DELETE CASCADE`, `key`, `plain_value`, `secret_id` FK -> `api_secrets.id` `ON DELETE SET NULL`, `is_sensitive`, unique `(environment_id, key)`, timestamps).
- **`api_request_history`**: Redacted execution logs capped to 500 entries (`id`, `saved_request_id` FK `ON DELETE SET NULL`, `collection_id` FK `ON DELETE SET NULL`, `request_name`, `method`, `redacted_url`, `status_code`, `duration_ms`, `response_size`, `response_content_type`, `execution_status`, `error_message`, `redacted_request_snapshot` JSON, `assertions_summary` JSON, `executed_at`).

### Database Management Tables (Phase 7)
- **`database_connections`**: Saved SQLite, PostgreSQL, and MySQL connection profiles (`id`, `name` unique, `database_type`, `host`, `port`, `database_name`, `username`, `sqlite_file_path`, `credential_reference` pointing to DPAPI `api_secrets`, `ssl_configuration` JSON, `is_read_only`, `last_connected_at`, timestamps). Never stores plaintext passwords.
- **`database_query_history`**: Execution history capped to 500 entries (`id`, `connection_id` FK `ON DELETE CASCADE`, `query_text`, `execution_status`, `execution_duration`, `returned_row_count`, `error_summary`, `executed_at`).
- **`saved_queries`**: Persistent folder-organized queries (`id`, `name`, `description`, `query_text`, `connection_id` FK `ON DELETE SET NULL`, `folder_name`, timestamps).

### Hosting & Deployment Tables (Phase 8)
- **`hosting_connections`**: Connected provider accounts (`id`, `provider`, `name` unique, `account_id`, `account_name`, `account_metadata` JSON, `credential_reference` pointing to DPAPI `api_secrets`, `connection_status`, `last_error`, `connected_at`, `last_synced_at`, timestamps).
- **`hosted_projects`**: Imported sites (`id`, `hosting_connection_id` FK `ON DELETE CASCADE`, `local_project_id` FK -> `projects.id` `ON DELETE SET NULL`, `provider_project_id`, `name`, `repository_url`, `production_url`, `framework`, `production_branch`, `configuration_metadata` JSON, `last_synced_at`, unique `(hosting_connection_id, provider_project_id)`, timestamps).
- **`deployments`**: Synced/triggered deployments (`id`, `hosted_project_id` FK `ON DELETE CASCADE`, `provider_deployment_id`, `branch`, `commit_reference`, `environment`, `deployment_status`, `provider_status`, `deployment_url`, `trigger_type`, `started_at`, `completed_at`, `last_synced_at`, unique `(hosted_project_id, provider_deployment_id)`).
- **`deployment_log_references`**: Metadata references & bounded summaries for fetched provider logs (`id`, `deployment_id` FK `ON DELETE CASCADE`, `provider_log_endpoint`, `log_summary`, `last_fetched_at`, timestamps).
- **`environment_variable_references`**: Remote variable metadata (`id`, `hosted_project_id` FK `ON DELETE CASCADE`, `provider_variable_id`, `variable_name`, `environment`, `is_secret`, unique `(hosted_project_id, variable_name, environment)`, timestamps). Never stores secret values.

---

## 4. Planned Domain Entities (Future Phases)

`ServerConfig`, `ManagedProcess`, `CommandPreset`, `AutomationWorkflow`, `AutomationExecution`, `Notification`, `Integration`.
