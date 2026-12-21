"""Mocked unit and API tests for the Development Environment Manager."""

from pathlib import Path

from src.integrations.environment.base_detector import (
    BaseToolDetector,
    CommandResult,
    ToolDetection,
)
from src.integrations.environment.docker_detector import DockerDetector
from src.integrations.environment.generic_detector import GenericToolDetector
from src.integrations.environment.git_detector import GitDetector
from src.integrations.environment.node_detector import NodeDetector
from src.integrations.environment.python_detector import PythonDetector, discover_python_installations
from src.integrations.environment.registry import DetectorRegistry, build_default_registry
from src.services.environment_service import EnvironmentService, environment_service


def test_default_registry_contains_core_tools_and_is_extensible():
    registry = build_default_registry()
    ids = set(registry.list_ids())
    for expected in (
        "python",
        "node",
        "java",
        "go",
        "rust",
        "php",
        "npm",
        "npx",
        "pnpm",
        "yarn",
        "pip",
        "uv",
        "poetry",
        "cargo",
        "composer",
        "git",
        "docker",
        "docker_compose",
        "vscode",
        "cursor",
        "visual_studio",
        "maven",
        "gradle",
        "postgresql",
        "mysql",
        "sqlite",
        "powershell",
        "windows_terminal",
    ):
        assert expected in ids

    class CustomDetector(BaseToolDetector):
        tool_id = "custom_tool"
        display_name = "Custom Tool"
        category = "runtime_tool"

        def detect(self) -> ToolDetection:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=True,
                version="1.0.0",
                health="available",
                diagnostic_message="ok",
            )

    registry.register(CustomDetector())
    assert registry.run_one("custom_tool").version == "1.0.0"


def test_generic_detector_missing_valid_invalid_timeout_and_permission(monkeypatch):
    import src.integrations.environment.generic_detector as mod

    detector = GenericToolDetector(
        tool_id="go",
        display_name="Go",
        category="language",
        commands=["go"],
        version_args=["version"],
        version_regex=r"go(\d+\.\d+\.\d+)",
    )

    # 1. Missing executable
    monkeypatch.setattr(mod, "find_executables", lambda cmds, fallback_paths=(): (None, [], False))
    missing = detector.detect()
    assert missing.installed is False
    assert missing.health == "missing"

    # 2. Successful version detection
    monkeypatch.setattr(
        mod,
        "find_executables",
        lambda cmds, fallback_paths=(): (r"C:\Program Files\Go\bin\go.exe", [(r"C:\Program Files\Go\bin\go.exe", "PATH", True)], True),
    )
    monkeypatch.setattr(
        mod,
        "run_safe_command",
        lambda args, timeout=4.0: CommandResult(ok=True, returncode=0, stdout="go version go1.23.2 windows/amd64", stderr=""),
    )
    valid = detector.detect()
    assert valid.installed is True
    assert valid.version == "1.23.2"
    assert valid.health == "available"

    # 3. Unrecognized version output -> warning
    monkeypatch.setattr(
        mod,
        "run_safe_command",
        lambda args, timeout=4.0: CommandResult(ok=True, returncode=0, stdout="unexpected output", stderr=""),
    )
    invalid_ver = detector.detect()
    assert invalid_ver.installed is True
    assert invalid_ver.version is None
    assert invalid_ver.health == "warning"

    # 4. Timeout -> error
    monkeypatch.setattr(
        mod,
        "run_safe_command",
        lambda args, timeout=4.0: CommandResult(ok=False, returncode=None, stdout="", stderr="", timed_out=True, error="Command timed out after 4.0s."),
    )
    timed_out = detector.detect()
    assert timed_out.health == "error"

    # 5. Permission denied -> error
    monkeypatch.setattr(
        mod,
        "run_safe_command",
        lambda args, timeout=4.0: CommandResult(ok=False, returncode=None, stdout="", stderr="", permission_denied=True, error="Permission denied"),
    )
    perm_err = detector.detect()
    assert perm_err.health == "error"


