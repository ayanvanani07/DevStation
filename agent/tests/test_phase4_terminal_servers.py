"""Phase 4 integration tests: Terminal ConPTY sessions, Local Servers, Groups, Ports & Health."""

from __future__ import annotations

import json
from pathlib import Path
import socket
import sys
import time

import pytest


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_terminal_shells_sessions_profiles_history_and_ws(client, tmp_path: Path):
    proj_dir = tmp_path / "demo_project"
    proj_dir.mkdir(parents=True, exist_ok=True)
    reg = client.post(
        "/api/v1/projects",
        json={"name": "Demo Term Project", "path": str(proj_dir), "primary_technology": "python"},
    )
    assert reg.status_code == 201
    project_id = reg.json()["id"]

    ws_resp = client.get("/api/v1/terminal")
    assert ws_resp.status_code == 200
    ws_data = ws_resp.json()
    assert len(ws_data["shells"]) >= 4
    assert any(s["shell_type"] == "cmd" and s["available"] for s in ws_data["shells"])

    # Profile with unapproved startup script must be rejected
    bad_prof = client.post(
        "/api/v1/terminal/profiles",
        json={
            "name": "Unapproved Profile",
            "shell_type": "cmd",
            "startup_command": "echo hi",
            "startup_approved": False,
        },
    )
    assert bad_prof.status_code == 400

    good_prof = client.post(
        "/api/v1/terminal/profiles",
        json={
            "name": "Approved CMD",
            "shell_type": "cmd",
            "starting_directory": str(proj_dir),
            "startup_command": "echo DEVSTATION_APPROVED_OK",
            "startup_approved": True,
            "font_size": 14,
        },
    )
    assert good_prof.status_code == 201
    profile_id = good_prof.json()["id"]

    # Create live interactive CMD session
    sess = client.post(
        "/api/v1/terminal/sessions",
        json={
            "name": "Main CMD",
            "shell_type": "cmd",
            "project_id": project_id,
            "profile_id": profile_id,
            "cols": 90,
            "rows": 25,
            "execute_profile_startup": False,
        },
    )
    assert sess.status_code == 201
    session_data = sess.json()
    session_uid = session_data["session_uid"]
    assert session_data["pty_backend"] in {"conpty", "piped"}
    assert session_data["live"] is True
    assert Path(session_data["working_directory"]) == proj_dir.resolve()

    # Rename and resize
    renamed = client.patch(f"/api/v1/terminal/sessions/{session_uid}", json={"name": "Backend Shell"})
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Backend Shell"

    resized = client.post(f"/api/v1/terminal/sessions/{session_uid}/resize", json={"cols": 110, "rows": 32})
    assert resized.status_code == 200
    assert resized.json()["cols"] == 110

    # Execute command containing secrets -> persisted redacted history
    cmd_resp = client.post(
        f"/api/v1/terminal/sessions/{session_uid}/execute",
        json={"command": "echo ok --token super_secret_999 PASSWORD=my_pass_123"},
    )
    assert cmd_resp.status_code == 200
    hist_item = cmd_resp.json()
    assert "super_secret_999" not in hist_item["command_redacted"]
    assert "my_pass_123" not in hist_item["command_redacted"]
    assert "[REDACTED]" in hist_item["command_redacted"]

    # WebSocket terminal attach + input/ping
    with client.websocket_connect(f"/ws/v1/terminal/{session_uid}") as ws:
        ready = ws.receive_json()
        assert ready["type"] == "terminal.ready"
        assert ready["session_uid"] == session_uid
        ws.send_text("ping")
        # Drain until pong (output frames may arrive concurrently)
        got_pong = False
        for _ in range(10):
            frame = ws.receive_json()
            if frame.get("type") == "pong":
                got_pong = True
                break
        assert got_pong

    # Presets custom create + delete
    preset = client.post(
        "/api/v1/terminal/presets",
        json={"name": "Custom Pytest", "category": "testing", "technology": "python", "command": "pytest -q"},
    )
    assert preset.status_code == 201
    preset_id = preset.json()["id"]
    assert client.delete(f"/api/v1/terminal/presets/{preset_id}").status_code == 200

    # Close session cleanly
    closed = client.delete(f"/api/v1/terminal/sessions/{session_uid}")
    assert closed.status_code == 200
    assert closed.json()["status"] == "closed"


