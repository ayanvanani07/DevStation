"""Integration tests for Phase 5 Git & Version Control Management using temporary repositories."""

import json
import subprocess
from pathlib import Path


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
    )


def _init_repo(repo_dir: Path, initial_file: str = "README.md", content: str = "# Repo\n") -> Path:
    repo_dir.mkdir(parents=True, exist_ok=True)
    _git(repo_dir, "init", "-b", "main")
    _git(repo_dir, "config", "user.email", "dev@example.com")
    _git(repo_dir, "config", "user.name", "DevStation Test")
    (repo_dir / initial_file).write_text(content, encoding="utf-8")
    _git(repo_dir, "add", initial_file)
    _git(repo_dir, "commit", "-m", "initial commit")
    return repo_dir


def test_discovery_registration_and_invalid_repo(client, tmp_path: Path):
    proj_dir = _init_repo(tmp_path / "proj-repo")
    non_git = tmp_path / "plain-folder"
    non_git.mkdir()

    # Register project in Phase 2, then discover Git repository from it
    proj_res = client.post("/api/v1/projects", json={"name": "ProjRepo", "path": str(proj_dir)})
    assert proj_res.status_code == 201

    disc_res = client.post("/api/v1/git/repositories/discover")
    assert disc_res.status_code == 200
    assert disc_res.json()["discovered_count"] == 1
    assert disc_res.json()["registered_count"] == 1

    # Discovering again does not duplicate
    disc_again = client.post("/api/v1/git/repositories/discover")
    assert disc_again.status_code == 200
    assert disc_again.json()["registered_count"] == 0

    # Duplicate manual registration fails with 409
    dup_res = client.post("/api/v1/git/repositories", json={"path": str(proj_dir)})
    assert dup_res.status_code == 409

    # Non-git directory fails with 400
    bad_res = client.post("/api/v1/git/repositories", json={"path": str(non_git)})
    assert bad_res.status_code == 400


def test_status_stage_unstage_diff_commit_and_history(client, tmp_path: Path):
    repo_dir = _init_repo(tmp_path / "work-repo", "app.py", "line1\nline2\n")
    repo_id = client.post("/api/v1/git/repositories", json={"path": str(repo_dir)}).json()["id"]

    # Modify tracked file and create untracked file
    (repo_dir / "app.py").write_text("line1\nline2_modified\nline3\n", encoding="utf-8")
    (repo_dir / "notes.txt").write_text("new untracked note\n", encoding="utf-8")

    changes = client.get(f"/api/v1/git/repositories/{repo_id}/changes").json()
    assert changes["is_dirty"] is True
    assert changes["unstaged_count"] == 1
    assert changes["untracked_count"] == 1

    # Unstaged diff for modified file
    diff_res = client.get(
        f"/api/v1/git/repositories/{repo_id}/diff",
        params={"path": "app.py", "staged": "false"},
    )
    assert diff_res.status_code == 200
    assert diff_res.json()["files"][0]["additions"] == 2

    # Untracked file diff preview
    untracked_diff = client.get(
        f"/api/v1/git/repositories/{repo_id}/diff",
        params={"path": "notes.txt", "staged": "false"},
    )
    assert untracked_diff.status_code == 200
    assert untracked_diff.json()["files"][0]["is_new_file"] is True

    # Path traversal blocked (403)
    trav = client.get(
        f"/api/v1/git/repositories/{repo_id}/diff",
        params={"path": "../outside.txt"},
    )
    assert trav.status_code == 403

    # Commit without staged changes fails (400)
    empty_commit = client.post(
        f"/api/v1/git/repositories/{repo_id}/commits",
        json={"message": "nothing staged"},
    )
    assert empty_commit.status_code == 400

    # Stage app.py, then unstage, then stage all
    st1 = client.post(
        f"/api/v1/git/repositories/{repo_id}/stage",
        json={"paths": ["app.py"]},
    ).json()
    assert st1["staged_count"] == 1

    unst1 = client.post(
        f"/api/v1/git/repositories/{repo_id}/unstage",
        json={"paths": ["app.py"]},
    ).json()
    assert unst1["staged_count"] == 0

    st_all = client.post(
        f"/api/v1/git/repositories/{repo_id}/stage",
        json={"all": True},
    ).json()
    assert st_all["staged_count"] == 2

    # Staged diff works
    staged_diff = client.get(
        f"/api/v1/git/repositories/{repo_id}/diff",
        params={"path": "app.py", "staged": "true"},
    )
    assert staged_diff.status_code == 200
    assert len(staged_diff.json()["files"]) == 1

    # Create commit
    c_res = client.post(
        f"/api/v1/git/repositories/{repo_id}/commits",
        json={"message": "feat: update app and notes"},
    )
    assert c_res.status_code == 201
    commit_hash = c_res.json()["hash"]

    # History & commit detail
    hist = client.get(f"/api/v1/git/repositories/{repo_id}/commits").json()
    assert len(hist["commits"]) == 2
    detail = client.get(f"/api/v1/git/repositories/{repo_id}/commits/{commit_hash}").json()
    assert detail["commit"]["message"] == "feat: update app and notes"
    assert len(detail["files"]) == 2


