"""Java quality tool detection (Maven/Gradle JUnit, Checkstyle, SpotBugs)."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import List

from src.integrations.quality.base import DetectedQualityTool
from src.integrations.quality.common import existing_config_files, probe_tool_version


def detect_java_tools(project_root: Path) -> List[DetectedQualityTool]:
    pom = (project_root / "pom.xml").is_file()
    gradle = (project_root / "build.gradle").is_file() or (project_root / "build.gradle.kts").is_file()
    if not pom and not gradle and not any(project_root.glob("*.java")):
        return []

    results: List[DetectedQualityTool] = []
    mvnw = project_root / ("mvnw.cmd" if os.name == "nt" else "mvnw")
    gradlew = project_root / ("gradlew.bat" if os.name == "nt" else "gradlew")

    runner_exe = None
    runner_scope = "missing"
    if mvnw.is_file():
        runner_exe, runner_scope = str(mvnw.resolve()), "project"
    elif gradlew.is_file():
        runner_exe, runner_scope = str(gradlew.resolve()), "project"
    elif pom and shutil.which("mvn"):
        runner_exe, runner_scope = str(Path(shutil.which("mvn")).resolve()), "global"
    elif gradle and shutil.which("gradle"):
        runner_exe, runner_scope = str(Path(shutil.which("gradle")).resolve()), "global"

    version, err = probe_tool_version(runner_exe, ["--version"], cwd=project_root) if runner_exe else (None, None)
    build_installed = bool(runner_exe and not err)

    results.append(
        DetectedQualityTool(
            tool_id="junit",
            name="JUnit (Maven/Gradle)",
            ecosystem="java",
            category="testing",
            installed=build_installed,
            scope=runner_scope if build_installed else "missing",
            executable_path=runner_exe if build_installed else None,
            version=version,
            config_files=existing_config_files(project_root, ["pom.xml", "build.gradle", "build.gradle.kts"]),
            diagnostic=None if build_installed else "Maven/Gradle build wrapper or CLI not found on PATH.",
            supports_file_target=False,
            supports_test_selector=True,
            supports_coverage=False,
        )
    )

    for tool_id, name, cfg in (
        ("checkstyle", "Checkstyle", ["checkstyle.xml", "config/checkstyle/checkstyle.xml"]),
        ("spotbugs", "SpotBugs", ["spotbugs-exclude.xml"]),
    ):
        cfgs = existing_config_files(project_root, cfg)
        cli = shutil.which(tool_id)
        if cli or cfgs:
            v, e = probe_tool_version(cli, ["--version"], cwd=project_root) if cli else (None, None)
            installed = bool(cli and not e)
            results.append(
                DetectedQualityTool(
                    tool_id=tool_id,
                    name=name,
                    ecosystem="java",
                    category="linting",
                    installed=installed,
                    scope="global" if installed else "missing",
                    executable_path=cli if installed else None,
                    version=v,
                    config_files=cfgs,
                    diagnostic=None if installed else f"{name} standalone CLI not installed (may run via Maven/Gradle plugins).",
                    supports_file_target=False,
                )
            )
    return results
