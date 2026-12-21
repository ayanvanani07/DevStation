# DevStation — Project & Workspace Management Module (Phase 2)

---

## 1. Overview

Phase 2 implements local-first Project & Workspace Management across Electron, React, FastAPI, and SQLite (`alembic` revision `0002`).

### Capabilities
- **Project Registration:** Register existing local directories via manual path entry or Electron's native folder picker (`window.devstationDesktop.selectDirectory()`). Never copies, moves, or modifies files on disk.
- **Read-Only Discovery:** Inspects `package.json`, `requirements.txt`, `pyproject.toml`, `Cargo.toml`, `go.mod`, `pom.xml`, `build.gradle(.kts)`, `composer.json`, `Gemfile`, `Dockerfile`/`compose.yaml`, and `.git` across root and 1-level child directories (skipping `node_modules`, `venv`, `.git`, `dist`, `build`). Unidentifiable directories report `unknown` rather than guessing frameworks.
- **Project Dashboard & Details:** Search, sort (`updated_at`, `last_opened`, `name`, `created_at`), filter by technology/category/favorites, Grid/List views, Recently Opened bar, and 6 Project Details tabs (`Overview`, `Technologies`, `Project Structure`, `Git Information`, `Project Settings`, `Activity`).
- **OS & Editor Actions:** Open project folder in Explorer and launch detected code editors (VS Code, Cursor, Windsurf, PyCharm, IntelliJ IDEA, Sublime Text, Zed) when actually installed.
- **Workspaces:** Create, edit, delete, set default, track recently used workspaces, search workspace projects, and assign projects to multiple workspaces. Deleting a workspace or unregistering a project never deletes physical directories.

---

## 2. Security Boundaries

1. **Root Directory Validation (`agent/src/utils/path_security.py`):**
   - Rejects nonexistent paths, files, unreadable directories, drive roots (`C:\`, `/`), user home root, and protected OS directories (`Windows`, `Program Files`, `ProgramData`, `/bin`, `/etc`, etc.).
   - Prevents duplicate registrations using OS-normalized case-safe paths (`os.path.normcase(os.path.normpath(...))`).
2. **Structure Browsing & Traversal Protection:**
   - `resolve_safe_subpath` resolves paths strictly inside the registered project root (`is_relative_to`) and rejects `..`, absolute subpaths, or symlink escapes with `403`.
   - Sensitive files (`.env`, `.env.*` except `.env.example`, `*.pem`, `*.key`, `*.pfx`, `*.p12`, `id_rsa`, `*secret*`, `*credential*`, `*.db`, `*.sqlite`) are flagged `is_sensitive` and blocked (`403`) from file previews.
   - Files are never executed during discovery or browsing.
3. **Electron Preload:** Only `devstation:dialog:select-directory` was added to the allowlisted preload bridge (`window.devstationDesktop.selectDirectory()`).

---

## 3. Database Relationships

```text
projects (1) <---> (N) project_technologies   [CASCADE DELETE]
projects (1) <---> (N) workspace_projects     [CASCADE DELETE]
workspaces (1) <-> (N) workspace_projects     [CASCADE DELETE]
projects (1) <---> (N) activities             [SET NULL on project delete]
```
