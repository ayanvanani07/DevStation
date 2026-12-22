"""Phase 13 Monitoring & Activity backend tests."""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import pytest

from database.connection import get_session_factory
from src.models.api_workbench import ApiRequestHistory
from src.models.monitoring import ActivityEvent, MonitoringAlert, SystemMetricSnapshot
from src.models.project import Project
from src.models.quality import QualityExecution
from src.monitoring.collector import monitoring_collector
from src.monitoring.process_monitor import (
    register_owned_process,
    sanitize_command_line,
    unregister_owned_process,
)
from src.monitoring.schemas import SystemMetricsSnapshotSchema


def test_system_metrics_and_sampling(client, monkeypatch: pytest.MonkeyPatch):
    resp = client.get("/api/v1/monitoring/system")
    assert resp.status_code == 200
    body = resp.json()
    assert body["cpu"]["logical_cores"] >= 1
    assert body["memory"]["total_mb"] > 0
    assert body["host"]["hostname"]
    assert isinstance(body["drives"], list)

    # Graceful error isolation when net_io_counters fails
    monkeypatch.setattr("src.monitoring.system_metrics.psutil.net_io_counters", lambda **_: (_ for _ in ()).throw(PermissionError("denied")))
    degraded = client.get("/api/v1/monitoring/system")
    assert degraded.status_code == 200
    assert any("Network counters unavailable" in w for w in degraded.json()["warnings"])

    # Trigger deterministic sample & inspect history
    sample_resp = client.post("/api/v1/monitoring/system/sample")
    assert sample_resp.status_code == 200
    hist_resp = client.get("/api/v1/monitoring/system/history?limit=10")
    assert hist_resp.status_code == 200
    assert len(hist_resp.json()) >= 1


def test_command_line_sanitization():
    masked = sanitize_command_line(
        [
            "C:\\Python\\python.exe",
            "app.py",
            "--token",
            "super_secret_token_123",
            "--api-key=abc999",
            "postgres://admin:TopSecretPass@localhost:5432/devdb",
            "API_SECRET=xyz789",
        ]
    )
    assert masked is not None
    assert "super_secret_token_123" not in masked
    assert "abc999" not in masked
    assert "TopSecretPass" not in masked
    assert "xyz789" not in masked
    assert "[REDACTED]" in masked


def test_process_monitoring_and_safety_boundaries(client):
    proc_resp = client.get("/api/v1/monitoring/processes?category=all&limit=50")
    assert proc_resp.status_code == 200
    data = proc_resp.json()
    assert data["total"] >= 1
    assert data["devstation_owned_count"] >= 1

    # Protected OS PID 0 or self-agent stop checks
    stop_zero = client.post("/api/v1/monitoring/processes/0/stop", json={"confirm": True})
    assert stop_zero.status_code == 403

    stop_self = client.post(f"/api/v1/monitoring/processes/{os.getpid()}/stop", json={"confirm": True})
    assert stop_self.status_code == 409

    # Spawn a real external subprocess NOT registered as owned -> blocked with 403
    unowned = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(15)"])
    try:
        blocked = client.post(f"/api/v1/monitoring/processes/{unowned.pid}/stop", json={"confirm": True})
        assert blocked.status_code == 403
    finally:
        unowned.terminate()
        unowned.wait(timeout=3)

    # Spawn an owned subprocess -> requires confirmation (409), then succeeds cleanly (200)
    owned = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(20)"])
    register_owned_process(owned.pid, "Test Worker Child", source_module="quality")
    try:
        no_confirm = client.post(f"/api/v1/monitoring/processes/{owned.pid}/stop", json={"confirm": False})
        assert no_confirm.status_code == 409

        ok = client.post(
            f"/api/v1/monitoring/processes/{owned.pid}/stop",
            json={"confirm": True, "reason": "Test cleanup"},
        )
        assert ok.status_code == 200
        assert ok.json()["stopped"] is True
        owned.wait(timeout=3)
    finally:
        unregister_owned_process(owned.pid)
        if owned.poll() is None:
            owned.kill()


