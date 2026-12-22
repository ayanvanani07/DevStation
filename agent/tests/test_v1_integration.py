"""V1.0 Cross-Module Integration, Upgrade Migration & Defect Verification Suite."""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from config import settings
from src.security.auth_service import reset_cached_signing_key_for_tests
from src.security.pairing_service import reset_pairing_rate_limits


class _EchoHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        payload = json.dumps({"service": "v1-probe", "ok": True}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format, *args):  # pragma: no cover - quiet test output
        return


def test_scenario_a_c_g_project_git_quality_docs_monitoring(client, tmp_path: Path):
    """End-to-end Scenario A + C + G across Projects, Env, Docs, Git, Quality & Monitoring."""
    proj_dir = tmp_path / "integrated_py_repo"
    proj_dir.mkdir()
    (proj_dir / "README.md").write_text("# Integrated App\nVerify V1.0 workflow.", encoding="utf-8")
    (proj_dir / "requirements.txt").write_text("pytest\n", encoding="utf-8")
    (proj_dir / "app.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (proj_dir / "test_app.py").write_text(
        "from app import add\ndef test_add():\n    assert add(2, 3) == 5\n",
        encoding="utf-8",
    )

    subprocess.run(["git", "init"], cwd=proj_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "dev@example.com"], cwd=proj_dir, check=True)
    subprocess.run(["git", "config", "user.name", "Dev Tester"], cwd=proj_dir, check=True)
    subprocess.run(["git", "add", "."], cwd=proj_dir, check=True)
    subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=proj_dir, check=True, capture_output=True)

    # 1. Register project & check overview + environment + documentation
    reg = client.post("/api/v1/projects", json={"name": "IntegratedPy", "path": str(proj_dir)})
    assert reg.status_code == 201
    proj_id = reg.json()["id"]
    assert reg.json()["has_git"] is True

    env_resp = client.get("/api/v1/environment/tools")
    assert env_resp.status_code == 200

    docs_resp = client.get(f"/api/v1/documentation/projects/{proj_id}/files")
    assert docs_resp.status_code == 200
    assert any("README.md" in d["file_path"] for d in docs_resp.json()["files"])

    # 2. Discover Git repository & inspect status
    git_disc = client.post("/api/v1/git/repositories/discover")
    assert git_disc.status_code == 200
    repos = git_disc.json()["repositories"]
    assert len(repos) >= 1
    repo_id = repos[0]["id"]
    st = client.get(f"/api/v1/git/repositories/{repo_id}/status")
    assert st.status_code == 200

    # 3. Run real pytest on project via Quality module
    test_run = client.post(
        f"/api/v1/quality/projects/{proj_id}/tests/run",
        json={"framework": "pytest"},
    )
    assert test_run.status_code in (200, 201)
    assert test_run.json()["status"] == "Passed"

    # 4. Monitoring system, honest Phase 4 server status, and unified activity verification
    assert client.get("/api/v1/monitoring/system").status_code == 200
    srv = client.get("/api/v1/monitoring/servers").json()
    assert srv["phase4_implemented"] is False
    feed = client.get(f"/api/v1/monitoring/activity?project_id={proj_id}").json()
    assert any(it["source_module"] == "quality" for it in feed["items"])


