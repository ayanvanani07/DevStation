# DevStation — AI Context Retrieval & Privacy Controls

DevStation builds project context intentionally rather than granting unconstrained access to your filesystem or secrets.

## 1. Supported Context Scopes & Sources

Inside `AssistantWorkspacePage` (`/assistant`), developers can inspect **Preview Sent Context** (`POST /api/v1/ai/context/preview`) before sending any prompt:

- **Scopes:** `message` (current message only), `conversation` (chat history), `project` (selected registered project), `workspace` (selected workspace projects).
- **Optional Attachments (`ContextSelectionConfig`):**
  - Specific relative `file_paths` inside approved registered project roots
  - `selected_code` and `error_text` snippets
  - `include_git_diff` (Git working-tree status / bounded diff)
  - `include_terminal` (recent terminal history / PTY buffer)
  - `include_server_logs` (bounded recent local server logs)
  - `include_test_results` (recent Phase 10 `TestRun` summaries)
  - `include_docs` (`README.md` inside selected project root)

---

## 2. Excluded Paths & Secret Redaction (`agent/src/ai/context_service.py`)

Before any text enters the prompt payload or context preview:

1. **Path Security Guard (`resolve_safe_subpath`):** Rejects `..` path traversal, symlinks escaping the project root, and unapproved paths outside registered DevStation project roots.
2. **Sensitive & Build Path Exclusion (`is_sensitive_or_excluded_path`):**
   - **Directories excluded automatically:** `.git`, `node_modules`, `venv`, `.venv`, `__pycache__`, `dist`, `build`, `.pytest_cache`, `.mypy_cache`
   - **Secret files blocked automatically:** `.env`, `.env.local`, `.env.production`, `.env.development`, other non-example `.env.*`, `secrets.json`, `id_rsa`, `id_ed25519`, `.pem`, `.key`, `.pfx`, `.p12`, `.kdbx`
   - **Binary files blocked automatically:** `.png`, `.jpg`, `.exe`, `.dll`, `.db`, `.sqlite`, `.pdf`, `.woff2`, etc.
3. **Secret Pattern Redaction (`redact_ai_secrets`):** Redacts database URLs with credentials, generic bearer/token flags, `sk-...`, `AIza...`, `ghp_/gho_/...`, `AKIA...` AWS keys, and `PRIVATE KEY` PEM blocks with `[REDACTED]` / `[REDACTED_SECRET]` whenever `AISettings.redact_secrets` is enabled.
4. **External Provider Warning:** When `is_external_provider=True`, context previews display `external_data_warning` alerting the developer that context will leave localhost.

---

## 3. Privacy & Retention Policies (`AISettings`)

Configurable in `/assistant/settings` (`PUT /api/v1/ai/settings`):

- `enabled` — Disables all AI execution (`503`) cleanly while keeping every non-AI DevStation module operational.
- `allow_external_providers` — Enforces local-only mode (`403` on OpenAI/Anthropic/Gemini/non-local endpoints).
- `allow_project_context` — Disables automatic project/file/log retrieval (`context_scope` remains prompt-only).
- `redact_secrets` — Enables/enforces secret pattern redaction in context builder.
- `max_context_chars` — Upper character budget cap (`2,000`–`100,000`, default `24,000`).
- `retention_days` & `monthly_token_limit` — Configurable usage warning threshold.
