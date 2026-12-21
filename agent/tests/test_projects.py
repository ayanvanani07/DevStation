"""Backend tests for project registration, discovery, browsing, security, and actions."""

import json
import subprocess
from pathlib import Path


def _create_sample_node_python_project(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "package.json").write_text(
        json.dumps(
            {
                "name": "sample-app",
                "dependencies": {"react": "^19.0.0", "axios": "^1.0.0"},
                "devDependencies": {"vite": "^8.0.0", "typescript": "^5.0.0"},
            }
        ),
        encoding="utf-8",
    )
    (root / "package-lock.json").write_text("{}", encoding="utf-8")
    (root / "requirements.txt").write_text("fastapi==0.168.4\npydantic==2.14.4\n", encoding="utf-8")
    (root / "Dockerfile").write_text("FROM python:3.13-slim\n", encoding="utf-8")
    (root / "README.md").write_text("# Sample App\n", encoding="utf-8")
    (root / ".env").write_text("API_KEY=super-secret-value\n", encoding="utf-8")
    (root / "src").mkdir(exist_ok=True)
    (root / "src" / "main.py").write_text("print('hello')\n", encoding="utf-8")
    return root


def test_register_inspect_update_and_remove_preserves_files(client, tmp_path: Path):
    proj_dir = _create_sample_node_python_project(tmp_path / "my-sample-app")

    inspect_res = client.post("/api/v1/projects/inspect", json={"path": str(proj_dir)})
    assert inspect_res.status_code == 200
    inspected = inspect_res.json()
    assert inspected["suggested_name"] == "sample-app"
    assert "Node.js" in inspected["detected_technologies"]
    assert "Python" in inspected["detected_technologies"]
    assert "React" in inspected["detected_frameworks"]
    assert "FastAPI" in inspected["detected_frameworks"]
    assert inspected["already_registered"] is False

    create_res = client.post(
        "/api/v1/projects",
        json={
            "name": "My Sample App",
            "path": str(proj_dir),
            "description": "Test full-stack project",
            "category": "web",
            "tags": ["react", "fastapi"],
        },
    )
    assert create_res.status_code == 201
    created = create_res.json()
    project_id = created["id"]
    assert created["name"] == "My Sample App"
    assert created["primary_technology"] == "Node.js"
    assert "React" in created["detected_frameworks"]
    assert len(created["activities"]) >= 1

    # Duplicate path must be rejected (409)
    dup_res = client.post("/api/v1/projects", json={"path": str(proj_dir)})
    assert dup_res.status_code == 409

    # Retrieve project details
    detail_res = client.get(f"/api/v1/projects/{project_id}")
    assert detail_res.status_code == 200
    assert detail_res.json()["id"] == project_id

    # Update project details and favorite
    patch_res = client.patch(
        f"/api/v1/projects/{project_id}",
        json={"description": "Updated description", "tags": ["updated"]},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["description"] == "Updated description"
    assert patch_res.json()["tags"] == ["updated"]

    fav_res = client.post(f"/api/v1/projects/{project_id}/favorite", json={"is_favorite": True})
    assert fav_res.status_code == 200
    assert fav_res.json()["is_favorite"] is True

    # Remove registration and verify physical directory and files remain untouched
    del_res = client.delete(f"/api/v1/projects/{project_id}")
    assert del_res.status_code == 200
    assert del_res.json()["removed"] is True
    assert proj_dir.exists()
    assert (proj_dir / "README.md").exists()
    assert client.get(f"/api/v1/projects/{project_id}").status_code == 404


def test_reject_nonexistent_and_invalid_directories(client, tmp_path: Path):
    missing = tmp_path / "does-not-exist"
    res = client.post("/api/v1/projects", json={"path": str(missing)})
    assert res.status_code == 400

    # User home root should be rejected
    home_res = client.post("/api/v1/projects", json={"path": str(Path.home())})
    assert home_res.status_code == 400


def test_unknown_technology_directory_does_not_invent_frameworks(client, tmp_path: Path):
    empty_dir = tmp_path / "django-named-but-empty"
    empty_dir.mkdir()
    (empty_dir / "notes.txt").write_text("just notes", encoding="utf-8")

    res = client.post("/api/v1/projects", json={"path": str(empty_dir)})
    assert res.status_code == 201
    data = res.json()
    assert data["primary_technology"] == "unknown"
    assert data["detected_frameworks"] == []


def test_structure_browsing_prevents_traversal_and_hides_secrets(client, tmp_path: Path):
    proj_dir = _create_sample_node_python_project(tmp_path / "secure-proj")
    outside_secret = tmp_path / "outside.txt"
    outside_secret.write_text("outside-data", encoding="utf-8")

    project_id = client.post("/api/v1/projects", json={"path": str(proj_dir)}).json()["id"]

    # Root listing works and flags .env as sensitive
    root_res = client.get(f"/api/v1/projects/{project_id}/structure")
    assert root_res.status_code == 200
    entries = {e["name"]: e for e in root_res.json()["entries"]}
    assert entries["src"]["is_directory"] is True
    assert entries[".env"]["is_sensitive"] is True
    assert entries["README.md"]["is_sensitive"] is False

    # Safe text preview succeeds for README.md
    readme_res = client.get(
        f"/api/v1/projects/{project_id}/structure",
        params={"path": "README.md", "preview": "true"},
    )
    assert readme_res.status_code == 200
    assert "# Sample App" in readme_res.json()["file_content"]

    # Previewing .env must be blocked (403)
    env_res = client.get(
        f"/api/v1/projects/{project_id}/structure",
        params={"path": ".env", "preview": "true"},
    )
    assert env_res.status_code == 403

    # Path traversal outside project root must be blocked (403)
    traversal_res = client.get(
        f"/api/v1/projects/{project_id}/structure",
        params={"path": "../outside.txt", "preview": "true"},
    )
    assert traversal_res.status_code == 403


def test_git_inspection_endpoint(client, tmp_path: Path):
    repo_dir = tmp_path / "git-proj"
    repo_dir.mkdir()
    subprocess.run(["git", "init"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_dir, check=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo_dir, check=True)
    (repo_dir / "app.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "app.py"], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-m", "init commit"], cwd=repo_dir, check=True, capture_output=True)

    project_id = client.post("/api/v1/projects", json={"path": str(repo_dir)}).json()["id"]
    git_res = client.get(f"/api/v1/projects/{project_id}/git")
    assert git_res.status_code == 200
    git_data = git_res.json()
    assert git_data["is_git_repo"] is True
    assert git_data["last_commit"]["message"] == "init commit"
