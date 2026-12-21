"""Central detector registry for all supported development tools."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Optional

from src.integrations.environment.base_detector import BaseToolDetector, ToolDetection
from src.integrations.environment.database_detector import (
    MySqlDetector,
    PostgresDetector,
    SqliteDetector,
)
from src.integrations.environment.docker_detector import DockerComposeDetector, DockerDetector
from src.integrations.environment.editor_detector import (
    CursorDetector,
    VisualStudioDetector,
    VsCodeDetector,
)
from src.integrations.environment.generic_detector import (
    GenericToolDetector,
    PowerShellDetector,
    WindowsTerminalDetector,
)
from src.integrations.environment.git_detector import GitDetector
from src.integrations.environment.java_detector import JavaDetector
from src.integrations.environment.node_detector import NodeDetector
from src.integrations.environment.python_detector import PipDetector, PythonDetector


class DetectorRegistry:
    """Extensible registry mapping tool_id -> BaseToolDetector."""

    def __init__(self) -> None:
        self._detectors: Dict[str, BaseToolDetector] = {}

    def register(self, detector: BaseToolDetector) -> None:
        self._detectors[detector.tool_id] = detector

    def get(self, tool_id: str) -> Optional[BaseToolDetector]:
        return self._detectors.get(tool_id)

    def list_ids(self) -> List[str]:
        return list(self._detectors.keys())

    def all_detectors(self) -> List[BaseToolDetector]:
        return list(self._detectors.values())

    def run_all(self) -> List[ToolDetection]:
        detectors = list(self._detectors.values())
        if len(detectors) <= 1:
            return [detector.detect() for detector in detectors]
        with ThreadPoolExecutor(max_workers=6) as executor:
            return list(executor.map(lambda d: d.detect(), detectors))

    def run_one(self, tool_id: str) -> Optional[ToolDetection]:
        detector = self.get(tool_id)
        if detector is None:
            return None
        return detector.detect()


def build_default_registry() -> DetectorRegistry:
    """Construct the default Phase 3 registry covering all supported categories."""
    registry = DetectorRegistry()

    # 1. Programming Languages
    registry.register(PythonDetector())
    registry.register(NodeDetector())
    registry.register(JavaDetector())
    registry.register(
        GenericToolDetector(
            tool_id="go",
            display_name="Go",
            category="language",
            commands=["go"],
            version_args=["version"],
            version_regex=r"go(\d+\.\d+(?:\.\d+)?)",
            fallback_paths=[r"%ProgramFiles%\Go\bin\go.exe"],
            docs_url="https://go.dev/doc/",
        )
    )
    registry.register(
        GenericToolDetector(
            tool_id="rust",
            display_name="Rust",
            category="language",
            commands=["rustc"],
            version_args=["--version"],
            version_regex=r"rustc\s+(\d+\.\d+\.\d+)",
            fallback_paths=[r"%USERPROFILE%\.cargo\bin\rustc.exe"],
            docs_url="https://doc.rust-lang.org/",
        )
    )
    registry.register(
        GenericToolDetector(
            tool_id="php",
            display_name="PHP",
            category="language",
            commands=["php"],
            version_args=["--version"],
            version_regex=r"PHP\s+(\d+\.\d+\.\d+)",
            docs_url="https://www.php.net/docs.php",
        )
    )

    # 2. Package Managers
    registry.register(
        GenericToolDetector(
            tool_id="npm",
            display_name="npm",
            category="package_manager",
            commands=["npm"],
            version_args=["--version"],
            docs_url="https://docs.npmjs.com/",
        )
    )
    registry.register(
        GenericToolDetector(
            tool_id="npx",
            display_name="npx",
            category="package_manager",
            commands=["npx"],
            version_args=["--version"],
            docs_url="https://docs.npmjs.com/cli/commands/npx",
        )
    )
    registry.register(
        GenericToolDetector(
            tool_id="pnpm",
            display_name="pnpm",
            category="package_manager",
            commands=["pnpm"],
            version_args=["--version"],
            docs_url="https://pnpm.io/",
        )
    )
    registry.register(
        GenericToolDetector(
            tool_id="yarn",
            display_name="Yarn",
            category="package_manager",
            commands=["yarn"],
            version_args=["--version"],
            docs_url="https://yarnpkg.com/",
        )
    )
    registry.register(PipDetector())
    registry.register(
        GenericToolDetector(
            tool_id="uv",
            display_name="uv",
            category="package_manager",
            commands=["uv"],
            version_args=["--version"],
            version_regex=r"uv\s+(\d+\.\d+\.\d+)",
            fallback_paths=[r"%USERPROFILE%\.local\bin\uv.exe"],
            docs_url="https://docs.astral.sh/uv/",
        )
    )
    registry.register(
        GenericToolDetector(
            tool_id="poetry",
            display_name="Poetry",
            category="package_manager",
            commands=["poetry"],
            version_args=["--version"],
            version_regex=r"version\s+(\d+\.\d+\.\d+)",
            docs_url="https://python-poetry.org/docs/",
        )
    )
    registry.register(
        GenericToolDetector(
            tool_id="cargo",
            display_name="Cargo",
            category="package_manager",
            commands=["cargo"],
            version_args=["--version"],
            version_regex=r"cargo\s+(\d+\.\d+\.\d+)",
            fallback_paths=[r"%USERPROFILE%\.cargo\bin\cargo.exe"],
            docs_url="https://doc.rust-lang.org/cargo/",
        )
    )
    registry.register(
        GenericToolDetector(
            tool_id="composer",
            display_name="Composer",
            category="package_manager",
            commands=["composer"],
            version_args=["--version"],
            version_regex=r"Composer version\s+(\d+\.\d+\.\d+)",
            docs_url="https://getcomposer.org/doc/",
        )
    )

    # 3. Version Control
    registry.register(GitDetector())

    # 4. Containers
    registry.register(DockerDetector())
    registry.register(DockerComposeDetector())

    # 5. Editors
    registry.register(VsCodeDetector())
    registry.register(CursorDetector())
    registry.register(VisualStudioDetector())

    # 6. Build Tools
    registry.register(
        GenericToolDetector(
            tool_id="maven",
            display_name="Maven",
            category="build_tool",
            commands=["mvn"],
            version_args=["--version"],
            version_regex=r"Apache Maven\s+(\d+\.\d+\.\d+)",
            fallback_paths=[r"%MAVEN_HOME%\bin\mvn.cmd"],
            docs_url="https://maven.apache.org/guides/",
        )
    )
    registry.register(
        GenericToolDetector(
            tool_id="gradle",
            display_name="Gradle",
            category="build_tool",
            commands=["gradle"],
            version_args=["--version"],
            version_regex=r"Gradle\s+(\d+\.\d+(?:\.\d+)?)",
            fallback_paths=[r"%GRADLE_HOME%\bin\gradle.bat"],
            docs_url="https://docs.gradle.org/",
        )
    )

    # 7. Databases
    registry.register(PostgresDetector())
    registry.register(MySqlDetector())
    registry.register(SqliteDetector())

    # 8. Runtime Tools / System Utilities
    registry.register(PowerShellDetector())
    registry.register(WindowsTerminalDetector())

    return registry
