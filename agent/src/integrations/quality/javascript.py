"""JavaScript & TypeScript quality tool detection (Vitest, Jest, Playwright, Cypress, Mocha, ESLint, Biome, Prettier, TypeScript)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

from src.integrations.quality.base import DetectedQualityTool
from src.integrations.quality.common import (
    existing_config_files,
    extract_relevant_scripts,
    find_node_bin,
    probe_tool_version,
)

_JS_TOOL_SPECS = [
    {
        "tool_id": "vitest",
        "name": "Vitest",
        "category": "testing",
        "binary": "vitest",
        "pkg_names": ["vitest"],
        "configs": ["vitest.config.ts", "vitest.config.js", "vitest.config.mjs", "vite.config.ts", "vite.config.js"],
        "supports_selector": True,
        "supports_coverage": True,
    },
    {
        "tool_id": "jest",
        "name": "Jest",
        "category": "testing",
        "binary": "jest",
        "pkg_names": ["jest"],
        "configs": ["jest.config.js", "jest.config.ts", "jest.config.mjs", "jest.config.json"],
        "supports_selector": True,
        "supports_coverage": True,
    },
    {
        "tool_id": "playwright",
        "name": "Playwright",
        "category": "testing",
        "binary": "playwright",
        "pkg_names": ["@playwright/test", "playwright"],
        "configs": ["playwright.config.ts", "playwright.config.js"],
        "supports_selector": True,
        "supports_coverage": False,
    },
    {
        "tool_id": "cypress",
        "name": "Cypress",
        "category": "testing",
        "binary": "cypress",
        "pkg_names": ["cypress"],
        "configs": ["cypress.config.ts", "cypress.config.js", "cypress.config.mjs"],
        "supports_selector": False,
        "supports_coverage": False,
    },
    {
        "tool_id": "mocha",
        "name": "Mocha",
        "category": "testing",
        "binary": "mocha",
        "pkg_names": ["mocha"],
        "configs": [".mocharc.json", ".mocharc.js", ".mocharc.yaml", ".mocharc.yml"],
        "supports_selector": True,
        "supports_coverage": False,
    },
    {
        "tool_id": "eslint",
        "name": "ESLint",
        "category": "linting",
        "binary": "eslint",
        "pkg_names": ["eslint"],
        "configs": ["eslint.config.js", "eslint.config.mjs", ".eslintrc.json", ".eslintrc.js", ".eslintrc.yml"],
        "supports_selector": False,
        "supports_coverage": False,
    },
    {
        "tool_id": "biome",
        "name": "Biome",
        "category": "linting",
        "binary": "biome",
        "pkg_names": ["@biomejs/biome"],
        "configs": ["biome.json", "biome.jsonc"],
        "supports_selector": False,
        "supports_coverage": False,
    },
    {
        "tool_id": "prettier",
        "name": "Prettier",
        "category": "formatting",
        "binary": "prettier",
        "pkg_names": ["prettier"],
        "configs": [".prettierrc", ".prettierrc.json", ".prettierrc.js", "prettier.config.js"],
        "supports_selector": False,
        "supports_coverage": False,
    },
    {
        "tool_id": "tsc",
        "name": "TypeScript Compiler (tsc)",
        "category": "typechecking",
        "binary": "tsc",
        "pkg_names": ["typescript"],
        "configs": ["tsconfig.json"],
        "supports_selector": False,
        "supports_coverage": False,
    },
]


def _read_package_json(project_root: Path) -> Dict[str, object]:
    pkg_path = project_root / "package.json"
    if not pkg_path.is_file():
        return {}
    try:
        data = json.loads(pkg_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def detect_javascript_tools(project_root: Path) -> List[DetectedQualityTool]:
    """Detect JS/TS testing, linting, formatting, and type-checking tools cleanly."""
    pkg = _read_package_json(project_root)
    if not pkg and not (project_root / "tsconfig.json").exists():
        # Still detect only if JS/TS signals exist in root
        has_any_js = any(
            (project_root / cfg).exists()
            for spec in _JS_TOOL_SPECS
            for cfg in spec["configs"]
        )
        if not has_any_js:
            return []

    deps: Dict[str, str] = {}
    for section in ("dependencies", "devDependencies", "peerDependencies"):
        sec = pkg.get(section)
        if isinstance(sec, dict):
            deps.update({k: str(v) for k, v in sec.items()})

    scripts = pkg.get("scripts") if isinstance(pkg.get("scripts"), dict) else {}
    results: List[DetectedQualityTool] = []

    for spec in _JS_TOOL_SPECS:
        configs = existing_config_files(project_root, spec["configs"])
        declared_in_pkg = any(p in deps for p in spec["pkg_names"])
        matched_scripts = extract_relevant_scripts(scripts, [spec["binary"], spec["tool_id"]])
        if spec["tool_id"] == "biome" and "biome" in pkg:
            configs.append("package.json")

        exe_path, scope = find_node_bin(project_root, spec["binary"])
        version = None
        diagnostic = None
        installed = False

        if exe_path:
            version, err = probe_tool_version(exe_path, ["--version"], cwd=project_root)
            if err and version is None:
                diagnostic = err
            else:
                installed = True
        elif declared_in_pkg or configs or matched_scripts:
            diagnostic = (
                f"{spec['name']} is referenced in project config/package.json, "
                f"but executable '{spec['binary']}' was not found in node_modules/.bin or PATH."
            )

        # Avoid cluttering unrelated JS projects with missing optional frameworks unless referenced
        if not installed and not declared_in_pkg and not configs and not matched_scripts:
            # Always include core baseline tools for JS projects if package.json exists? Keep concise:
            if spec["tool_id"] not in ("vitest", "jest", "eslint", "prettier", "tsc"):
                continue

        results.append(
            DetectedQualityTool(
                tool_id=spec["tool_id"],
                name=spec["name"],
                ecosystem="javascript",
                category=spec["category"],
                installed=installed,
                scope=scope if installed else "missing",
                executable_path=exe_path if installed else None,
                version=version,
                config_files=configs,
                available_scripts=matched_scripts,
                diagnostic=diagnostic,
                supports_file_target=True,
                supports_test_selector=bool(spec["supports_selector"]),
                supports_coverage=bool(spec["supports_coverage"]),
            )
        )

    return results