def test_python_multiple_installations_and_project_venv(monkeypatch, tmp_path: Path):
    import src.integrations.environment.python_detector as mod

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    py312 = tmp_path / "Python312" / "python.exe"
    py313 = tmp_path / "Python313" / "python.exe"
    py_launcher = tmp_path / "py.exe"
    venv_py = tmp_path / "myproj" / "venv" / "Scripts" / "python.exe"
    for p in (py312, py313, py_launcher, venv_py):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("", encoding="utf-8")

    def fake_find(commands, fallback_paths=()):
        cmd = commands[0]
        if cmd == "python":
            return str(py313), [(str(py313), "PATH", True)], True
        if cmd == "python3":
            return str(py312), [(str(py312), "PATH", True)], True
        if cmd == "py":
            return str(py_launcher), [(str(py_launcher), "PATH", True)], True
        return None, [], False

    def fake_run(args, timeout=4.0):
        exe = args[0]
        if exe == str(py_launcher) and args[1] == "-0p":
            return CommandResult(ok=True, returncode=0, stdout=f"-V:3.13 * {py313}\n-V:3.12 {py312}", stderr="")
        if "312" in exe:
            return CommandResult(ok=True, returncode=0, stdout="3.12.7", stderr="")
        if "venv" in exe:
            return CommandResult(ok=True, returncode=0, stdout="3.13.1", stderr="")
        return CommandResult(ok=True, returncode=0, stdout="3.13.13", stderr="")

    monkeypatch.setattr(mod, "find_executables", fake_find)
    monkeypatch.setattr(mod, "run_safe_command", fake_run)

    result = discover_python_installations(project_paths=[str(tmp_path / "myproj")])
    assert len(result["installations"]) == 2
    assert len(result["virtual_environments"]) == 1
    assert result["virtual_environments"][0]["version"] == "3.13.1"

    monkeypatch.setattr(mod, "discover_python_installations", lambda project_paths=(): result)
    det = PythonDetector().detect()
    assert det.installed is True
    assert det.details["multiple_versions"] is True


def test_node_and_git_detectors(monkeypatch):
    import src.integrations.environment.git_detector as git_mod
    import src.integrations.environment.node_detector as node_mod

    monkeypatch.setattr(
        node_mod,
        "find_executables",
        lambda cmds, fallback_paths=(): (
            r"C:\Program Files\nodejs\node.exe" if cmds[0] == "node" else r"C:\Users\u\AppData\Local\Volta\volta.exe" if cmds[0] == "volta" else None,
            [(r"C:\Program Files\nodejs\node.exe", "PATH", True)] if cmds[0] == "node" else [(r"C:\Users\u\AppData\Local\Volta\volta.exe", "PATH", True)],
            True,
        ),
    )
    monkeypatch.setattr(
        node_mod,
        "run_safe_command",
        lambda args, timeout=3.5: CommandResult(ok=True, returncode=0, stdout="v22.11.0" if "node" in args[0] else "2.0.1", stderr=""),
    )
    node_det = NodeDetector().detect()
    assert node_det.installed is True
    assert node_det.version == "22.11.0"
    assert any(m["name"] == "Volta" for m in node_det.details["version_managers"])

    monkeypatch.setattr(
        git_mod,
        "find_executables",
        lambda cmds, fallback_paths=(): (r"C:\Program Files\Git\cmd\git.exe", [(r"C:\Program Files\Git\cmd\git.exe", "PATH", True)], True),
    )

    def fake_git_run(args, timeout=3.5):
        if args[1] == "--version":
            return CommandResult(ok=True, returncode=0, stdout="git version 2.47.1.windows.1", stderr="")
        if "init.defaultBranch" in args:
            return CommandResult(ok=True, returncode=0, stdout="main", stderr="")
        return CommandResult(ok=True, returncode=0, stdout="configured", stderr="")

    monkeypatch.setattr(git_mod, "run_safe_command", fake_git_run)
    git_det = GitDetector().detect()
    assert git_det.installed is True
    assert git_det.version == "2.47.1.windows.1"
    assert git_det.details["default_branch"] == "main"
    assert git_det.details["global_config_available"] is True


