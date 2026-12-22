"""Modular project quality tool detection registry."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict, List

from src.integrations.quality.base import DetectedQualityTool
from src.integrations.quality.go import detect_go_tools
from src.integrations.quality.java import detect_java_tools
from src.integrations.quality.javascript import detect_javascript_tools
from src.integrations.quality.php import detect_php_tools
from src.integrations.quality.python import detect_python_tools
from src.integrations.quality.rust import detect_rust_tools

DetectorFn = Callable[[Path], List[DetectedQualityTool]]


class QualityToolRegistry:
    """Extensible registry of ecosystem-specific project tool detectors."""

    def __init__(self) -> None:
        self._detectors: Dict[str, DetectorFn] = {}

    def register(self, ecosystem: str, detector: DetectorFn) -> None:
        self._detectors[ecosystem] = detector

    def detect_for_project(self, project_root: Path) -> List[DetectedQualityTool]:
        """Scan a validated project directory (and direct monorepo subdirs if needed) read-only."""
        tools: List[DetectedQualityTool] = []
        seen_keys: set[tuple[str, str]] = set()

        for _ecosystem, detector in self._detectors.items():
            for tool in detector(project_root):
                key = (tool.ecosystem, tool.tool_id)
                if key not in seen_keys:
                    seen_keys.add(key)
                    tools.append(tool)

        # Also inspect one level of standard monorepo/workspace folders when root didn't detect an ecosystem
        # (e.g. DevStation itself has frontend/ and agent/ under root).
        if project_root.is_dir():
            for child_name in ("frontend", "backend", "agent", "web", "server", "api"):
                child = project_root / child_name
                if not child.is_dir():
                    continue
                for _ecosystem, detector in self._detectors.items():
                    for tool in detector(child):
                        key = (tool.ecosystem, tool.tool_id)
                        existing_idx = next(
                            (
                                idx
                                for idx, t in enumerate(tools)
                                if (t.ecosystem, t.tool_id) == key
                            ),
                            None,
                        )
                        if existing_idx is None:
                            tool.config_files = [f"{child_name}/{cfg}" for cfg in tool.config_files]
                            tools.append(tool)
                            seen_keys.add(key)
                        elif not tools[existing_idx].installed and tool.installed:
                            tool.config_files = [f"{child_name}/{cfg}" for cfg in tool.config_files]
                            tools[existing_idx] = tool

        tools.sort(key=lambda item: (item.ecosystem, item.category, item.name.lower()))
        return tools


def build_default_registry() -> QualityToolRegistry:
    registry = QualityToolRegistry()
    registry.register("javascript", detect_javascript_tools)
    registry.register("python", detect_python_tools)
    registry.register("php", detect_php_tools)
    registry.register("java", detect_java_tools)
    registry.register("go", detect_go_tools)
    registry.register("rust", detect_rust_tools)
    return registry


quality_tool_registry = build_default_registry()