def test_scenario_d_f_api_database_and_automation(client, tmp_path: Path):
    """End-to-end Scenario D + F across API Workbench, SQLite DB Manager, and Workflow Automation."""
    server = HTTPServer(("127.0.0.1", 0), _EchoHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        api_res = client.post(
            "/api/v1/api-workbench/execute",
            json={
                "name": "Local Echo Probe",
                "method": "GET",
                "url": f"http://127.0.0.1:{port}/probe",
                "configuration": {"headers": [], "query_params": [], "body": {"type": "none"}, "auth": {"type": "none"}, "assertions": [{"type": "status_code", "expected": "200"}]},
            },
        )
        assert api_res.status_code == 200
        assert api_res.json()["status_code"] == 200
        assert api_res.json()["assertions"]["passed"] == 1
    finally:
        server.shutdown()
        server.server_close()

    # Temp SQLite database outside project root
    db_file = tmp_path / "sample_app.sqlite"
    con = sqlite3.connect(str(db_file))
    con.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, label TEXT);")
    con.execute("INSERT INTO items (label) VALUES ('release-ready');")
    con.commit()
    con.close()

    conn_resp = client.post(
        "/api/v1/databases/connections",
        json={"name": "SampleSQLite", "database_type": "sqlite", "sqlite_file_path": str(db_file)},
    )
    assert conn_resp.status_code in (200, 201)
    conn_id = conn_resp.json()["id"]

    query_resp = client.post(
        f"/api/v1/databases/connections/{conn_id}/query",
        json={"query_text": "SELECT label FROM items"},
    )
    assert query_resp.status_code == 200
    assert query_resp.json()["rows"][0][0] == "release-ready"

    hist = client.get(f"/api/v1/databases/connections/{conn_id}/history")
    assert hist.status_code == 200
    assert len(hist.json()) >= 1

    # Automation workflow with env check & notification
    wf_resp = client.post(
        "/api/v1/automation/workflows",
        json={
            "name": "V1 Smoke Workflow",
            "description": "Verify environment & record completion",
            "steps": [
                {"name": "Check Python", "action_type": "env.check_tools", "configuration": {"tools": ["python"]}, "step_order": 1},
                {"name": "Log Completion", "action_type": "notification.emit", "configuration": {"title": "Smoke Done", "message": "V1 check ok"}, "step_order": 2},
            ],
        },
    )
    assert wf_resp.status_code == 201
    wf_id = wf_resp.json()["id"]
    assert client.post(f"/api/v1/automation/workflows/{wf_id}/validate").json()["valid"] is True
    assert client.post(f"/api/v1/automation/workflows/{wf_id}/dry-run").status_code == 200
    run_resp = client.post(f"/api/v1/automation/workflows/{wf_id}/execute", json={"async_run": False})
    assert run_resp.status_code == 201
    assert run_resp.json()["status"] == "Completed"


def test_scenario_h_defects_empty_scope_payload_limit_and_alembic_upgrade(client, tmp_path: Path, monkeypatch):
    """Verify DEF-002 (explicit empty scopes), DEF-003 (10MB cap), DEF-004 (validator JSON), and 0001->0011 upgrade."""
    reset_pairing_rate_limits()
    reset_cached_signing_key_for_tests()
    monkeypatch.setattr(settings, "desktop_token", "v1-desktop-token")
    monkeypatch.setattr(settings, "require_auth", True)
    d_hdrs = {"X-DevStation-Desktop-Token": "v1-desktop-token"}

    # DEF-002: Explicit [] approved_scopes MUST NOT fall back to requested_scopes
    code = client.post("/api/v1/pairing/initiate", json={}, headers=d_hdrs).json()["pairing_code"]
    claim = client.post(
        "/api/v1/pairing/request",
        json={"pairing_code": code, "device_name": "ZeroScopeBrowser", "device_id": "zero-scope-01", "requested_scopes": ["system.read", "projects.read"]},
    ).json()
    app_resp = client.post(
        f"/api/v1/pairing/approve/{claim['challenge_id']}",
        json={"approved_scopes": []},
        headers=d_hdrs,
    )
    assert app_resp.status_code == 200
    assert app_resp.json()["approved_scopes"] == []

    # DEF-003: Payload > 10 MB Content-Length rejected cleanly with 413
    oversized = client.post(
        "/api/v1/monitoring/activity",
        headers={**d_hdrs, "Content-Length": str(11 * 1024 * 1024)},
        content=b"{}",
    )
    assert oversized.status_code == 413

    # DEF-004: Pydantic validator failure serializes cleanly to JSON 422 (no ValueError 500)
    bad_pref = client.put(
        "/api/v1/monitoring/preferences",
        json={"metrics_poll_interval_seconds": 999},
        headers=d_hdrs,
    )
    assert bad_pref.status_code == 422
    assert bad_pref.json()["error"]["code"] == "validation_error"

    # Alembic 0001 -> head (0011) upgrade preserving existing app_settings rows
    upgrade_db = tmp_path / "upgrade_test.db"
    agent_root = Path(__file__).resolve().parent.parent
    cfg = Config(str(agent_root / "alembic.ini"))
    cfg.set_main_option("script_location", str(agent_root / "alembic"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{upgrade_db.as_posix()}")
    cfg.attributes["skip_logging_config"] = True

    command.upgrade(cfg, "0001")
    eng = create_engine(f"sqlite:///{upgrade_db.as_posix()}")
    with eng.begin() as conn:
        conn.execute(text("INSERT INTO app_settings (key, value, category, created_at, updated_at) VALUES ('keep_me', 'v1_ok', 'general', '2026-01-01', '2026-01-01')"))
    command.upgrade(cfg, "head")
    with eng.connect() as conn:
        val = conn.execute(text("SELECT value FROM app_settings WHERE key='keep_me'")).scalar_one()
        rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        assert val == "v1_ok"
        assert rev == "0011"
    eng.dispose()
