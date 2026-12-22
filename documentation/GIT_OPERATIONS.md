# DevStation — Git CLI Operations Reference

All backend Git actions execute `git -C <repo_root> <args...>` via `subprocess.run(..., shell=False)` in `agent/src/integrations/git/git_runner.py`.

## Supported Workflows & Endpoints

| Category | Endpoints | Git Commands Executed |
|---|---|---|
| **Repositories** | `GET/POST /repositories`, `POST /discover`, `POST /{id}/refresh`, `DELETE /{id}` | `rev-parse --show-toplevel`, `status`, `log -n 1`, `remote -v` |
| **Status & Conflicts** | `GET /{id}/status`, `GET /{id}/changes` | `status --porcelain=v2 --branch -z`, `rev-parse --git-dir` + `.git/{MERGE_HEAD,REBASE_HEAD,CHERRY_PICK_HEAD,REVERT_HEAD}` |
| **Diffs & Stage** | `GET /{id}/diff`, `POST /{id}/stage`, `POST /{id}/unstage`, `POST /{id}/discard` | `diff` (`--cached`), `add --`, `reset HEAD --`, `checkout --` / `clean -fd` |
| **Commits & Compare** | `POST /{id}/commits`, `GET /{id}/commits`, `GET /{id}/commits/compare`, `GET /{id}/commits/{hash}` | `commit -m`, `log --format=...%P`, `diff --stat base..target`, `show --name-status --patch` |
| **Branches** | `GET/POST /{id}/branches`, `POST /{id}/checkout`, `PATCH/DELETE /{id}/branches/{name}` | `for-each-ref`, `checkout [-b\|--track]`, `branch [-m\|-d\|-D]`, `diff --stat` |
| **Remotes & Sync** | `GET/POST/PATCH/DELETE /{id}/remotes`, `POST /{id}/{fetch,pull,push}` | `remote`, `fetch [--prune] [--tags] [--all]`, `pull [--rebase]`, `push [-u] [--force-with-lease]` |
| **Tags** | `GET/POST /{id}/tags`, `POST /{id}/tags/{name}/push`, `DELETE /{id}/tags/{name}` | `for-each-ref refs/tags`, `tag [-a]`, `push <remote> refs/tags/<name>`, `tag -d` |
| **Utilities** | `GET /{id}/utilities` | `ls-files`, `ls-files --others -i --exclude-standard`, `config --list --local`, `.gitignore` read |

## Bounded Execution & Truncation
- Unified and commit diffs are capped at `MAX_DIFF_CHARS` (`300,000` chars) with `truncated: true` and an explicit banner notice when exceeded.
- Binary files are identified from Git `--numstat` / binary headers (`is_binary: true`) and omitted cleanly instead of rendering binary bytes.
