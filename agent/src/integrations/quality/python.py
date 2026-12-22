"""Python quality tool detection (pytest, unittest, pytest-cov, coverage, Ruff, Flake8, Pylint, Black, mypy, Pyright)."""

from __future__ import annotations

import re
import shutil
import subprocess
import tomllib
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from src.integrations.quality.base import DetectedQualityTool
from src.integrations.quality.common import (
    existing_config_files,
    find_python_env_executables,
    find_python_tool,
    probe_tool_version,
)

_PY_TOOL_SPECS = [
    {
        "tool_id": "pytest",
        "name": "pytest",
        "category": "testing",
        "binary": "pytest",
        "pkg_names": ["pytest"],
        "configs": ["pytest.ini", "pyproject.toml", "setup.cfg", "conftest.py"],
        "supports_selector": True,
        "supports_coverage": True,
    },
    {
        "tool_id": "pytest-cov",
        "name": "pytest-cov",
        "category": "coverage",
        "binary": None,
        "pkg_names": ["pytest-cov"],
        "configs": ["pyproject.toml", ".coveragerc"],
        "supports_selector": False,
        "supports_coverage": True,
    },
    {
        "tool_id": "coverage",
        "name": "coverage.py",
        "category": "coverage",
        "binary": "coverage",
        "pkg_names": ["coverage"],
        "configs": [".coveragerc", "pyproject.toml", "setup.cfg"],
        "supports_selector": False,
        "supports_coverage": True,
    },
    {
        "tool_id": "ruff",
        "name": "Ruff",
        "category": "linting",
        "binary": "ruff",
        "pkg_names": ["ruff"],
        "configs": ["ruff.toml", ".ruff.toml", "pyproject.toml"],
        "supports_selector": False,
        "supports_coverage": False,
    },
    {
        "tool_id": "flake8",
        "name": "Flake8",
        "category": "linting",
        "binary": "flake8",
        "pkg_names": ["flake8"],
        "configs": [".flake8", "setup.cfg", "tox.ini"],
        "supports_selector": False,
        "supports_coverage": False,
    },
    {
        "tool_id": "pylint",
        "name": "Pylint",
        "category": "linting",
        "binary": "pylint",
        "pkg_names": ["pylint"],
        "configs": [".pylintrc", "pylintrc", "pyproject.toml"],
        "supports_selector": False,
        "supports_coverage": False,
    },
    {
        "tool_id": "black",
        "name": "Black",
        "category": "formatting",
        "binary": "black",
        "pkg_names": ["black"],
        "configs": ["pyproject.toml"],
        "supports_selector": False,
        "supports_coverage": False,
    },
    {
        "tool_id": "mypy",
        "name": "mypy",
        "category": "typechecking",
        "binary": "mypy",
        "pkg_names": ["mypy"],
        "configs": ["mypy.ini", ".mypy.ini", "pyproject.toml", "setup.cfg"],
        "supports_selector": False,
        "supports_coverage": False,
    },
    {
        "tool_id": "pyright",
        "name": "Pyright",
        "category": "typechecking",
        "binary": "pyright",
        "pkg_names": ["pyright"],
        "configs": ["pyrightconfig.json", "pyproject.toml"],
        "supports_selector": False,
        "supports_coverage": False,
    },
]

_REQ_NAME_RE = re.compile(r"^\s*([A-Za-z0-9_.\-]+)")


def _find_python_interpreter(project_root: Path) -> Tuple[Optional[str], str]:
    for scripts_dir in find_python_env_executables(project_root):
        for candidate_name in ("python.exe", "python3.exe", "python", "python3"):
            p = scripts_dir / candidate_name
            if p.is_file():
                return str(p.resolve()), "project"
    for name in ("python", "python3"):
        exe = shutil.which(name)
        if exe:
            return str(Path(exe).resolve()), "global"
    return None, "missing"


def _read_declared_python_deps(project_root: Path) -> Set[str]:
    declared: Set[str] = set()
    for req_name in ("requirements.txt", "requirements-dev.txt", "requirements/dev.txt"):
        p = project_root / req_name
        if p.is_file():
            try:
                for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                    stripped = line.strip()
                    if not stripped or stripped.startswith("#") or stripped.startswith("-"):
                        continue
                    m = _REQ_NAME_RE.match(stripped)
                    if m:
                        declared.add(m.group(1).lower().replace("_", "-"))
            except OSError:
                pass

    pyproject = project_root / "pyproject.toml"
    if pyproject.is_file():
        try:
            data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
            proj = data.get("project") if isinstance(data.get("project"), dict) else {}
            deps = list(proj.get("dependencies") or [])
            opt_deps = proj.get("optional-dependencies") or {}
            if isinstance(opt_deps, dict):
                for vals in opt_deps.values():
                    if isinstance(vals, list):
                        deps.extend(vals)
            for item in deps:
                if isinstance(item, str):
                    m = _REQ_NAME_RE.match(item)
                    if m:
                        declared.add(m.group(1).lower().replace("_", "-"))
            tool_sec = data.get("tool") if isinstance(data.get("tool"), dict) else {}
            for key in tool_sec:
                declared.add(str(key).lower())
        except (OSError, tomllib.TOMLDecodeError):
            pass
    return declared