def test_servers_honest_phase4_and_docker_monitoring(client, monkeypatch: pytest.MonkeyPatch):
    srv_resp = client.get("/api/v1/monitoring/servers")
    assert srv_resp.status_code == 200
    srv = srv_resp.json()
    assert srv["phase4_implemented"] is True
    assert srv["status"] == "available"
    assert srv["servers"] == []

    # Mock Docker daemon running with 1 running container & stats
    from src.schema.docker_schema import (
        ContainerStatsSchema,
        ContainerSummarySchema,
        DockerStatusSchema,
    )

    monkeypatch.setattr(
        "src.monitoring.docker_monitor.docker_environment_service.get_status",
        lambda: DockerStatusSchema(
            cli_available=True,
            cli_version="29.6.1",
            executable_path="docker",
            compose_available=True,
            compose_version="5.2.0",
            daemon_running=True,
            engine_status="running",
            engine_version="29.6.1",
            active_context="desktop-linux",
            troubleshooting="Docker daemon running.",
        ),
    )
    monkeypatch.setattr(
        "src.monitoring.docker_monitor.docker_container_service.list_containers",
        lambda all_containers=True: [
            ContainerSummarySchema(
                id="abcdef1234567890",
                short_id="abcdef123456",
                name="dev-pg",
                image="postgres:16",
                state="running",
                status="Up 10 minutes",
            )
        ],
    )
    monkeypatch.setattr(
        "src.monitoring.docker_monitor.docker_stats_service.get_container_stats",
        lambda cid: ContainerStatsSchema(
            container_id=cid,
            available=True,
            name="dev-pg",
            cpu_percent="3.4%",
            mem_usage="64MiB / 512MiB",
            mem_percent="12.5%",
        ),
    )
    monkeypatch.setattr(
        "src.monitoring.docker_monitor.docker_compose_service.discover_compose_projects",
        lambda db: [],
    )

    doc_resp = client.get("/api/v1/monitoring/docker")
    assert doc_resp.status_code == 200
    doc = doc_resp.json()
    assert doc["daemon_running"] is True
    assert doc["running_count"] == 1
    assert doc["containers"][0]["cpu_percent"] == 3.4


def test_unified_activity_redaction_and_pagination(client):
    # Seed a Monitoring ActivityEvent containing a sensitive token pattern
    post_resp = client.post(
        "/api/v1/monitoring/activity",
        json={
            "source_module": "monitoring",
            "event_type": "monitoring.audit",
            "severity": "warning",
            "title": "Credential check",
            "message": "Call used Bearer secret_abc_12345",
            "status": "checked",
            "details": {"api_token": "raw_token_should_redact", "safe_key": "ok"},
        },
    )
    assert post_resp.status_code == 201
    created = post_resp.json()
    assert "secret_abc_12345" not in created["message"]
    assert created["details"]["api_token"] == "[REDACTED]"
    assert created["details"]["safe_key"] == "ok"

    # Seed cross-module ApiRequestHistory & QualityExecution entries
    SessionLocal = get_session_factory()
    with SessionLocal() as db:
        proj = Project(name="MonitorTarget", path="D:\\DevStation", normalized_path="d:\\devstation")
        db.add(proj)
        db.flush()
        db.add(
            ApiRequestHistory(
                request_name="List Users",
                method="GET",
                redacted_url="http://127.0.0.1:8000/api/v1/users?token=[REDACTED]",
                status_code=500,
                duration_ms=41.2,
                response_size=128,
                execution_status="failed",
            )
        )
        db.add(
            QualityExecution(
                project_id=proj.id,
                check_kind="lint",
                tool_name="ruff",
                status="Passed",
                error_count=0,
                warning_count=1,
            )
        )
        db.commit()

    feed_resp = client.get("/api/v1/monitoring/activity?page=1&page_size=10")
    assert feed_resp.status_code == 200
    feed = feed_resp.json()
    assert feed["total"] >= 3
    assert any(it["source_module"] == "api_workbench" for it in feed["items"])
    assert any(it["source_module"] == "quality" for it in feed["items"])

    filtered = client.get("/api/v1/monitoring/activity?source_module=api_workbench&severity=error")
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1