def test_branch_management_and_safety_guards(client, tmp_path: Path):
    repo_dir = _init_repo(tmp_path / "branch-repo")
    repo_id = client.post("/api/v1/git/repositories", json={"path": str(repo_dir)}).json()["id"]

    # Create & checkout branch
    br_res = client.post(
        f"/api/v1/git/repositories/{repo_id}/branches",
        json={"name": "feature/ui", "checkout": True},
    )
    assert br_res.status_code == 201
    assert br_res.json()["current_branch"] == "feature/ui"

    # Make an unmerged commit on feature/ui
    (repo_dir / "ui.txt").write_text("ui\n", encoding="utf-8")
    client.post(f"/api/v1/git/repositories/{repo_id}/stage", json={"all": True})
    client.post(f"/api/v1/git/repositories/{repo_id}/commits", json={"message": "ui work"})

    # Cannot delete current branch
    del_curr = client.delete(f"/api/v1/git/repositories/{repo_id}/branches/feature/ui")
    assert del_curr.status_code == 400

    # Branch comparison shows 1 commit ahead of main
    cmp_res = client.get(
        f"/api/v1/git/repositories/{repo_id}/branches",
        params={"compare_base": "main", "compare_target": "feature/ui"},
    ).json()
    assert len(cmp_res["comparison"]["ahead_commits"]) == 1

    # Checkout main
    co_res = client.post(
        f"/api/v1/git/repositories/{repo_id}/checkout",
        json={"branch_name": "main"},
    )
    assert co_res.status_code == 200
    assert co_res.json()["current_branch"] == "main"

    # Deleting unmerged feature/ui without force fails
    del_unmerged = client.delete(f"/api/v1/git/repositories/{repo_id}/branches/feature/ui")
    assert del_unmerged.status_code == 400

    # Force delete succeeds when explicitly requested
    del_forced = client.delete(
        f"/api/v1/git/repositories/{repo_id}/branches/feature/ui",
        params={"force": "true"},
    )
    assert del_forced.status_code == 200


def test_remotes_fetch_push_pull_conflicts_tags_and_unregister(client, tmp_path: Path):
    bare_remote = tmp_path / "remote.git"
    bare_remote.mkdir()
    _git(bare_remote, "init", "--bare", "-b", "main")

    local1 = _init_repo(tmp_path / "local1", "shared.txt", "base\n")
    repo_id = client.post("/api/v1/git/repositories", json={"path": str(local1)}).json()["id"]

    # Credential redaction check in remote add
    add_cred = client.post(
        f"/api/v1/git/repositories/{repo_id}/remotes",
        json={"name": "secret-test", "url": "https://user:ghp_token123@github.com/org/repo.git"},
    )
    assert add_cred.status_code == 201
    assert "ghp_token123" not in add_cred.json()[0]["fetch_url"]
    assert "[REDACTED]" in add_cred.json()[0]["fetch_url"]
    client.delete(f"/api/v1/git/repositories/{repo_id}/remotes/secret-test")

    # Add real local bare remote and push
    rem_res = client.post(
        f"/api/v1/git/repositories/{repo_id}/remotes",
        json={"name": "origin", "url": str(bare_remote)},
    )
    assert rem_res.status_code == 201

    push_res = client.post(
        f"/api/v1/git/repositories/{repo_id}/push",
        json={"remote": "origin", "branch": "main", "set_upstream": True},
    )
    assert push_res.status_code == 200
    assert push_res.json()["success"] is True

    # Second clone creates conflicting commit on shared.txt and pushes
    local2 = tmp_path / "local2"
    _git(tmp_path, "clone", str(bare_remote), str(local2))
    _git(local2, "config", "user.email", "other@example.com")
    _git(local2, "config", "user.name", "Other Dev")
    (local2 / "shared.txt").write_text("from remote clone\n", encoding="utf-8")
    _git(local2, "add", "shared.txt")
    _git(local2, "commit", "-m", "remote change")
    _git(local2, "push", "origin", "main")

    # Local1 makes conflicting commit on shared.txt
    (local1 / "shared.txt").write_text("from local1\n", encoding="utf-8")
    client.post(f"/api/v1/git/repositories/{repo_id}/stage", json={"all": True})
    client.post(f"/api/v1/git/repositories/{repo_id}/commits", json={"message": "local change"})

    # Push fails cleanly (non-fast-forward)
    rejected_push = client.post(
        f"/api/v1/git/repositories/{repo_id}/push",
        json={"remote": "origin", "branch": "main"},
    )
    assert rejected_push.status_code == 400

    # Fetch works
    fetch_res = client.post(
        f"/api/v1/git/repositories/{repo_id}/fetch",
        json={"remote": "origin"},
    )
    assert fetch_res.status_code == 200

    # Pull detects conflict cleanly
    pull_res = client.post(
        f"/api/v1/git/repositories/{repo_id}/pull",
        json={"remote": "origin", "branch": "main"},
    )
    assert pull_res.status_code == 200
    assert pull_res.json()["has_conflicts"] is True

    # Abort merge conflict so repo is clean for tag test
    _git(local1, "merge", "--abort")

    # Tag create & delete
    tag_res = client.post(
        f"/api/v1/git/repositories/{repo_id}/tags",
        json={"name": "v0.1.0", "message": "First release", "annotated": True},
    )
    assert tag_res.status_code == 201
    assert tag_res.json()[0]["name"] == "v0.1.0"
    assert tag_res.json()[0]["is_annotated"] is True

    del_tag = client.delete(f"/api/v1/git/repositories/{repo_id}/tags/v0.1.0")
    assert del_tag.status_code == 200
    assert del_tag.json() == []

    # Unregister preserves files on disk
    unreg = client.delete(f"/api/v1/git/repositories/{repo_id}")
    assert unreg.status_code == 200
    assert (local1 / "shared.txt").exists()