def _probe_python_module_version(py_exe: str, module_name: str, cwd: Path) -> Optional[str]:
    try:
        res = subprocess.run(
            [py_exe, "-c", f"import importlib.metadata as m; print(m.version({module_name!r}))"],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=4,
            shell=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip().splitlines()[0][:64]
    except Exception:
        pass
    return None


def detect_python_tools(project_root: Path) -> List[DetectedQualityTool]:
    """Detect Python test runners, linters, formatters, type checkers, and coverage tools."""
    has_python_markers = any(
        (project_root / fname).exists()
        for fname in (
            "pyproject.toml",
            "requirements.txt",
            "setup.py",
            "setup.cfg",
            "pytest.ini",
            "tox.ini",
            "ruff.toml",
            ".ruff.toml",
            ".flake8",
            "mypy.ini",
            "pyrightconfig.json",
            ".venv",
            "venv",
        )
    ) or any(project_root.glob("*.py"))

    if not has_python_markers:
        return []

    declared = _read_declared_python_deps(project_root)
    py_exe, py_scope = _find_python_interpreter(project_root)
    results: List[DetectedQualityTool] = []

    # Built-in unittest via available Python interpreter
    py_version: Optional[str] = None
    if py_exe:
        py_version, _ = probe_tool_version(py_exe, ["--version"], cwd=project_root)
    results.append(
        DetectedQualityTool(
            tool_id="unittest",
            name="Python unittest",
            ecosystem="python",
            category="testing",
            installed=bool(py_exe and py_version),
            scope=py_scope if (py_exe and py_version) else "missing",
            executable_path=py_exe if (py_exe and py_version) else None,
            version=py_version,
            config_files=existing_config_files(project_root, ["pyproject.toml", "setup.cfg"]),
            available_scripts=["python -m unittest discover"] if py_exe else [],
            diagnostic=None if py_exe else "Python interpreter not found on project venv or PATH.",
            supports_file_target=True,
            supports_test_selector=True,
            supports_coverage=False,
        )
    )

    for spec in _PY_TOOL_SPECS:
        configs = existing_config_files(project_root, spec["configs"])
        is_declared = any(p in declared for p in spec["pkg_names"])

        if spec["binary"] is None:
            # Module plugin (e.g. pytest-cov) checked via interpreter metadata
            version = _probe_python_module_version(py_exe, "pytest-cov", project_root) if py_exe else None
            installed = bool(version)
            scope = py_scope if installed else "missing"
            exe_path = py_exe if installed else None
            diagnostic = (
                None
                if installed
                else ("Declared in dependencies but not installed in interpreter." if is_declared else "Package pytest-cov not installed.")
            )
        else:
            exe_path, scope = find_python_tool(project_root, spec["binary"])
            version = None
            diagnostic = None
            installed = False
            if exe_path:
                version, err = probe_tool_version(exe_path, ["--version"], cwd=project_root)
                if err and version is None:
                    diagnostic = err
                else:
                    installed = True
            elif is_declared or configs:
                diagnostic = (
                    f"{spec['name']} is referenced in project config/requirements, "
                    f"but '{spec['binary']}' was not found in project venv or PATH."
                )

        if not installed and not is_declared and spec["tool_id"] not in ("pytest", "ruff", "black", "mypy"):
            continue

        results.append(
            DetectedQualityTool(
                tool_id=spec["tool_id"],
                name=spec["name"],
                ecosystem="python",
                category=spec["category"],
                installed=installed,
                scope=scope if installed else "missing",
                executable_path=exe_path if installed else None,
                version=version,
                config_files=configs,
                available_scripts=[],
                diagnostic=diagnostic,
                supports_file_target=True,
                supports_test_selector=bool(spec["supports_selector"]),
                supports_coverage=bool(spec["supports_coverage"]),
            )
        )

    # Expose Ruff format capability cleanly alongside Ruff linting when Ruff is installed
    ruff_entry = next((r for r in results if r.tool_id == "ruff" and r.installed), None)
    if ruff_entry:
        results.append(
            DetectedQualityTool(
                tool_id="ruff-format",
                name="Ruff Format",
                ecosystem="python",
                category="formatting",
                installed=True,
                scope=ruff_entry.scope,
                executable_path=ruff_entry.executable_path,
                version=ruff_entry.version,
                config_files=ruff_entry.config_files,
                available_scripts=[],
                diagnostic=None,
                supports_file_target=True,
                supports_test_selector=False,
                supports_coverage=False,
            )
        )

    return results
