# DevStation — AI Security & Data Safety

This document records the concrete security controls verified in Phase 21.

## 1. Credential Storage & Error Redaction

- Provider API keys are encrypted at rest via Windows DPAPI (`agent/src/utils/secret_vault.py`, `store_secret`) and stored solely as `secret_ref` identifiers inside `ai_provider_configs`.
- Public provider API responses (`AIProviderSchema`) expose `api_key_configured: bool` and never include plaintext keys or `secret_ref`.
- HTTP client errors inside `agent/src/ai/providers/base.py` pass through `redact_provider_error()`, stripping both standard URL/credential patterns and the active plaintext `api_key`.

## 2. Filesystem & Sensitive File Protection

- Context building (`context_service.py`), file reading (`tools_service.py`), and file editing (`editing_service.py`) validate paths against registered `Project.path` roots via `resolve_safe_subpath` (`src/utils/path_security.py`), blocking `..` traversal and external directories (`403`).
- `is_sensitive_or_excluded_path()` blocks `.env`, `.env.*` (except templates/examples), `secrets.json`, SSH keys, certificates (`.pem`, `.key`, `.pfx`, `.p12`, `.kdbx`), binary files, and dependency/build directories (`node_modules`, `.git`, `venv`, `dist`, `build`, `__pycache__`).
- `redact_ai_secrets()` strips database URL passwords, bearer tokens, OpenAI (`sk-...`), Google (`AIza...`), GitHub (`ghp_/...`), AWS (`AKIA...`), and PEM private keys before any prompt leaves the backend.

## 3. Prompt Injection & Execution Boundaries

- Retrieved project context is isolated inside `<untrusted_project_context>` tags with explicit system instructions treating embedded text strictly as untrusted data.
- Side-effect operations (`terminal.execute`, `servers.start`, `servers.stop`, and `files.apply_edit`) NEVER execute automatically from chat completions; backend endpoints enforce pending `AIApprovalRequest` creation, unified diff previewing, pre-write backups under `%USERPROFILE%\.devstation\ai-backups\`, and human-triggered approval (`POST /api/v1/ai/approvals/{id}/approve`).

## 4. Network & Web Pairing Access Control

- Local-only mode (`allow_external_providers=False`) blocks non-local provider inference with HTTP `403`.
- Paired web clients (`agent/src/security/scopes.py`) require explicit scopes: `ai.read`, `ai.chat`, `ai.execute`, and `ai.manage`.
- **Known Limitations:** DevStation relies on the user's configured external provider API privacy policy once external inference is enabled, and token/cost counts for providers that omit token metadata are heuristic (`tokens_estimated=True`).