def test_alerts_deduplication_and_verified_resolution(client, monkeypatch: pytest.MonkeyPatch):
    # Force high CPU metrics
    high_cpu = SystemMetricsSnapshotSchema.model_validate(
        {
            "captured_at": datetime.now(timezone.utc).isoformat(),
            "cpu": {"utilization_percent": 97.5, "logical_cores": 8, "per_core_percent": [97.5]},
            "memory": {"total_mb": 16384, "used_mb": 4096, "available_mb": 12288, "utilization_percent": 25.0},
            "drives": [{"device": "C:\\", "mountpoint": "C:\\", "total_gb": 500, "used_gb": 100, "free_gb": 400, "utilization_percent": 20.0}],
            "primary_disk_percent": 20.0,
            "network": {"upload_bps": 0.0, "download_bps": 0.0, "bytes_sent": 0, "bytes_recv": 0, "interfaces": []},
            "host": {"os_name": "Windows", "os_version": "11", "platform": "Windows-11", "architecture": "AMD64", "hostname": "TEST"},
            "warnings": [],
        }
    )
    monkeypatch.setattr("src.monitoring.alert_service.collect_system_metrics", lambda **_: high_cpu)
    monkeypatch.setattr(
        "src.monitoring.alert_service.collect_docker_summary",
        lambda db, include_stats=False: type(
            "Doc", (), {"available": False, "daemon_running": False, "active_context": None, "diagnostic_message": "none"}
        )(),
    )

    # Evaluate twice -> deduped into 1 alert with occurrence_count == 2
    ev1 = client.post("/api/v1/monitoring/alerts/evaluate")
    assert ev1.status_code == 200
    ev2 = client.post("/api/v1/monitoring/alerts/evaluate")
    assert ev2.status_code == 200
    alerts = client.get("/api/v1/monitoring/alerts").json()
    cpu_alerts = [a for a in alerts["items"] if a["dedupe_key"] == "system:cpu_high"]
    assert len(cpu_alerts) == 1
    assert cpu_alerts[0]["occurrence_count"] == 2
    alert_id = cpu_alerts[0]["id"]

    # Attempting to resolve while CPU is still 97.5% MUST return 409
    blocked_resolve = client.post(f"/api/v1/monitoring/alerts/{alert_id}/resolve")
    assert blocked_resolve.status_code == 409

    # Mark read works
    read_resp = client.post(f"/api/v1/monitoring/alerts/{alert_id}/read")
    assert read_resp.status_code == 200
    assert read_resp.json()["alert"]["is_read"] is True

    # Drop CPU below threshold -> resolve verifies & succeeds!
    low_cpu = high_cpu.model_copy(
        update={"cpu": high_cpu.cpu.model_copy(update={"utilization_percent": 15.0})}
    )
    monkeypatch.setattr("src.monitoring.alert_service.collect_system_metrics", lambda **_: low_cpu)
    resolved = client.post(f"/api/v1/monitoring/alerts/{alert_id}/resolve")
    assert resolved.status_code == 200
    assert resolved.json()["alert"]["is_resolved"] is True


def test_preferences_validation_retention_and_dashboard(client):
    # Invalid ordering (warning >= critical) rejected
    bad = client.put(
        "/api/v1/monitoring/preferences",
        json={"cpu_warning_threshold": 92.0, "cpu_critical_threshold": 90.0},
    )
    assert bad.status_code == 422

    # Valid update persists
    good = client.put(
        "/api/v1/monitoring/preferences",
        json={"metrics_poll_interval_seconds": 10, "max_snapshot_rows": 60, "retention_days": 7},
    )
    assert good.status_code == 200
    assert good.json()["metrics_poll_interval_seconds"] == 10

    # Seed old snapshots exceeding retention_days and verify pruning
    SessionLocal = get_session_factory()
    old_ts = datetime.now(timezone.utc) - timedelta(days=30)
    with SessionLocal() as db:
        db.add(SystemMetricSnapshot(cpu_percent=10.0, captured_at=old_ts))
        db.add(ActivityEvent(source_module="system", event_type="old", severity="info", title="old", message="old", created_at=old_ts))
        db.add(MonitoringAlert(dedupe_key="old:1", source_module="system", category="test", severity="info", title="old", message="old", is_resolved=True, resolved_at=old_ts))
        db.commit()

    ret = client.post("/api/v1/monitoring/retention/run")
    assert ret.status_code == 200
    assert ret.json()["deleted_snapshots"] >= 1
    assert ret.json()["deleted_events"] >= 1
    assert ret.json()["deleted_resolved_alerts"] >= 1

    # Dashboard & Health smoke check
    dash = client.get("/api/v1/monitoring/dashboard")
    assert dash.status_code == 200
    dash_body = dash.json()
    assert "system" in dash_body
    assert "health" in dash_body
    assert "operational" in dash_body
    assert any(c["component_id"] == "agent_api" for c in dash_body["health"]["components"])


def test_websocket_monitoring_broadcast(client):
    with client.websocket_connect("/ws/v1/events") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "agent.connected"
        monitoring_collector.tick_once()
        event = ws.receive_json()
        assert event["type"] in {"monitoring.metrics", "monitoring.alert", "monitoring.activity"}