def test_local_server_discovery_lifecycle_ports_health_and_groups(client, tmp_path: Path):
    # Setup temporary project with package.json + main.py
    proj_dir = tmp_path / "fullstack_app"
    (proj_dir / "frontend").mkdir(parents=True)
    (proj_dir / "backend").mkdir(parents=True)
    (proj_dir / "frontend" / "package.json").write_text(
        json.dumps({"name": "web", "scripts": {"dev": "vite"}, "devDependencies": {"vite": "^6.0.0"}}),
        encoding="utf-8",
    )
    (proj_dir / "backend" / "requirements.txt").write_text("fastapi\nuvicorn\n", encoding="utf-8")
    (proj_dir / "backend" / "main.py").write_text("app = object()\n", encoding="utf-8")

    reg = client.post(
        "/api/v1/projects",
        json={"name": "Fullstack App", "path": str(proj_dir), "primary_technology": "python"},
    )
    assert reg.status_code == 201
    project_id = reg.json()["id"]

    # Read-only discovery finds both candidates without running them
    disc = client.get(f"/api/v1/servers/discover?project_id={project_id}")
    assert disc.status_code == 200
    candidates = disc.json()
    frameworks = {c["framework"] for c in candidates}
    assert "Vite" in frameworks
    assert "FastAPI" in frameworks

    # Register two real HTTP servers backed by Python http.server on free ports
    port1 = _find_free_port()
    port2 = _find_free_port()
    srv_dir1 = tmp_path / "srv1"
    srv_dir2 = tmp_path / "srv2"
    srv_dir1.mkdir()
    srv_dir2.mkdir()

    s1_resp = client.post(
        "/api/v1/servers",
        json={
            "name": "Auth Mock Service",
            "project_id": project_id,
            "server_type": "python",
            "working_directory": str(srv_dir1),
            "startup_command": f'"{sys.executable}" -m http.server {port1} --bind 127.0.0.1',
            "expected_port": port1,
            "host": "127.0.0.1",
            "health_check_type": "http",
            "health_check_url": f"http://127.0.0.1:{port1}/",
        },
    )
    assert s1_resp.status_code == 201
    s1_id = s1_resp.json()["id"]

    s2_resp = client.post(
        "/api/v1/servers",
        json={
            "name": "Web UI Service",
            "project_id": project_id,
            "server_type": "python",
            "working_directory": str(srv_dir2),
            "startup_command": f'"{sys.executable}" -m http.server {port2} --bind 127.0.0.1',
            "expected_port": port2,
            "host": "127.0.0.1",
            "health_check_type": "tcp",
        },
    )
    assert s2_resp.status_code == 201
    s2_id = s2_resp.json()["id"]

    try:
        # Start s1 directly and inspect logs, health, and ports
        started = client.post(f"/api/v1/servers/{s1_id}/start")
        assert started.status_code == 200
        s1_data = started.json()
        assert s1_data["status"] == "running"
        assert s1_data["pid"] is not None

        # Wait briefly for HTTP listener to bind
        for _ in range(15):
            chk = client.post(f"/api/v1/servers/{s1_id}/health-check")
            assert chk.status_code == 200
            if chk.json()["health_status"] == "healthy":
                break
            time.sleep(0.2)
        assert chk.json()["health_status"] == "healthy"

        # Conflict diagnostic sees port1 occupied (and associates server when Windows TCP table is accessible)
        diag = client.get(f"/api/v1/ports/{port1}/check")
        assert diag.status_code == 200
        assert diag.json()["in_use"] is True
        assert diag.json()["alternative_port"] != port1

        ports_list = client.get("/api/v1/ports?owned_only=true")
        assert ports_list.status_code == 200
        assert isinstance(ports_list.json(), list)

        logs = client.get(f"/api/v1/servers/{s1_id}/logs")
        assert logs.status_code == 200
        assert logs.json()["total_lines"] >= 1

        # Monitoring endpoint now reflects active Phase 4 servers
        mon = client.get("/api/v1/monitoring/servers")
        assert mon.status_code == 200
        assert mon.json()["phase4_implemented"] is True
        assert mon.json()["running_count"] >= 1

        # Stop s1 before testing group dependency startup
        stopped = client.post(f"/api/v1/servers/{s1_id}/stop")
        assert stopped.status_code == 200
        assert stopped.json()["status"] == "stopped"

        # Group with cyclic dependency rejected
        cyc = client.post(
            "/api/v1/server-groups",
            json={
                "name": "Cyclic Stack",
                "members": [
                    {"server_id": s1_id, "startup_order": 1, "depends_on_server_id": s2_id},
                    {"server_id": s2_id, "startup_order": 2, "depends_on_server_id": s1_id},
                ],
            },
        )
        assert cyc.status_code == 400

        # Valid dependency group: s1 -> s2
        grp = client.post(
            "/api/v1/server-groups",
            json={
                "name": "Valid Stack",
                "members": [
                    {"server_id": s1_id, "startup_order": 1, "wait_for_ready": True},
                    {"server_id": s2_id, "startup_order": 2, "depends_on_server_id": s1_id, "wait_for_ready": True},
                ],
            },
        )
        assert grp.status_code == 201
        grp_id = grp.json()["id"]

        run_grp = client.post(f"/api/v1/server-groups/{grp_id}/start")
        assert run_grp.status_code == 200
        assert run_grp.json()["success"] is True
        assert run_grp.json()["started_servers"] == ["Auth Mock Service", "Web UI Service"]

        stop_grp = client.post(f"/api/v1/server-groups/{grp_id}/stop")
        assert stop_grp.status_code == 200
        assert len(stop_grp.json()["stopped_servers"]) == 2
    finally:
        client.post(f"/api/v1/servers/{s1_id}/stop")
        client.post(f"/api/v1/servers/{s2_id}/stop")


