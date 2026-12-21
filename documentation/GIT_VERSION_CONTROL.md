# DevStation — Git & Version Control Management (Phase 5)

---

## 1. Architecture Overview

The Git module provides a graphical interface backed strictly by the host machine's Git CLI (`git -C <repo_root> ...`), integrated with Phase 2 Projects (`Repository.project_id`) and Phase 3's Git CLI availability detection.

### Backend Layers
- `agent/src/integrations/git/git_runner.py`: Argument-array subprocess runner (`shell=False`), bounded output (`300 KB` default, `240 KB` diffs), and `12–30s` timeouts.
- `agent/src/integrations/git/repository_detector.py`: Validates Git repositories via `git rev-parse --show-toplevel`, discovers unique repos inside approved Phase 2 project roots (preventing nested duplicates), discovers default branch, and identifies remote providers (`github`, `gitlab`, `bitbucket`, `generic`).
- `agent/src/integrations/git/status_parser.py`: Parses NUL-delimited machine-readable `git status --porcelain=v2 --branch -z` output for branch, OID, upstream, ahead/behind, staged, unstaged, untracked, and conflicted files.
- `agent/src/integrations/git/diff_parser.py`: Parses unified diffs with line numbers, binary detection, truncation limits (`240 KB`), and safe read-only untracked text previews (`64 KB`).
- `agent/src/integrations/git/git_errors.py`: Branch/tag/remote/commit validators, path traversal checks, and HTTP(S) credential redaction.
- `agent/src/services/git_service.py` & `agent/src/routes/git_routes.py`: Complete repository, working tree, commit, branch, remote, sync, and tag operations.

---

## 2. Supported Operations

- **Repositories:** Discover in registered projects, register manually, refresh metadata, open root directory, unregister without deleting disk files.
- **Working Tree & Diffs:** Stage/unstage individual or all files, inspect staged/unstaged/untracked unified diffs, discard changes (requires `confirmed: true`).
- **Commits:** Commit staged changes (non-empty message required), optional explicit amend (`confirm_amend: true`), search/paginate commit history, inspect commit changed files and diffs.
- **Branches:** List local & remote branches, create from ref/commit, checkout, rename, delete (blocks current branch; requires explicit `force=true` for unmerged branches), compare branches.
- **Remotes & Sync:** Add/edit/remove remotes (with URL credential redaction), fetch single/all remotes, pull (with conflict detection), push (`--force-with-lease` requires `confirm_force: true`).
- **Tags:** List, create annotated/lightweight local tags (never auto-pushed), delete local tags.

---

## 3. Security Boundaries & Credential/Hook Behavior

1. Every operation validates repository identity from SQLite and resolves paths strictly inside the repository root (`resolve_safe_subpath`).
2. `validate_git_ref_name`, `validate_remote_name`, `validate_remote_url`, and `validate_commit_ref` reject `--` option injection and invalid characters.
3. Embedded credentials in remote URLs or Git stderr (`https://user:token@host/...`) are redacted as `[REDACTED]`.
4. **External Credential Helpers & Git Hooks:** Remote operations (`fetch`, `pull`, `push`) and commits run through the user's installed `git` binary with their normal OS permissions and configured credential helpers/hooks. DevStation never stores passwords or tokens inside `repositories`.
5. Unregistering a repository deletes only the `repositories` database row; physical files on disk are never touched.
