"""Comprehensive tests for Universal AI (Local Engines, Hardware, 10-Stage Tasks, Tools L0-L3, Memory, Browser CDP, MCP & Offline Mode)."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import threading
from typing import List, Optional

import pytest

from src.ai.providers.base import BaseAIProviderAdapter, ProviderChatRequest, ProviderChatResponse
from src.security.scopes import resolve_required_policy


class _MockLocalAdapter(BaseAIProviderAdapter):
    def __init__(self, provider_type: str, reply: str = "ok") -> None:
        self.provider_type = provider_type
        self.is_local = True
        self.default_base_url = "http://127.0.0.1:1234/v1"
        self.reply = reply

    async def test_connection(self, *, base_url: str, api_key: Optional[str] = None, timeout_seconds: float = 10.0) -> List[str]:
        return [f"{self.provider_type}-3b-q4"]

    async def chat(self, request: ProviderChatRequest, *, base_url: str, api_key: Optional[str] = None, cancel_event=None) -> ProviderChatResponse:
        return ProviderChatResponse(content=self.reply, model=request.model, input_tokens=15, output_tokens=8, tokens_estimated=False)


def test_hardware_detection_and_conservative_recommendations(client):
    """Hardware detector returns real CPU/RAM/GPU metrics and conservative RTX 2050-safe guidance."""
    hw_resp = client.get("/api/v1/ai/hardware")
    assert hw_resp.status_code == 200
    hw = hw_resp.json()
    assert hw["cpu_cores_logical"] >= 1
    assert hw["ram_total_mb"] > 0

    recs_resp = client.get("/api/v1/ai/models/recommendations")
    assert recs_resp.status_code == 200
    recs = recs_resp.json()
    assert len(recs) >= 2
    assert any("1.5b" in r["model_id"] or "3b" in r["model_id"] for r in recs)

    eng_resp = client.get("/api/v1/ai/engines")
    assert eng_resp.status_code == 200
    engines = {e["engine"]: e for e in eng_resp.json()}
    assert {"ollama", "lmstudio", "llamacpp"}.issubset(engines.keys())


def test_offline_mode_and_local_first_fallback(client, monkeypatch: pytest.MonkeyPatch):
    """Offline mode strictly blocks external hosted providers while allowing LM Studio & llama.cpp; fallback stays local-first."""
    monkeypatch.setattr(
        "src.ai.assistant_service.get_ai_adapter",
        lambda pt: _MockLocalAdapter(pt, reply=f"local-ok:{pt}"),
    )

    # Register OpenAI external (paid), LM Studio (local), llama.cpp (local)
    ext = client.post(
        "/api/v1/ai/providers",
        json={"name": "OpenAI Paid", "provider_type": "openai", "api_key": "sk-proj-abc1234567890abcdef"},
    ).json()
    lms = client.post(
        "/api/v1/ai/providers",
        json={"name": "LM Studio", "provider_type": "lmstudio"},
    ).json()
    client.post("/api/v1/ai/providers", json={"name": "llama.cpp", "provider_type": "llamacpp"}).json()

    assert lms["is_local"] is True
    assert client.post(f"/api/v1/ai/providers/{lms['id']}/test").json()["connected"] is True

    # Verify model record persisted cleanly
    recs = client.get("/api/v1/ai/models/records").json()
    assert any(r["model_id"] == "lmstudio-3b-q4" and r["is_free"] is True for r in recs)

    # Enable offline_mode -> external OpenAI explicitly blocked (403)
    client.put("/api/v1/ai/settings", json={"offline_mode": True, "fallback_enabled": True})
    conv = client.post("/api/v1/ai/conversations", json={"mode": "general"}).json()

    blocked = client.post(
        f"/api/v1/ai/conversations/{conv['id']}/messages",
        json={"content": "hello", "provider_id": ext["id"], "model_name": "gpt-4o"},
    )
    assert blocked.status_code == 403
    assert "offline mode" in blocked.json()["error"]["message"].lower()

    # Unspecified provider resolves automatically to local LM Studio (NOT OpenAI)
    local_ok = client.post(
        f"/api/v1/ai/conversations/{conv['id']}/messages",
        json={"content": "hello offline"},
    )
    assert local_ok.status_code == 200
    assert local_ok.json()["assistant_message"]["provider_name"] == "LM Studio"


def test_autonomous_task_lifecycle_and_cancellation(client, tmp_path: Path):
    """10-stage task planner creates structured steps, executes read-only verification in Observe mode, and supports cancellation."""
    proj_dir = tmp_path / "task-proj"
    proj_dir.mkdir(parents=True)
    (proj_dir / "README.md").write_text("# Task Project\n", encoding="utf-8")
    (proj_dir / "main.py").write_text("def run_health():\n    return 'ok'\n", encoding="utf-8")

    proj = client.post("/api/v1/projects", json={"name": "TaskProj", "path": str(proj_dir), "primary_technology": "Python"}).json()
    pid = proj["id"]

    # Create Observe-mode task
    planned = client.post(
        "/api/v1/ai/tasks",
        json={
            "user_request": "Analyze my servers and tests for TaskProj",
            "execution_mode": "observe",
            "explanation_level": "beginner",
            "project_id": pid,
            "max_steps": 5,
        },
    )
    assert planned.status_code == 201
    tid = planned.json()["id"]
    assert planned.json()["status"] == "planned"
    assert len(planned.json()["steps"]) >= 2

    executed = client.post(f"/api/v1/ai/tasks/{tid}/execute")
    assert executed.status_code == 200
    edata = executed.json()
    assert edata["status"] == "completed"
    assert edata["verification_json"]["verified"] is True
    assert edata["final_report"] is not None

    # Test cancellation of a planned task
    t2 = client.post("/api/v1/ai/tasks", json={"user_request": "Check git status", "execution_mode": "assist"}).json()
    canceled = client.post(f"/api/v1/ai/tasks/{t2['id']}/cancel")
    assert canceled.status_code == 200
    assert canceled.json()["status"] == "canceled"
    cant_run = client.post(f"/api/v1/ai/tasks/{t2['id']}/execute")
    assert cant_run.status_code == 409


def test_universal_permissions_filesystem_audit_and_db_read_guard(client, tmp_path: Path):
    """Level 3 NEVER skips confirmation; DB read tool blocks writes; file delete saves backup; executions logged."""
    proj_dir = tmp_path / "fs-proj"
    proj_dir.mkdir(parents=True)
    db_file = tmp_path / "sample.sqlite"

    proj = client.post("/api/v1/projects", json={"name": "FsProj", "path": str(proj_dir), "primary_technology": "Python"}).json()
    pid = proj["id"]

    # Level 3 tool (files.delete, git.push, automation.run_workflow) CANNOT enable trusted_auto_approve
    bad_perm = client.put("/api/v1/ai/permissions/files.delete", json={"trusted_auto_approve": True})
    assert bad_perm.status_code == 403

    # Level 1 mkdir works cleanly
    mk = client.post("/api/v1/ai/tools/files.mkdir/execute", json={"arguments": {"project_id": pid, "relative_path": "docs"}})
    assert mk.status_code == 200
    assert (proj_dir / "docs").is_dir()

    # Level 2 files.create requires approval -> approve -> writes file
    cr = client.post(
        "/api/v1/ai/tools/files.create/execute",
        json={"arguments": {"project_id": pid, "relative_path": "docs/notes.md", "content": "Hello\n"}},
    ).json()
    assert cr["requires_approval"] is True
    client.post(f"/api/v1/ai/approvals/{cr['approval']['id']}/approve")
    assert (proj_dir / "docs" / "notes.md").read_text(encoding="utf-8") == "Hello\n"

    # Level 3 files.delete requires confirmation -> approve -> moves copy to ai-backups and deletes source
    dl = client.post(
        "/api/v1/ai/tools/files.delete/execute",
        json={"arguments": {"project_id": pid, "relative_path": "docs/notes.md"}},
    ).json()
    assert dl["risk_level"] == 3
    app_res = client.post(f"/api/v1/ai/approvals/{dl['approval']['id']}/approve").json()
    assert not (proj_dir / "docs" / "notes.md").exists()
    assert Path(app_res["result_json"]["backup_path"]).exists()

    # Execution audit log recorded every step
    execs = client.get("/api/v1/ai/executions").json()
    assert len(execs) >= 3

    # Register SQLite connection & enforce read-only AI SQL guard
    import sqlite3
    with sqlite3.connect(db_file) as con:
        con.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)")
        con.execute("INSERT INTO items (name) VALUES ('devstation')")
        con.commit()

    conn = client.post(
        "/api/v1/databases/connections",
        json={"name": "SampleSQLite", "database_type": "sqlite", "sqlite_file_path": str(db_file)},
    ).json()

    sel = client.post(
        "/api/v1/ai/tools/databases.execute_read_query/execute",
        json={"arguments": {"connection_id": conn["id"], "query_text": "SELECT name FROM items"}},
    )
    assert sel.status_code == 200
    assert sel.json()["executed"] is True

    blocked_write = client.post(
        "/api/v1/ai/tools/databases.execute_read_query/execute",
        json={"arguments": {"connection_id": conn["id"], "query_text": "DROP TABLE items"}},
    )
    assert blocked_write.status_code == 403


def test_local_rag_indexing_and_memory_secret_protection(client, tmp_path: Path):
    """Local indexing respects .gitignore/.env; memory API blocks saving credentials/tokens."""
    proj_dir = tmp_path / "rag-proj"
    proj_dir.mkdir(parents=True)
    (proj_dir / ".gitignore").write_text("ignored_secret_notes.md\n", encoding="utf-8")
    (proj_dir / "ignored_secret_notes.md").write_text("DO NOT INDEX\n", encoding="utf-8")
    (proj_dir / ".env").write_text("JWT_SECRET=MustNeverBeIndexed123\n", encoding="utf-8")
    (proj_dir / "service.py").write_text("def compute_checksum(payload):\n    return len(payload)\n", encoding="utf-8")

    pid = client.post("/api/v1/projects", json={"name": "RagProj", "path": str(proj_dir)}).json()["id"]
    idx = client.post(f"/api/v1/ai/context/index/{pid}").json()
    assert idx["files_indexed"] == 1  # only service.py

    hits = client.get(f"/api/v1/ai/context/search/{pid}?q=compute_checksum").json()
    assert len(hits) == 1
    assert hits[0]["relative_path"] == "service.py"

    # Memory rejects secrets cleanly
    bad_mem = client.post(
        "/api/v1/ai/memory",
        json={"memory_type": "preference", "title": "API Key", "content": "api_key=sk-supersecret1234567890"},
    )
    assert bad_mem.status_code == 400

    good_mem = client.post(
        "/api/v1/ai/memory",
        json={"memory_type": "project", "project_id": pid, "title": "Style", "content": "Prefer clean helper functions."},
    )
    assert good_mem.status_code == 201
    mid = good_mem.json()["id"]
    assert client.patch(f"/api/v1/ai/memory/{mid}", json={"enabled": False}).json()["enabled"] is False
    assert client.delete(f"/api/v1/ai/memory/{mid}").json()["deleted"] is True


def test_browser_domain_security_and_mcp_registration(client, monkeypatch: pytest.MonkeyPatch):
    """Browser blocks unauthorized domains and password selectors; real CDP probes local site when Chrome/Edge is available."""
    # Unauthorized domain strictly returns 403
    unauth = client.post(
        "/api/v1/ai/browser/action",
        json={"action": "inspect", "url": "https://unauthorized.example.com"},
    )
    assert unauth.status_code == 403

    # Authorize localhost with allow_interact=True -> password field STILL blocked (403)
    client.post(
        "/api/v1/ai/browser/permissions",
        json={"domain_pattern": "127.0.0.1", "allow_read": True, "allow_interact": True, "allow_screenshots": True},
    )
    pw_block = client.post(
        "/api/v1/ai/browser/action",
        json={"action": "fill", "url": "http://127.0.0.1:9999", "selector": "input[type='password']", "value": "x", "confirmed": True},
    )
    assert pw_block.status_code == 403

    # Start tiny local static server and verify real CDP inspection if Chrome/Edge exists on host
    status = client.get("/api/v1/ai/browser/status").json()
    if status["browser_available"]:
        class _Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(b"<html><head><title>DevStation Local Test</title></head><body><h1>Live Local Site</h1><a href='/about'>About</a></body></html>")
            def log_message(self, *args):
                pass

        srv = HTTPServer(("127.0.0.1", 0), _Handler)
        port = srv.server_port
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        try:
            insp = client.post(
                "/api/v1/ai/browser/action",
                json={"action": "inspect", "url": f"http://127.0.0.1:{port}/"},
            )
            # In unrestricted Windows sessions, headless Chrome/Edge inspects live local HTML (200);
            # inside isolated sandbox runners headless Chrome spawning may be OS-restricted (503).
            assert insp.status_code in (200, 503)
            if insp.status_code == 200:
                data = insp.json()
                assert data["inspection"]["title"] == "DevStation Local Test"
                assert "Live Local Site" in data["inspection"]["text_excerpt"]
        finally:
            srv.shutdown()
            srv.server_close()

    # Built-in software connectors & MCP scope validation
    sw = client.get("/api/v1/ai/integrations/software")
    assert sw.status_code == 200
    assert any(s["connector_kind"] == "git" for s in sw.json())

    mcp = client.post(
        "/api/v1/ai/integrations",
        json={"integration_type": "mcp", "connector_kind": "mcp_http", "name": "Test MCP", "endpoint_or_command": "http://127.0.0.1:49999/mcp"},
    )
    assert mcp.status_code == 201
    assert "ai.execute" in resolve_required_policy("POST", "/api/v1/ai/tasks")
    assert "ai.manage" in resolve_required_policy("POST", "/api/v1/ai/browser/permissions")
    assert "ai.execute" in resolve_required_policy("POST", "/api/v1/ai/browser/action")


def test_alembic_0014_0015_upgrade_and_downgrade(tmp_path: Path):
    """Migration 0015 must upgrade cleanly from 0014 and downgrade cleanly back to 0014."""
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, inspect

    db_file = tmp_path / "mig_0015.db"
    agent_root = Path(__file__).resolve().parent.parent
    cfg = Config(str(agent_root / "alembic.ini"))
    cfg.set_main_option("script_location", str(agent_root / "alembic"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file.as_posix()}")
    cfg.attributes["skip_logging_config"] = True

    command.upgrade(cfg, "0014")
    eng = create_engine(f"sqlite:///{db_file.as_posix()}")
    assert "ai_file_snapshots" not in set(inspect(eng).get_table_names())

    command.upgrade(cfg, "0015")
    assert "ai_file_snapshots" in set(inspect(eng).get_table_names())
    cols = {c["name"] for c in inspect(eng).get_columns("ai_conversations")}
    assert {"pinned", "branch_from_message_id"}.issubset(cols)

    command.downgrade(cfg, "0014")
    assert "ai_file_snapshots" not in set(inspect(eng).get_table_names())
    eng.dispose()


def test_snapshot_undo_step_edit_stream_workflow_and_rules_sync(client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Cover file edit snapshots + undo, task step editing/stream/workflow export, proposed memory approval, and rules sync."""
    monkeypatch.setattr("src.ai.assistant_service.get_ai_adapter", lambda pt: _MockLocalAdapter(pt))
    monkeypatch.setattr("src.ai.local_engine_manager.get_ai_adapter", lambda pt: _MockLocalAdapter(pt))

    proj_dir = tmp_path / "v11-proj"
    proj_dir.mkdir(parents=True)
    target = proj_dir / "module.py"
    target.write_text("X = 1\n", encoding="utf-8")
    pid = client.post("/api/v1/projects", json={"name": "V11Proj", "path": str(proj_dir), "primary_technology": "Python"}).json()["id"]

    # 1. File edit snapshot + one-click undo
    prop = client.post(
        "/api/v1/ai/edits/propose",
        json={"project_id": pid, "relative_path": "module.py", "new_content": "X = 99\n", "summary": "Bump X"},
    ).json()
    app_res = client.post(f"/api/v1/ai/approvals/{prop['id']}/approve").json()
    snap_id = app_res["result_json"]["snapshot_id"]
    assert target.read_text(encoding="utf-8") == "X = 99\n"

    snaps = client.get(f"/api/v1/ai/edits/snapshots?project_id={pid}").json()
    assert len(snaps) == 1
    undone = client.post(f"/api/v1/ai/edits/snapshots/{snap_id}/undo").json()
    assert undone["reverted"] is True
    assert target.read_text(encoding="utf-8") == "X = 1\n"

    # 2. Task step editing + execute-stream + workflow export
    task = client.post(
        "/api/v1/ai/tasks",
        json={"user_request": "Inspect TaskProj files", "execution_mode": "observe", "project_id": pid},
    ).json()
    step0 = task["steps"][0]
    patched_task = client.patch(
        f"/api/v1/ai/tasks/{task['id']}/steps/{step0['id']}",
        json={"title": "Custom inspected project tree"},
    ).json()
    assert patched_task["steps"][0]["user_edited"] is True

    with client.stream("POST", f"/api/v1/ai/tasks/{task['id']}/execute-stream") as sresp:
        assert sresp.status_code == 200
        body = "".join(sresp.iter_text())
    assert '"type": "done"' in body

    exported = client.post(f"/api/v1/ai/tasks/{task['id']}/export-workflow")
    assert exported.status_code == 200
    assert exported.json()["workflow_id"] > 0

    # 3. Proposed memory inbox + rules file sync
    pm = client.post(
        "/api/v1/ai/memory",
        json={"memory_type": "project", "project_id": pid, "title": "Rule A", "content": "Use pathlib cleanly.", "status": "proposed"},
    ).json()
    assert pm["enabled"] is False
    assert pm["status"] == "proposed"
    approved_mem = client.post(f"/api/v1/ai/memory/{pm['id']}/approve").json()
    assert approved_mem["enabled"] is True

    sync_res = client.post("/api/v1/ai/memory/sync-rules", json={"project_id": pid, "target_file": ".devstation-rules"}).json()
    assert sync_res["rules_count"] == 1
    assert "Rule A" in (proj_dir / ".devstation-rules").read_text(encoding="utf-8")

    # 4. Revoke all Level 2 auto-approve flags
    client.put("/api/v1/ai/permissions/files.create", json={"trusted_auto_approve": True})
    revoked = client.post("/api/v1/ai/permissions/revoke-auto-approve").json()
    assert revoked["revoked_count"] >= 1
    perms = {p["tool_id"]: p for p in client.get("/api/v1/ai/permissions").json()}
    assert perms["files.create"]["trusted_auto_approve"] is False

    # 5. Model benchmark + tune + offline pull block
    lms = client.post("/api/v1/ai/providers", json={"name": "Bench Local", "provider_type": "lmstudio"}).json()
    client.post(f"/api/v1/ai/providers/{lms['id']}/test")
    bench = client.post("/api/v1/ai/models/benchmark", json={"provider_id": lms["id"], "model_id": "lmstudio-3b-q4"}).json()
    assert bench["tokens_per_sec"] > 0
    tuned = client.post("/api/v1/ai/models/tune", json={"provider_id": lms["id"], "model_id": "lmstudio-3b-q4", "num_ctx": 8192}).json()
    assert tuned["tuning_json"]["num_ctx"] == 8192

    ol = client.post("/api/v1/ai/providers", json={"name": "Offline Pull Ollama", "provider_type": "ollama"}).json()
    client.put("/api/v1/ai/settings", json={"offline_mode": True})
    blocked_pull = client.post("/api/v1/ai/models/ollama/pull", json={"provider_id": ol["id"], "model_id": "llama3.2:latest"})
    assert blocked_pull.status_code == 403
