# Phase 11: Documentation & Developer Utilities — Audit & Implementation Plan

## 1. Repository Audit Findings

### Completed Architecture Reused (Phases 1–10)
- **Path Security & Sensitive File Filtering (`agent/src/utils/path_security.py`):** Already provides `validate_project_directory`, `resolve_safe_subpath`, and `is_sensitive_filename` (allowing `.env.example`/`.env.sample`/`.env.template` while excluding `.env`, `.env.*`, keys, certs, SQLite files, and secret manifests). Phase 11 reuses these primitives directly across doc discovery, reading, writing, searching, and config inspection.
- **OpenAPI 3.x Parsing (`agent/src/services/api_import_export_service.py`):** Already parses JSON/YAML specs via stdlib `json` + `PyYAML 6.0.5` and validates OpenAPI 3.x structure cleanly. Phase 11 adds dedicated OpenAPI endpoint/schema inspection on top of `PyYAML` without duplicating Phase 6's HTTP execution engine, and opens selected endpoints directly into `APIWorkbenchPage` via `location.state.rerunRequest`.
- **Editor & Project Reuse:** Reuses `system_actions.open_project_in_editor` (when launching external editors for documentation) and Phase 2 `Project` metadata (`primary_technology`, `detected_frameworks`, `package_manager`) for non-AI README/doc template generation.
- **Frontend Navigation (`frontend/src/routes/navigation.js`):** Existing planned items `id: 'docs'` (`/docs`) and `id: 'utilities'` (`/utilities`) transition cleanly to active routes under `/documentation/*`, `/snippets/*`, and `/utilities/*` (with `/docs` redirecting to `/documentation`).
- **Dependencies:** `PyYAML==6.0.5` is already installed in `agent/venv`; Python stdlib `hashlib`, `html`, `re`, `json`, `urllib.parse` cover server-side Markdown sanitization, OpenAPI/YAML validation, and utilities without adding third-party dependencies. Client-side utilities run locally in the browser using native Web Crypto / `js` where appropriate, plus focused local FastAPI `/utilities/*` endpoints only where server capabilities (YAML via `PyYAML`, Python `re` / cryptographic hashing if chosen) add real value without sending user content externally.

---

## 2. Implementation Plan

### Database Models & Migration (`agent/src/models/documentation.py`, `agent/alembic/versions/0008_phase11_documentation_utilities.py`)
- `DocumentationHistory`: Tracks recently opened, created, generated, or edited project documentation files.
- `CodeSnippet`: Stores reusable code snippets with language, tags, optional `project_id`, `is_favorite`, and timestamps (never auto-executed).
- `DocumentationTemplate`: Stores built-in/custom editable Markdown documentation templates.
- `DocumentationIndex`: Incremental metadata + sanitized heading/snippet index keyed by `(project_id, file_path)` with `content_hash` so ignored/secret/binary files are never indexed.

### Backend Integrations & Services (`agent/src/integrations/documentation/`, `agent/src/services/`)
- `documentation_discovery_service.py`: Safe project root scanning for Markdown, README/CONTRIBUTING/CHANGELOG/LICENSE/SECURITY/CODE_OF_CONDUCT, `docs/`, `documentation/`, OpenAPI files, and project configs while skipping ignored dirs (`node_modules`, `.git`, `venv`, `.venv`, `dist`, `build`, `__pycache__`, etc. + user-supplied ignore dirs) and sensitive files.
- `documentation_file_service.py` & `markdown_service.py`: Safe reading (bounded `512 KB`), sanitized GFM-aware HTML rendering (strips `<script>`, `<iframe>`, `<object>`, `on*` handlers, `javascript:` URIs, and remote `http(s)://` images by default), save/create with explicit `409` overwrite confirmation, and export.
- `documentation_generator_service.py`: Non-AI editable starter templates (`README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `API_DOCUMENTATION.md`, `INSTALLATION.md`, `ENVIRONMENT_CONFIG.md`, `DEVELOPMENT_SETUP.md`, `ARCHITECTURE.md`, `DEPLOYMENT.md`) grounded strictly in detected project metadata and explicit user fields.
- `openapi_documentation_service.py`: Discovers JSON/YAML OpenAPI specs inside registered projects, validates OpenAPI 3.x structure, lists paths/methods/parameters/requestBodies/responses/security/tags, and exports prefill payloads compatible with Phase 6 API Workbench.
- `configuration_inspection_service.py`: Inspects non-secret config files (`.env.example`, `.env.sample`, `package.json`, `pyproject.toml`, `requirements.txt`, `tsconfig.json`, `vite.config.js`, `compose.yaml`) explaining recognized fields and documented env var names without reading `.env` secrets.
- `snippet_service.py` & `documentation_search_service.py`: Snippet CRUD/search/export + cross-project keyword search across Markdown headings/excerpts, snippets, OpenAPI endpoints, and templates.

## 3. Feature Reference & Security Controls

- **Markdown Editor Guide:** Supports Edit, Split, and Preview modes, quick formatting snippets (headings, task lists, tables, code blocks, blockquotes), unsaved changes badge + reload confirmation, `.md` export, and explicit overwrite confirmation (`409` if target already exists). Rendered HTML escapes raw HTML tags, blocks `<script>` / event handlers / `javascript:` URLs, and blocks external `http(s)://` images by default.
- **Utility Reference:**
  - *In-Browser (`frontend/src/services/localUtilities.js`):* JSON formatter/validator/minifier/tree/diff/escape, UTF-8 Base64, URL encode/decode, HTML entity encode/decode, Unicode codepoints, word/char/line/duplicate/whitespace/case text tools, UUID v4, Unix timestamp seconds vs milliseconds conversion, HEX/RGB/HSL color converter, and 5-field cron validation/explanation.
  - *Local FastAPI (`agent/src/routes/utilities.py`):* YAML formatting/validation & JSON↔YAML via `PyYAML`, MD5/SHA1/SHA256/SHA512 hashing, Python `re` regex tester, and JWT header/payload decoder (explicitly marking signatures unverified).
- **Snippet Manager Guide:** Create, edit, favorite, filter by language/tag/project, copy, and export snippets (`json` / `markdown`) with delete confirmation. Snippets are never executed automatically.
- **OpenAPI Viewer Guide:** Discovers project JSON/YAML OpenAPI 3.x documents or validates pasted specs, shows parameters/bodies/responses/security/unsupported features (`webhooks`, external `$ref`, `oneOf`/`anyOf`/`allOf`), and opens any endpoint directly into `/api-workbench` prefilled.
- **Known Limitations:** Sanitized Markdown preview blocks remote HTTP/HTTPS images by default; Swagger 2.0 specs are rejected in favor of OpenAPI 3.x; JWT decoding inspects token structure locally only without cryptographic signature verification; file search indexes Markdown/OpenAPI headings and metadata rather than arbitrary source code.