def test_phase4_crash_alert_and_scope_enforcement(client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    bad_srv_dir = tmp_path / "crash_dir"
    bad_srv_dir.mkdir()
    crash_srv = client.post(
        "/api/v1/servers",
        json={
            "name": "Crash Test Server",
            "working_directory": str(bad_srv_dir),
            "startup_command": f'"{sys.executable}" -c "import time; time.sleep(0.4); raise SystemExit(2)"',
            "health_check_type": "none",
        },
    )
    assert crash_srv.status_code == 201
    sid = crash_srv.json()["id"]
    started = client.post(f"/api/v1/servers/{sid}/start")
    assert started.status_code == 200

    # Wait for watch thread to detect non-zero exit & mark failed
    status_val = "running"
    for _ in range(25):
        current = client.get(f"/api/v1/servers/{sid}").json()
        status_val = current["status"]
        if status_val == "failed":
            break
        time.sleep(0.15)
    assert status_val == "failed"

    alerts_payload = client.get("/api/v1/monitoring/alerts").json()
    alert_items = alerts_payload.get("items", []) if isinstance(alerts_payload, dict) else alerts_payload
    assert any("Crash Test Server" in a["title"] for a in alert_items)

    # Verify least-privilege web client without terminal.execute is denied terminal POST
    from config import settings
    from src.security.scopes import resolve_required_policy

    allow_anon, scope, desktop_only = resolve_required_policy("POST", "/api/v1/terminal/sessions")
    assert allow_anon is False
    assert scope == "terminal.execute"
    assert desktop_only is False

    allow_anon_srv, scope_srv, _ = resolve_required_policy("GET", "/api/v1/servers")
    assert allow_anon_srv is False
    assert scope_srv == "servers.read"

    # Protected OS root working directory is rejected
    bad_dir_resp = client.post(
        "/api/v1/servers",
        json={
            "name": "Unsafe Root Server",
            "working_directory": r"C:\Windows",
            "startup_command": "echo nope",
        },
    )
    assert bad_dir_resp.status_code == 400
    assert settings.api_prefix == "/api/v1"
