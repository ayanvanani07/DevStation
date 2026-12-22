"""Rust quality tool detection (cargo test, Clippy, rustfmt)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import List

from src.integrations.quality.base import DetectedQualityTool
from src.integrations.quality.common import existing_config_files, probe_tool_version


def detect_rust_tools(project_root: Path) -> List[DetectedQualityTool]:
    if not (project_root / "Cargo.toml").is_file() and not any(project_root.glob("*.rs")):
        return []

    results: List[DetectedQualityTool] = []
    cargo_exe = shutil.which("cargo")
    cargo_ver, cargo_err = probe_tool_version(cargo_exe, ["--version"], cwd=project_root) if cargo_exe else (None, None)
    cargo_ok = bool(cargo_exe and not cargo_err)
    configs = existing_config_files(project_root, ["Cargo.toml", "Cargo.lock"])

    results.append(
        DetectedQualityTool(
            tool_id="cargo-test",
            name="cargo test",
            ecosystem="rust",
            category="testing",
            installed=cargo_ok,
            scope="global" if cargo_ok else "missing",
            executable_path=cargo_exe if cargo_ok else None,
            version=cargo_ver,
            config_files=configs,
            diagnostic=None if cargo_ok else "Cargo CLI is not installed on PATH.",
            supports_file_target=False,
            supports_test_selector=True,
            supports_coverage=False,
        )
    )

    clippy_ver, clippy_err = (
        probe_tool_version(cargo_exe, ["clippy", "--version"], cwd=project_root) if cargo_ok else (None, "Cargo missing")
    )
    clippy_ok = bool(cargo_ok and not clippy_err)
    results.append(
        DetectedQualityTool(
            tool_id="clippy",
            name="Clippy",
            ecosystem="rust",
            category="linting",
            installed=clippy_ok,
            scope="global" if clippy_ok else "missing",
            executable_path=cargo_exe if clippy_ok else None,
            version=clippy_ver,
            config_files=existing_config_files(project_root, ["clippy.toml", ".clippy.toml", "Cargo.toml"]),
            diagnostic=None if clippy_ok else "cargo clippy component not installed.",
        )
    )

    rustfmt_exe = shutil.which("rustfmt")
    fmt_ver, fmt_err = probe_tool_version(rustfmt_exe, ["--version"], cwd=project_root) if rustfmt_exe else (None, None)
    fmt_ok = bool(rustfmt_exe and not fmt_err)
    results.append(
        DetectedQualityTool(
            tool_id="rustfmt",
            name="rustfmt",
            ecosystem="rust",
            category="formatting",
            installed=fmt_ok,
            scope="global" if fmt_ok else "missing",
            executable_path=rustfmt_exe if fmt_ok else None,
            version=fmt_ver,
            config_files=existing_config_files(project_root, ["rustfmt.toml", ".rustfmt.toml"]),
            diagnostic=None if fmt_ok else "rustfmt is not installed on PATH.",
        )
    )
    return results
