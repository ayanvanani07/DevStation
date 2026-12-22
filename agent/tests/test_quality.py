"""Phase 10 tests: tool detection, controlled pytest execution, cancellation, parsers, coverage, lint, formatting, typecheck, and profiles."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import pytest

from src.integrations.quality.base import redact_quality_output
from src.integrations.quality.parsers import (
    parse_cobertura_xml,
    parse_coverage_json,
    parse_lcov,
    parse_lint_output,
    parse_typecheck_output,
)
from src.integrations.quality.process_manager import (
    ProcessExecutionResult,
    set_quality_command_runner,
)
from src.services.quality_detection_service import clear_detection_cache


@pytest.fixture(autouse=True)
def reset_quality_state():
    clear_detection_cache()
    yield
    set_quality_command_runner(None)
    clear_detection_cache()


def _register_project(client, path: Path, name: str = "SampleProject") -> int:
    res = client.post(
        "/api/v1/projects",
        json={
            "name": name,
            "path": str(path),
            "description": "Controlled fixture project",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


def test_real_python_pytest_execution_parsing_and_dashboard_status(client, tmp_path: Path) -> None:
    """Controlled sample Python+pytest fixture runs real pytest and transitions quality status."""
    proj_dir = tmp_path / "py_fixture"
    tests_dir = proj_dir / "tests"
    tests_dir.mkdir(parents=True)
    (proj_dir / "pyproject.toml").write_text("[project]\nname='pyfixture'\n", encoding="utf-8")

    test_file = tests_dir / "test_math.py"
    test_file.write_text(
        "def test_ok():\n    assert 2 + 2 == 4\n\ndef test_secret_redaction():\n    print('API_TOKEN=super_secret_123')\n    assert False, 'intentional failure'\n",
        encoding="utf-8",
    )

    pid = _register_project(client, proj_dir, "PyFixture")

    # Initial status before checks must be Not Checked
    summary_initial = client.get(f"/api/v1/quality/projects/{pid}/summary").json()
    assert summary_initial["quality_status"] == "Not Checked"

    # Scan detects real pytest and unittest without assuming missing tools
    scan = client.post(f"/api/v1/quality/projects/{pid}/scan")
    assert scan.status_code == 200
    tools = {t["tool_id"]: t for t in scan.json()["tools"]}
    assert tools["pytest"]["installed"] is True
    assert tools["unittest"]["installed"] is True

    # Run real pytest against controlled fixture -> fails 1 test, redacts secret, parses JUnit XML
    run_fail = client.post(
        f"/api/v1/quality/projects/{pid}/tests/run",
        json={"framework": "pytest"},
    )
    assert run_fail.status_code == 201, run_fail.text
    data_fail = run_fail.json()
    assert data_fail["status"] == "Failed"
    assert data_fail["parsed_available"] is True
    assert data_fail["total_tests"] == 2
    assert data_fail["passed_tests"] == 1
    assert data_fail["failed_tests"] == 1
    assert len(data_fail["findings"]) == 1
    assert "test_secret_redaction" in data_fail["findings"][0]["test_name"]
    assert "super_secret_123" not in (data_fail["stdout_excerpt"] or "")
    assert "API_TOKEN=[REDACTED]" in (data_fail["stdout_excerpt"] or "")

    summary_failing = client.get(f"/api/v1/quality/projects/{pid}/summary").json()
    assert summary_failing["quality_status"] == "Failing"

    # Fix controlled test file -> re-run should pass and become Healthy
    test_file.write_text("def test_ok():\n    assert 2 + 2 == 4\n", encoding="utf-8")
    rerun = client.post(f"/api/v1/quality/tests/{data_fail['id']}/rerun")
    assert rerun.status_code == 201
    assert rerun.json()["status"] == "Passed"
    assert rerun.json()["total_tests"] == 1
    assert rerun.json()["passed_tests"] == 1

    summary_healthy = client.get(f"/api/v1/quality/projects/{pid}/summary").json()
    assert summary_healthy["quality_status"] == "Healthy"

    # Verify history search, filtering, and deletion
    hist = client.get(f"/api/v1/quality/tests?project_id={pid}&status=Passed").json()
    assert len(hist) == 1
    del_res = client.delete(f"/api/v1/quality/tests/{data_fail['id']}")
    assert del_res.status_code == 200
    assert client.get(f"/api/v1/quality/tests/{data_fail['id']}").status_code == 404


def test_real_process_cancellation_and_path_security(client, tmp_path: Path) -> None:
    """Async pytest run can be canceled cleanly and path traversal / unsafe commands are rejected."""
    proj_dir = tmp_path / "cancel_fixture"
    tests_dir = proj_dir / "tests"
    tests_dir.mkdir(parents=True)
    (proj_dir / "pyproject.toml").write_text("[project]\nname='cancelfix'\n", encoding="utf-8")
    (tests_dir / "test_slow.py").write_text(
        "import time\n\ndef test_wait():\n    time.sleep(15)\n    assert True\n",
        encoding="utf-8",
    )

    pid = _register_project(client, proj_dir, "CancelFix")

    # Reject path traversal and shell injection
    bad_target = client.post(
        f"/api/v1/quality/projects/{pid}/tests/run",
        json={"framework": "pytest", "target_path": "../outside.py"},
    )
    assert bad_target.status_code == 400

    unconfirmed_cmd = client.post(
        f"/api/v1/quality/projects/{pid}/tests/run",
        json={"custom_command": "pytest --version", "confirm_custom_command": False},
    )
    assert unconfirmed_cmd.status_code == 409

    unsafe_cmd = client.post(
        f"/api/v1/quality/projects/{pid}/tests/run",
        json={"custom_command": "pytest; echo pwned", "confirm_custom_command": True},
    )
    assert unsafe_cmd.status_code == 400

    # Launch async run and cancel live subprocess
    async_res = client.post(
        f"/api/v1/quality/projects/{pid}/tests/run",
        json={"framework": "pytest", "async_run": True},
    )
    assert async_res.status_code == 201
    run_id = async_res.json()["id"]

    # Wait briefly until subprocess registers PID
    time.sleep(0.5)
    cancel_res = client.post(f"/api/v1/quality/tests/{run_id}/cancel")
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "Canceled"


def test_config_file_without_executable_is_reported_missing(client, tmp_path: Path) -> None:
    """Having package.json / ruff.toml / tsconfig.json without executables must NOT mark tools installed."""
    proj_dir = tmp_path / "js_missing"
    proj_dir.mkdir()
    (proj_dir / "package.json").write_text(
        json.dumps({"name": "missing-tools", "devDependencies": {"nonexistent-lint": "1.0.0"}}),
        encoding="utf-8",
    )
    (proj_dir / "ruff.toml").write_text("line-length = 100\n", encoding="utf-8")

    pid = _register_project(client, proj_dir, "MissingTools")
    tools = client.get(f"/api/v1/quality/projects/{pid}/tools").json()["tools"]

    ruff = next((t for t in tools if t["tool_id"] == "ruff"), None)
    assert ruff is not None
    assert ruff["installed"] is False
    assert "ruff.toml" in ruff["config_files"]

    # Attempting to run missing linter must return clean 400 instead of fake pass
    lint_fail = client.post(
        f"/api/v1/quality/projects/{pid}/lint/run",
        json={"tool_id": "ruff"},
    )
    assert lint_fail.status_code == 400


def test_coverage_lint_typecheck_format_and_profiles_pipeline(client, tmp_path: Path) -> None:
    """Test parsers, mocked TS/JS/Python tool execution, formatting confirmation, and Quality Profiles."""
    proj_dir = tmp_path / "ts_fixture"
    bin_dir = proj_dir / "node_modules" / ".bin"
    bin_dir.mkdir(parents=True)
    # Minimal .cmd / script placeholders so node_modules/.bin is discoverable;
    # command execution uses mocked runner below so no OS-dependent npm installs are needed.
    ext = ".cmd" if os.name == "nt" else ""
    for b in ("vitest", "eslint", "prettier", "tsc"):
        p = bin_dir / f"{b}{ext}"
        p.write_text("@echo off\necho 1.0.0\n" if os.name == "nt" else "#!/bin/sh\necho 1.0.0\n", encoding="utf-8")
        if os.name != "nt":
            p.chmod(0o755)

    (proj_dir / "package.json").write_text(
        json.dumps({"name": "tsfixture", "scripts": {"test": "vitest run", "lint": "eslint ."}}),
        encoding="utf-8",
    )
    (proj_dir / "tsconfig.json").write_text("{}", encoding="utf-8")

    # Write real Coverage.py JSON, Cobertura XML, and LCOV fixtures to verify parsers
    lcov_path = proj_dir / "lcov.info"
    lcov_path.write_text(
        "SF:src/index.ts\nDA:1,1\nDA:2,0\nLF:2\nLH:1\nBRF:2\nBRH:1\nFNF:1\nFNH:1\nend_of_record\n",
        encoding="utf-8",
    )
    cov_parsed_lcov = parse_lcov(lcov_path, proj_dir)
    assert cov_parsed_lcov is not None
    assert cov_parsed_lcov.line_coverage == 50.0
    assert cov_parsed_lcov.branch_coverage == 50.0
    assert cov_parsed_lcov.function_coverage == 100.0
    assert cov_parsed_lcov.file_breakdown[0]["uncovered_lines"] == [2]

    cov_json_file = tmp_path / "cov.json"
    cov_json_file.write_text(
        json.dumps(
            {
                "totals": {"covered_lines": 8, "num_statements": 10, "percent_covered": 80.0, "num_branches": 0, "covered_branches": 0},
                "files": {"app.py": {"summary": {"covered_lines": 8, "num_statements": 10, "percent_covered": 80.0}, "missing_lines": [3, 9]}},
            }
        ),
        encoding="utf-8",
    )
    cov_py = parse_coverage_json(cov_json_file, tmp_path)
    assert cov_py is not None and cov_py.line_coverage == 80.0

    cob_file = tmp_path / "cov.xml"
    cob_file.write_text(
        '<coverage line-rate="0.75" branch-rate="0.5" lines-valid="4" lines-covered="3"><packages><package><classes><class filename="a.py" line-rate="0.75"><lines><line number="1" hits="1"/><line number="2" hits="0"/></lines></class></classes></package></packages></coverage>',
        encoding="utf-8",
    )
    cob_parsed = parse_cobertura_xml(cob_file, tmp_path)
    assert cob_parsed is not None and cob_parsed.line_coverage == 75.0

    # Verify lint & typecheck parsers directly
    eslint_findings = parse_lint_output(
        "eslint",
        json.dumps([{"filePath": "src/a.ts", "messages": [{"line": 4, "column": 2, "severity": 2, "ruleId": "no-unused-vars", "message": "Unused x", "fix": {}}]}]),
        "",
        proj_dir,
    )
    assert len(eslint_findings) == 1 and eslint_findings[0].severity == "Error"

    tsc_findings = parse_typecheck_output("tsc", "src/a.ts(7,10): error TS2322: Type 'string' is not assignable to type 'number'.", "", proj_dir)
    assert len(tsc_findings) == 1 and tsc_findings[0].rule_id == "TS2322"

    pid = _register_project(client, proj_dir, "TsFixture")

    def fake_runner(command, cwd, timeout, run_id):
        joined = " ".join(command).lower()
        if "eslint" in joined:
            return ProcessExecutionResult(
                command=command,
                cwd=str(cwd),
                status="Failed",
                exit_code=1,
                stdout=json.dumps([{"filePath": "src/a.ts", "messages": [{"line": 4, "column": 2, "severity": 1, "ruleId": "prefer-const", "message": "Use const"}]}]),
                stderr="",
                output_truncated=False,
                duration_seconds=0.12,
            )
        if "tsc" in joined:
            return ProcessExecutionResult(
                command=command,
                cwd=str(cwd),
                status="Passed",
                exit_code=0,
                stdout="",
                stderr="",
                output_truncated=False,
                duration_seconds=0.15,
            )
        if "prettier" in joined:
            is_check = "--check" in command
            return ProcessExecutionResult(
                command=command,
                cwd=str(cwd),
                status="Failed" if is_check else "Passed",
                exit_code=1 if is_check else 0,
                stdout="[warn] src/a.ts" if is_check else "src/a.ts 12ms",
                stderr="",
                output_truncated=False,
                duration_seconds=0.09,
            )
        if "vitest" in joined:
            if len(command) == 1:
                return ProcessExecutionResult(
                    command=command,
                    cwd=str(cwd),
                    status="Passed",
                    exit_code=0,
                    stdout="",
                    stderr="",
                    output_truncated=False,
                    duration_seconds=0.05,
                )
            for part in command:
                if part.startswith("--outputFile="):
                    Path(part.split("=", 1)[1]).write_text(
                        json.dumps({"numTotalTests": 1, "numPassedTests": 1, "numFailedTests": 0, "testResults": []}),
                        encoding="utf-8",
                    )
            return ProcessExecutionResult(
                command=command,
                cwd=str(cwd),
                status="Passed",
                exit_code=0,
                stdout="1 passed",
                stderr="",
                output_truncated=False,
                duration_seconds=0.1,
            )
        return ProcessExecutionResult(
            command=command,
            cwd=str(cwd),
            status="Passed",
            exit_code=0,
            stdout="",
            stderr="",
            output_truncated=False,
            duration_seconds=0.05,
        )

    set_quality_command_runner(fake_runner)
    try:
        # Coverage discovery from lcov.info
        cov_res = client.get(f"/api/v1/quality/projects/{pid}/coverage")
        assert cov_res.status_code == 200
        assert cov_res.json()["has_report"] is True
        assert cov_res.json()["line_coverage"] == 50.0

        # Run Lint + Type Check + Check Formatting + Confirm Formatting
        lint_res = client.post(f"/api/v1/quality/projects/{pid}/lint/run", json={"tool_id": "eslint"})
        assert lint_res.status_code == 200
        assert lint_res.json()["warning_count"] == 1

        tc_res = client.post(f"/api/v1/quality/projects/{pid}/types/run", json={"tool_id": "tsc"})
        assert tc_res.status_code == 200
        assert tc_res.json()["status"] == "Passed"

        fmt_check = client.post(f"/api/v1/quality/projects/{pid}/format/check", json={"tool_id": "prettier"})
        assert fmt_check.status_code == 200
        assert fmt_check.json()["status"] == "Needs Formatting"

        fmt_unconfirmed = client.post(f"/api/v1/quality/projects/{pid}/format/run", json={"tool_id": "prettier", "confirm_format": False})
        assert fmt_unconfirmed.status_code == 409

        fmt_run = client.post(f"/api/v1/quality/projects/{pid}/format/run", json={"tool_id": "prettier", "confirm_format": True})
        assert fmt_run.status_code == 200
        assert fmt_run.json()["status"] == "Formatted"

        # Empty test output must yield Unknown rather than Passed
        empty_run = client.post(
            f"/api/v1/quality/projects/{pid}/tests/run",
            json={"custom_command": "vitest", "confirm_custom_command": True},
        )
        assert empty_run.status_code == 201
        assert empty_run.json()["status"] == "Unknown"

        # Quality profile creation & execution
        prof = client.post(
            "/api/v1/quality/profiles",
            json={
                "name": "TS Gate",
                "project_id": pid,
                "configuration": {
                    "test_framework": "vitest",
                    "lint_tool": "eslint",
                    "typecheck_tool": "tsc",
                    "steps_order": ["test", "lint", "typecheck"],
                },
            },
        )
        assert prof.status_code == 201
        prof_id = prof.json()["id"]

        exec_res = client.post(f"/api/v1/quality/profiles/{prof_id}/run", json={"project_id": pid})
        assert exec_res.status_code == 200
        assert exec_res.json()["status"] == "Passed"
        assert exec_res.json()["summary"]["steps"]["test"]["status"] == "Passed"

        dash = client.get("/api/v1/quality/dashboard").json()
        assert len(dash["projects"]) == 1
        assert dash["projects"][0]["quality_status"] == "Needs Attention"
    finally:
        set_quality_command_runner(None)


def test_secret_redaction_preserves_diagnostics() -> None:
    raw = "Error at line 10 with Bearer abcdef12345 and PASSWORD=topsecret https://user:pw@example.com"
    cleaned = redact_quality_output(raw)
    assert "abcdef12345" not in cleaned
    assert "topsecret" not in cleaned
    assert ":pw@" not in cleaned
    assert "Error at line 10" in cleaned
