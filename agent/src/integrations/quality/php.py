"""PHP quality tool detection (PHPUnit, PHPStan, PHP CS Fixer, PHP_CodeSniffer)."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import List, Optional, Tuple

from src.integrations.quality.base import DetectedQualityTool
from src.integrations.quality.common import existing_config_files, probe_tool_version

_PHP_SPECS = [
    ("phpunit", "PHPUnit", "testing", "phpunit", ["phpunit.xml", "phpunit.xml.dist"]),
    ("phpstan", "PHPStan", "typechecking", "phpstan", ["phpstan.neon", "phpstan.neon.dist"]),
    ("php-cs-fixer", "PHP CS Fixer", "formatting", "php-cs-fixer", [".php-cs-fixer.php", ".php-cs-fixer.dist.php"]),
    ("phpcs", "PHP_CodeSniffer", "linting", "phpcs", ["phpcs.xml", "phpcs.xml.dist"]),
]


def _find_vendor_bin(project_root: Path, binary: str) -> Tuple[Optional[str], str]:
    vendor_bin = project_root / "vendor" / "bin"
    if vendor_bin.is_dir():
        exts = [".bat", ".exe", ".cmd", ""] if os.name == "nt" else [""]
        for ext in exts:
            c = vendor_bin / f"{binary}{ext}"
            if c.is_file():
                return str(c.resolve()), "project"
    g = shutil.which(binary)
    if g:
        return str(Path(g).resolve()), "global"
    return None, "missing"


def detect_php_tools(project_root: Path) -> List[DetectedQualityTool]:
    if not (project_root / "composer.json").exists() and not any(project_root.glob("*.php")):
        return []
    results: List[DetectedQualityTool] = []
    for tool_id, name, category, binary, cfgs in _PHP_SPECS:
        configs = existing_config_files(project_root, cfgs)
        exe, scope = _find_vendor_bin(project_root, binary)
        version, err = probe_tool_version(exe, ["--version"], cwd=project_root) if exe else (None, None)
        installed = bool(exe and not err)
        results.append(
            DetectedQualityTool(
                tool_id=tool_id,
                name=name,
                ecosystem="php",
                category=category,
                installed=installed,
                scope=scope if installed else "missing",
                executable_path=exe if installed else None,
                version=version,
                config_files=configs,
                diagnostic=err if exe and err else (None if installed else f"'{binary}' not found in vendor/bin or PATH."),
                supports_file_target=True,
                supports_test_selector=(tool_id == "phpunit"),
                supports_coverage=False,
            )
        )
    return results
