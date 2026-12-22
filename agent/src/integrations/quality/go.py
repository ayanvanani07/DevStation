"""Go quality tool detection (go test, go vet, golangci-lint, gofmt)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import List

from src.integrations.quality.base import DetectedQualityTool
from src.integrations.quality.common import existing_config_files, probe_tool_version


def detect_go_tools(project_root: Path) -> List[DetectedQualityTool]:
    if not (project_root / "go.mod").is_file() and not any(project_root.glob("*.go")):
        return []

    results: List[DetectedQualityTool] = []
    go_exe = shutil.which("go")
    go_ver, go_err = probe_tool_version(go_exe, ["version"], cwd=project_root) if go_exe else (None, None)
    go_ok = bool(go_exe and not go_err)

    configs = existing_config_files(project_root, ["go.mod", "go.sum"])
    results.append(
        DetectedQualityTool(
            tool_id="go-test",
            name="go test",
            ecosystem="go",
            category="testing",
            installed=go_ok,
            scope="global" if go_ok else "missing",
            executable_path=go_exe if go_ok else None,
            version=go_ver,
            config_files=configs,
            diagnostic=None if go_ok else "Go toolchain ('go') is not installed on PATH.",
            supports_file_target=True,
            supports_test_selector=True,
            supports_coverage=True,
        )
    )
    results.append(
        DetectedQualityTool(
            tool_id="go-vet",
            name="go vet",
            ecosystem="go",
            category="linting",
            installed=go_ok,
            scope="global" if go_ok else "missing",
            executable_path=go_exe if go_ok else None,
            version=go_ver,
            config_files=configs,
            diagnostic=None if go_ok else "Go toolchain ('go') is not installed on PATH.",
        )
    )

    gofmt_exe = shutil.which("gofmt")
    results.append(
        DetectedQualityTool(
            tool_id="gofmt",
            name="gofmt",
            ecosystem="go",
            category="formatting",
            installed=bool(gofmt_exe),
            scope="global" if gofmt_exe else "missing",
            executable_path=gofmt_exe,
            version=go_ver if gofmt_exe else None,
            config_files=[],
            diagnostic=None if gofmt_exe else "gofmt not found on PATH.",
        )
    )

    lint_exe = shutil.which("golangci-lint")
    lint_ver, lint_err = probe_tool_version(lint_exe, ["--version"], cwd=project_root) if lint_exe else (None, None)
    lint_ok = bool(lint_exe and not lint_err)
    results.append(
        DetectedQualityTool(
            tool_id="golangci-lint",
            name="golangci-lint",
            ecosystem="go",
            category="linting",
            installed=lint_ok,
            scope="global" if lint_ok else "missing",
            executable_path=lint_exe if lint_ok else None,
            version=lint_ver,
            config_files=existing_config_files(project_root, [".golangci.yml", ".golangci.yaml"]),
            diagnostic=None if lint_ok else "golangci-lint not found on PATH.",
        )
    )
    return results