def test_docker_cli_vs_daemon_states(monkeypatch):
    import src.integrations.environment.docker_detector as docker_mod

    detector = DockerDetector()

    # 1. Missing Docker CLI
    monkeypatch.setattr(docker_mod, "find_executables", lambda cmds, fallback_paths=(): (None, [], False))
    assert detector.detect().health == "missing"

    # 2. Docker CLI installed, daemon stopped -> warning
    monkeypatch.setattr(
        docker_mod,
        "find_executables",
        lambda cmds, fallback_paths=(): (r"C:\Program Files\Docker\docker.exe", [(r"C:\Program Files\Docker\docker.exe", "PATH", True)], True),
    )
    monkeypatch.setattr(
        docker_mod,
        "run_safe_command",
        lambda args, timeout=4.0: (
            CommandResult(ok=True, returncode=0, stdout="Docker version 27.3.1, build abc", stderr="")
            if args[1] == "--version"
            else CommandResult(ok=False, returncode=1, stdout="", stderr="Cannot connect to the Docker daemon")
        ),
    )
    stopped = detector.detect()
    assert stopped.installed is True
    assert stopped.health == "warning"
    assert stopped.details["daemon_running"] is False

    # 3. Docker CLI + Daemon running -> available
    monkeypatch.setattr(
        docker_mod,
        "run_safe_command",
        lambda args, timeout=4.0: (
            CommandResult(ok=True, returncode=0, stdout="Docker version 27.3.1, build abc", stderr="")
            if args[1] == "--version"
            else CommandResult(ok=True, returncode=0, stdout="27.3.1", stderr="")
        ),
    )
    running = detector.detect()
    assert running.installed is True
    assert running.health == "available"
    assert running.details["daemon_running"] is True


def test_environment_api_endpoints(client, monkeypatch):
    registry = DetectorRegistry()
    registry.register(
        GenericToolDetector(
            tool_id="python",
            display_name="Python",
            category="language",
            commands=["python"],
        )
    )
    registry.register(
        GenericToolDetector(
            tool_id="node",
            display_name="Node.js",
            category="language",
            commands=["node"],
        )
    )
    registry.register(
        GenericToolDetector(
            tool_id="docker",
            display_name="Docker",
            category="container",
            commands=["docker"],
        )
    )

    test_service = EnvironmentService(registry=registry, cache_ttl_seconds=30)
    monkeypatch.setattr(
        test_service.registry,
        "run_all",
        lambda: [
            ToolDetection(
                tool_id="python",
                display_name="Python",
                category="language",
                installed=True,
                version="3.13.13",
                executable_path=r"C:\Python313\python.exe",
                in_path=True,
                health="available",
                diagnostic_message="Python 3.13.13 is available.",
            ),
            ToolDetection(
                tool_id="docker",
                display_name="Docker",
                category="container",
                installed=True,
                version="27.0.0",
                executable_path=r"C:\Docker\docker.exe",
                in_path=True,
                health="warning",
                diagnostic_message="Docker daemon stopped.",
            ),
        ],
    )
    monkeypatch.setattr(
        test_service.registry,
        "run_one",
        lambda tool_id: ToolDetection(
            tool_id=tool_id,
            display_name="Node.js" if tool_id == "node" else "Python",
            category="language",
            installed=True,
            version="26.3.1" if tool_id == "node" else "3.13.13",
            health="available",
            diagnostic_message="ok",
        ),
    )

    import src.routes.environment_routes as route_mod

    monkeypatch.setattr(route_mod, "environment_service", test_service)
    assert environment_service is not None

    scan_res = client.post("/api/v1/environment/scan")
    assert scan_res.status_code == 200
    body = scan_res.json()
    assert body["summary"]["total_tools"] == 2
    assert body["summary"]["available_count"] == 1
    assert body["summary"]["warning_count"] == 1

    # Second GET uses valid cache
    cached_res = client.get("/api/v1/environment")
    assert cached_res.status_code == 200
    assert cached_res.json()["summary"]["cached"] is True

    assert client.get("/api/v1/environment/summary").status_code == 200
    assert len(client.get("/api/v1/environment/tools", params={"health": "warning"}).json()) == 1
    assert client.get("/api/v1/environment/tools/python").status_code == 200
    assert client.get("/api/v1/environment/tools/nonexistent").status_code == 404
    assert len(client.get("/api/v1/environment/diagnostics").json()) == 1
    assert client.get("/api/v1/environment/system").status_code == 200
    assert client.get("/api/v1/environment/python/interpreters").status_code == 200
    assert client.get("/api/v1/environment/node/versions").status_code == 200
