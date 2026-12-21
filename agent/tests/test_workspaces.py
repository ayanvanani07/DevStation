"""Backend tests for workspace creation, many-to-many project links, and deletion."""

from pathlib import Path


def _register_dummy_project(client, base: Path, name: str) -> int:
    proj_dir = base / name
    proj_dir.mkdir(parents=True, exist_ok=True)
    (proj_dir / "main.py").write_text("print(1)\n", encoding="utf-8")
    res = client.post("/api/v1/projects", json={"name": name, "path": str(proj_dir)})
    assert res.status_code == 201
    return res.json()["id"]


def test_workspace_lifecycle_and_many_to_many_membership(client, tmp_path: Path):
    p1 = _register_dummy_project(client, tmp_path, "proj-alpha")
    p2 = _register_dummy_project(client, tmp_path, "proj-beta")

    # Create two workspaces
    ws1_res = client.post(
        "/api/v1/workspaces",
        json={
            "name": "Personal Development",
            "description": "Primary coding workspace",
            "is_default": True,
            "project_ids": [p1],
        },
    )
    assert ws1_res.status_code == 201
    ws1_id = ws1_res.json()["id"]
    assert ws1_res.json()["project_count"] == 1

    ws2_res = client.post(
        "/api/v1/workspaces",
        json={"name": "Learning", "description": "Practice projects"},
    )
    assert ws2_res.status_code == 201
    ws2_id = ws2_res.json()["id"]

    # Add project to second workspace (project can belong to multiple workspaces)
    add_res = client.post(
        f"/api/v1/workspaces/{ws2_id}/projects",
        json={"project_ids": [p1, p2]},
    )
    assert add_res.status_code == 200
    assert add_res.json()["project_count"] == 2

    # Duplicate workspace-project link must be rejected (409)
    dup_link = client.post(
        f"/api/v1/workspaces/{ws2_id}/projects",
        json={"project_ids": [p1]},
    )
    assert dup_link.status_code == 409

    # Remove single project from workspace
    rem_res = client.delete(f"/api/v1/workspaces/{ws2_id}/projects/{p1}")
    assert rem_res.status_code == 200
    assert rem_res.json()["project_count"] == 1

    # Delete workspace without deleting projects or physical folders
    del_ws = client.delete(f"/api/v1/workspaces/{ws2_id}")
    assert del_ws.status_code == 200
    assert del_ws.json()["deleted"] is True

    # Projects still exist in DevStation and on disk
    assert client.get(f"/api/v1/projects/{p1}").status_code == 200
    assert client.get(f"/api/v1/projects/{p2}").status_code == 200
    assert (tmp_path / "proj-alpha").is_dir()
    assert (tmp_path / "proj-beta").is_dir()
    assert client.get(f"/api/v1/workspaces/{ws1_id}").json()["project_count"] == 1
