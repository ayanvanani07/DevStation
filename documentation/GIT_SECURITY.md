# DevStation — Git Security Controls

## 1. Repository Root & Path Traversal Protection
- Repository registration verifies valid Git work trees via `validate_git_repository()` and system directory exclusions (`validate_project_directory()`).
- Individual file staging, unstaging, discarding, and diff requests pass every file path through `validate_repo_relative_path()` (`resolve_safe_subpath()`), rejecting `..` traversal or paths outside the registered repository root with HTTP `403`.

## 2. Subprocess & Argument Injection Prevention
- Every Git CLI invocation uses `subprocess.run([git_exe, "-C", str(repo_root), ...], shell=False)` with bounded timeouts.
- Branch and tag names are validated with `validate_git_ref_name()` (rejecting leading `-`, `..`, `@{`, whitespace, control characters, wildcards, and option-injection patterns).
- Commit references use `validate_commit_ref()` and remote names use `validate_remote_name()` (`^[A-Za-z0-9._-]+$`).

## 3. Credential Redaction & Storage Hygiene
- DevStation **never stores Git passwords, personal access tokens, or SSH private keys** in SQLite. Authentication relies exclusively on the host's configured Git credential helper or SSH agent.
- Embedded URL credentials (`https://user:secret@host/repo.git`) are stripped (`[REDACTED]`) by `redact_git_url()` and `redact_git_text()` across remote listings, CLI error outputs, activity records, and `GET /api/v1/git/repositories/{id}/utilities` (`config_entries` with keys matching `token`, `password`, `passwd`, `secret`, `credential`).

## 4. Safety Gates on Destructive Operations
- **Discard Working Tree Changes:** Requires `{ "confirmed": true }`.
- **Force Push (`--force-with-lease`):** Disabled by default and rejected (`400`) unless `{ "confirm_force": true }`.
- **Branch Deletion:** Prevents deleting the currently checked-out branch and warns before forcing deletion of unmerged branches (`-D`).
- **Commit Amend:** Rejected (`400`) without `confirm_amend: true`.
- **Tag Push:** Rejected (`400`) unless explicitly confirmed (`confirm: true`), never silently forcing remote overwrites.
- **Unregister & Conflicts:** Unregistering a repository deletes only the database pointer while keeping all repository files intact; unresolved conflicts are surfaced cleanly without silent auto-abort.
