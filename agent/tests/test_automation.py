"""Phase 12 tests: workflow builder, validation, security gates, execution engine, approvals, scheduler, events, and templates."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from database.connection import get_session_factory
from src.automation.scheduler import (
    compute_next_cron_run,
    validate_cron_expression,
    workflow_scheduler,
)
from src.models.automation import AutomationTrigger, AutomationWorkflow


def _register_project(client, path: Path, name: str = "AutoProj") -> int:
    res = client.post(
        "/api/v1/projects",
        json={"name": name, "path": str(path), "description": "Automation fixture"},
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


def test_validation_rejects_unregistered_actions_unsafe_vars_and_irreversible_retries(client, tmp_path: Path) -> None:
    proj = tmp_path / "auto_val"
    proj.mkdir()
    pid = _register_project(client, proj, "ValProj")

    bad_action = client.post(
        "/api/v1/automation/workflows",
        json={
            "name": "EvilAction",
            "project_id": pid,
            "steps": [{"name": "Bad", "action_type": "system.exec_raw", "configuration": {}}],
        },
    )
    assert bad_action.status_code == 400
    assert "unregistered" in bad_action.text.lower()

    bad_expr = client.post(
        "/api/v1/automation/workflows",
        json={
            "name": "EvilExpr",
            "project_id": pid,
            "steps": [
                {
                    "name": "Notify",
                    "action_type": "notification.emit",
                    "configuration": {"message": "{{__import__('os').system('id')}}"},
                }
            ],
        },
    )
    assert bad_expr.status_code == 400
    assert "disallowed" in bad_expr.text.lower()

    bad_retry = client.post(
        "/api/v1/automation/workflows",
        json={
            "name": "BadRetryDeploy",
            "project_id": pid,
            "steps": [
                {
                    "name": "Deploy",
                    "action_type": "hosting.trigger_deployment",
                    "configuration": {"hosted_project_id": 1},
                    "retry_configuration": {"max_retries": 2},
                }
            ],
        },
    )
    assert bad_retry.status_code == 400
    assert "retries are forbidden" in bad_retry.text.lower()


def test_real_workflow_execution_step_outputs_secret_redaction_and_retry(client, tmp_path: Path) -> None:
    proj = tmp_path / "py_auto"
    tests_dir = proj / "tests"
    tests_dir.mkdir(parents=True)
    (proj / "pyproject.toml").write_text("[project]\nname='pyauto'\n", encoding="utf-8")
    (tests_dir / "test_ok.py").write_text("def test_one():\n    assert 1 + 1 == 2\n", encoding="utf-8")
    pid = _register_project(client, proj, "PyAuto")

    wf_res = client.post(
        "/api/v1/automation/workflows",
        json={
            "name": "Python Check Pipeline",
            "description": "Checks env, runs real pytest, emits notification",
            "project_id": pid,
            "variables": [
                {"key": "api_secret", "value_type": "text", "value": "top_secret_987", "is_sensitive": True},
                {"key": "label", "value_type": "text", "value": "nightly"},
            ],
            "steps": [
                {
                    "name": "Check Environment",
                    "action_type": "env.check_tools",
                    "configuration": {"required_tools": ["python"]},
                },
                {
                    "name": "Run Pytest",
                    "action_type": "quality.run_tests",
                    "configuration": {"framework": "pytest"},
                },
                {
                    "name": "Notify Completion",
                    "action_type": "notification.emit",
                    "configuration": {
                        "title": "{{workflow.name}} ({{vars.label}})",
                        "message": "Pytest exit={{steps.run_pytest.exit_code}} secret={{vars.api_secret}}",
                        "level": "info",
                    },
                },
            ],
        },
    )
    assert wf_res.status_code == 201, wf_res.text
    wf = wf_res.json()
    # Secret must never be returned in API payload
    sec_var = next(v for v in wf["variables"] if v["key"] == "api_secret")
    assert sec_var["is_sensitive"] is True
    assert sec_var["value"] == "••••••••"
    assert sec_var["has_secret"] is True

    # Dry run does not create execution rows
    dry = client.post(f"/api/v1/automation/workflows/{wf['id']}/dry-run")
    assert dry.status_code == 200
    assert dry.json()["executed"] is False
    assert dry.json()["valid"] is True
    assert client.get("/api/v1/automation/executions").json() == []

    # Execute workflow end-to-end
    ex = client.post(
        f"/api/v1/automation/workflows/{wf['id']}/execute",
        json={"trigger_source": "manual", "async_run": False},
    )
    assert ex.status_code == 201, ex.text
    body = ex.json()
    assert body["status"] == "Completed"
    assert len(body["step_executions"]) == 3
    assert all(s["status"] == "Completed" for s in body["step_executions"])

    notify_out = body["step_executions"][2]["output_reference"] or ""
    assert "Pytest exit=0" in notify_out
    assert "top_secret_987" not in notify_out
    assert "[REDACTED]" in notify_out

    # Retry creates a new separate execution record
    retry = client.post(f"/api/v1/automation/executions/{body['id']}/retry")
    assert retry.status_code == 201
    assert retry.json()["id"] != body["id"]
    assert retry.json()["trigger_source"] == "retry"
    assert len(client.get("/api/v1/automation/executions").json()) == 2


def test_approval_gate_pauses_deployment_and_supports_reject_and_approve(client, tmp_path: Path) -> None:
    proj = tmp_path / "deploy_auto"
    proj.mkdir()
    pid = _register_project(client, proj, "DeployProj")

    wf = client.post(
        "/api/v1/automation/workflows",
        json={
            "name": "Gated Production Deploy",
            "project_id": pid,
            "steps": [
                {
                    "name": "Pre-deploy Notification",
                    "action_type": "notification.emit",
                    "configuration": {"message": "Preparing deploy"},
                },
                {
                    "name": "Production Deploy",
                    "action_type": "hosting.trigger_deployment",
                    "configuration": {"hosted_project_id": 999, "environment": "production"},
                    "requires_approval": True,
                },
            ],
        },
    ).json()

    # Execution pauses on step 2 waiting for explicit approval
    ex1 = client.post(
        f"/api/v1/automation/workflows/{wf['id']}/execute",
        json={"trigger_source": "manual", "async_run": False},
    ).json()
    assert ex1["status"] == "Waiting for Approval"
    assert ex1["step_executions"][0]["status"] == "Completed"
    assert ex1["step_executions"][1]["status"] == "Waiting for Approval"

    pending = client.get("/api/v1/automation/approvals?status=Pending").json()
    assert len(pending) == 1
    app_id = pending[0]["id"]

    # Rejecting approval marks execution Failed without triggering deploy
    rej = client.post(
        f"/api/v1/automation/approvals/{app_id}/reject",
        json={"note": "Hold production deploy"},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "Rejected"

    ex1_after = client.get(f"/api/v1/automation/executions/{ex1['id']}").json()
    assert ex1_after["status"] == "Failed"

    # Approving another execution resumes step 2 (which safely returns 404 because hosted project 999 does not exist — never fakes success)
    ex2 = client.post(
        f"/api/v1/automation/workflows/{wf['id']}/execute",
        json={"trigger_source": "manual", "async_run": False},
    ).json()
    app2_id = ex2["approvals"][0]["id"]
    app_res = client.post(
        f"/api/v1/automation/approvals/{app2_id}/approve",
        json={"async_run": False},
    )
    assert app_res.status_code == 200 and app_res.json()["status"] == "Approved"
    ex2_after = client.get(f"/api/v1/automation/executions/{ex2['id']}").json()
    assert ex2_after["status"] == "Failed"
    assert "not found" in (ex2_after["error_summary"] or "").lower()


def test_execution_cancellation_command_security_and_templates(client, tmp_path: Path) -> None:
    proj = tmp_path / "cancel_auto"
    tests_dir = proj / "tests"
    tests_dir.mkdir(parents=True)
    (proj / "pyproject.toml").write_text("[project]\nname='cancelauto'\n", encoding="utf-8")
    (tests_dir / "test_sleep.py").write_text("import time\n\ndef test_wait():\n    time.sleep(10)\n    assert True\n", encoding="utf-8")
    pid = _register_project(client, proj, "CancelAuto")

    # Unsafe shell injection command fails safely even if executed
    bad_cmd_wf = client.post(
        "/api/v1/automation/workflows",
        json={
            "name": "ShellInjectAttempt",
            "project_id": pid,
            "steps": [
                {
                    "name": "Bad Command",
                    "action_type": "command.run_preset",
                    "configuration": {"custom_command": "pytest; echo pwned"},
                    "requires_approval": False,
                }
            ],
        },
    ).json()
    bad_ex = client.post(f"/api/v1/automation/workflows/{bad_cmd_wf['id']}/execute", json={"async_run": False}).json()
    # Hits approval gate first because custom_command requires approval, and even after approval fails shell validation
    app_id = bad_ex["approvals"][0]["id"]
    client.post(f"/api/v1/automation/approvals/{app_id}/approve", json={"async_run": False})
    after = client.get(f"/api/v1/automation/executions/{bad_ex['id']}").json()
    assert after["status"] == "Failed"

    # Async cancellation
    slow_wf = client.post(
        "/api/v1/automation/workflows",
        json={
            "name": "Slow Pytest Workflow",
            "project_id": pid,
            "steps": [{"name": "Slow Pytest", "action_type": "quality.run_tests", "configuration": {"framework": "pytest"}}],
        },
    ).json()
    async_ex = client.post(f"/api/v1/automation/workflows/{slow_wf['id']}/execute", json={"async_run": True}).json()
    time.sleep(0.3)
    can = client.post(f"/api/v1/automation/executions/{async_ex['id']}/cancel")
    assert can.status_code == 200
    assert can.json()["status"] == "Cancelled"

    # Starter templates install cleanly and never auto-run
    tpls = client.get("/api/v1/automation/templates")
    assert tpls.status_code == 200 and len(tpls.json()) >= 5
    pre_execs = len(client.get("/api/v1/automation/executions").json())
    inst = client.post(
        "/api/v1/automation/templates/quality_check/install",
        json={"project_id": pid, "name": "Installed Quality Gate"},
    )
    assert inst.status_code == 201
    assert len(client.get("/api/v1/automation/executions").json()) == pre_execs


def test_scheduler_cron_missed_runs_disabled_triggers_and_events(client, tmp_path: Path) -> None:
    validate_cron_expression("*/15 * * * 1-5")
    nxt = compute_next_cron_run("0 12 * * *", after=datetime(2026, 12, 22, 10, 0, tzinfo=timezone.utc))
    assert nxt.hour == 12 and nxt.minute == 0

    with pytest.raises(ValueError):
        validate_cron_expression("99 * * * *")

    proj = tmp_path / "sched_auto"
    proj.mkdir()
    pid = _register_project(client, proj, "SchedProj")

    wf = client.post(
        "/api/v1/automation/workflows",
        json={
            "name": "Scheduled Notify",
            "project_id": pid,
            "steps": [{"name": "Notify", "action_type": "notification.emit", "configuration": {"message": "Tick"}}],
            "triggers": [
                {"trigger_type": "interval", "configuration": {"interval_seconds": 60}, "enabled": False},
                {"trigger_type": "event", "configuration": {"event_name": "quality.run_completed"}, "enabled": True},
            ],
        },
    ).json()

    trig_interval = next(t for t in wf["triggers"] if t["trigger_type"] == "interval")
    # Disabled schedule does not fire
    assert workflow_scheduler.tick_once(datetime.now(timezone.utc) + timedelta(minutes=2)) == 0

    # Enable schedule, then test stale missed run (>90s overdue) is skipped rather than replayed
    en = client.post(f"/api/v1/automation/triggers/{trig_interval['id']}/enable")
    assert en.status_code == 200 and en.json()["enabled"] is True

    SessionLocal = get_session_factory()
    with SessionLocal() as db:
        row = db.query(AutomationTrigger).filter(AutomationTrigger.id == trig_interval["id"]).first()
        row.next_run_at = datetime.now(timezone.utc) - timedelta(hours=2)
        db.commit()

    assert workflow_scheduler.tick_once() == 0  # Missed backlog skipped safely!

    # Disable schedule works cleanly
    dis = client.post(f"/api/v1/automation/triggers/{trig_interval['id']}/disable")
    assert dis.status_code == 200 and dis.json()["enabled"] is False

    # Event trigger dispatches cleanly
    ev_res = client.post(
        "/api/v1/automation/events/emit",
        json={"event_name": "quality.run_completed", "project_id": pid},
    )
    assert ev_res.status_code == 200
    assert ev_res.json()["triggered_workflows"] == 1
    time.sleep(0.4)
