# DevStation — Git & Version Control Management Guide

## 1. Overview
DevStation integrates directly with the host's installed `git` executable (`git_runner.py`), enabling developers to inspect and manage local Git repositories across registered projects without leaving DevStation.

### Key Routes
- `/git` and `/git/repositories` — Repository selector, project discovery, manual registration, and Git CLI status
- `/git/:repositoryId` / `/git/repositories/:repositoryId` — Repository Overview, Merge/Conflict diagnostics, `.gitignore` & sanitized local config utilities, and activity feed
- `/git/:repositoryId/changes` — Working tree status (`--porcelain=v2 -z`), stage/unstage, Unified + Side-by-Side DiffViewer, Commit Summary & Description editor
- `/git/:repositoryId/history` — Paginated commit history with message, author, and date filters, parent hashes, changed-file counts, and commit-to-commit comparison
- `/git/:repositoryId/branches` — Local & remote branches, create, checkout (`--track` optional), rename, safe delete, and branch ahead/behind comparison
- `/git/:repositoryId/remotes` — Remote URL management with automatic credential redaction
- `/git/:repositoryId/tags` — Lightweight & annotated tag creation, remote tag fetching (`--tags`), confirmed tag pushing, and deletion

## 2. Project & Terminal Integrations
- **Projects:** Registered Git repositories link cleanly back to `ProjectDetails` (`Open Git Workspace` tab action and repository metadata link).
- **Terminal:** Every Git repository header (`GitNavTabs`) and `GitConflictPanel` provides an **Open Terminal** action that opens `/terminal` scoped to the associated project directory.

## 3. Known Limitations
- **Commit Signing:** DevStation relies on the user's existing local Git configuration (`commit.gpgsign` / `gpg.program`) rather than managing signing keys internally. Interactive GPG passphrase prompts that require TTY input may require unlocking the agent via terminal first.
- **Manual Conflict Editing:** DevStation inspects `.git` operation state (`merge`, `rebase`, `cherry_pick`, `revert`) and conflicted files cleanly, but delegates editing conflict markers (`<<<<<<<`) to your external code editor or repository terminal without auto-resolving or silently aborting operations.
- **Windows AppContainer Sandbox:** Local `git push` to bare filesystem remotes invokes MSYS2 helpers (`sh.exe`), which restricted Windows AppContainer sandboxes block (`0xC0000022`). Standard desktop Electron & host terminal runs are unaffected.