def test_phase5_enhancements_state_utilities_compare_and_filters(client, tmp_path: Path):
    repo_dir = _init_repo(tmp_path / "adv_repo", "app.py", "print('v1')\n")
    (repo_dir / ".gitignore").write_text("*.log\n.env\n", encoding="utf-8")
    (repo_dir / "debug.log").write_text("ignored\n", encoding="utf-8")
    _git(repo_dir, "add", ".gitignore")
    _git(repo_dir, "commit", "-m", "chore: add gitignore")

    reg = client.post("/api/v1/git/repositories", json={"path": str(repo_dir)})
    assert reg.status_code == 201
    repo_id = reg.json()["id"]

    # Utilities inspection (.gitignore, tracked/ignored, redacted config, health)
    _git(repo_dir, "config", "--local", "remote.secret.url", "https://user:my_pat_999@example.com/repo.git")
    util = client.get(f"/api/v1/git/repositories/{repo_id}/utilities")
    assert util.status_code == 200
    util_data = util.json()
    assert util_data["gitignore_exists"] is True
    assert "*.log" in util_data["gitignore_content"]
    assert util_data["tracked_count"] >= 2
    assert util_data["ignored_count"] >= 1
    assert util_data["health"]["healthy"] is True
    assert util_data["health"]["operation_state"] == "clean"
    config_text = json.dumps(util_data["config_entries"])
    assert "my_pat_999" not in config_text

    # Stage change & create commit with summary + description
    (repo_dir / "app.py").write_text("print('v2')\n", encoding="utf-8")
    client.post(f"/api/v1/git/repositories/{repo_id}/stage", json={"paths": ["app.py"]})
    created = client.post(
        f"/api/v1/git/repositories/{repo_id}/commits",
        json={"message": "feat: update app", "description": "Detailed body explanation"},
    )
    assert created.status_code == 201
    c_hash = created.json()["hash"]

    # Detail includes parents and changed_files_count
    detail = client.get(f"/api/v1/git/repositories/{repo_id}/commits/{c_hash}").json()
    assert len(detail["commit"]["parents"]) >= 1
    assert detail["commit"]["changed_files_count"] == 1

    # Author filter & commit comparison
    filtered = client.get(f"/api/v1/git/repositories/{repo_id}/commits?author=Dev").json()
    assert len(filtered["commits"]) >= 2
    parent_hash = detail["commit"]["parents"][0]
    cmp_res = client.get(
        f"/api/v1/git/repositories/{repo_id}/commits/compare?base={parent_hash}&target={c_hash}"
    )
    assert cmp_res.status_code == 200
    assert len(cmp_res.json()["commits"]) == 1
    assert len(cmp_res.json()["diff"]["files"]) == 1

    # Merge conflict & operation_state visibility (real Git merge)
    _git(repo_dir, "checkout", "-b", "branch-a")
    (repo_dir / "app.py").write_text("print('branch-a')\n", encoding="utf-8")
    _git(repo_dir, "add", "app.py")
    _git(repo_dir, "commit", "-m", "branch-a change")

    _git(repo_dir, "checkout", "main")
    (repo_dir / "app.py").write_text("print('main-conflict')\n", encoding="utf-8")
    _git(repo_dir, "add", "app.py")
    _git(repo_dir, "commit", "-m", "main conflict change")

    merge_proc = subprocess.run(
        ["git", "-C", str(repo_dir), "merge", "branch-a"],
        capture_output=True,
        text=True,
    )
    assert merge_proc.returncode != 0

    st = client.get(f"/api/v1/git/repositories/{repo_id}/status").json()
    assert st["has_conflicts"] is True
    assert st["operation_state"] == "merge"
    assert len(st["recovery_hints"]) >= 1

    # Tag push requires explicit confirm
    client.post(
        f"/api/v1/git/repositories/{repo_id}/tags",
        json={"name": "v0.2.0", "annotated": False},
    )
    no_confirm_push = client.post(
        f"/api/v1/git/repositories/{repo_id}/tags/v0.2.0/push",
        json={"remote": "origin", "confirm": False},
    )
    assert no_confirm_push.status_code == 400
    _git(repo_dir, "merge", "--abort")

