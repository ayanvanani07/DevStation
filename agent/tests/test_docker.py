"""Tests for Phase 9 Docker & DevOps detection, containers, images, volumes, networks, Compose, and security."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.integrations.docker.base import (
    DockerIntegrationError,
    redact_docker_env_list,
    validate_docker_identifier,
    validate_exec_shell,
    validate_image_reference,
)
from src.integrations.docker.client import DockerCmdResult, set_docker_command_runner


@pytest.fixture(autouse=True)
def reset_docker_runner():
    yield
    set_docker_command_runner(None)


def test_real_system_docker_status_diagnostic(client):
    """Non-destructive check against real host environment (`docker --version` / `docker version`)."""
    res = client.get("/api/v1/docker/status")
    assert res.status_code == 200
    body = res.json()
    assert body["engine_status"] in {
        "running",
        "daemon_stopped",
        "permission_denied",
        "not_installed",
        "connection_failed",
    }
    if body["cli_available"]:
        assert body["cli_version"]


def test_identifier_validation_timeout_and_env_redaction():
    with pytest.raises(DockerIntegrationError):
        validate_docker_identifier("--privileged")
    with pytest.raises(DockerIntegrationError):
        validate_docker_identifier("../escape")
    with pytest.raises(DockerIntegrationError):
        validate_image_reference("-f")
    with pytest.raises(DockerIntegrationError):
        validate_exec_shell("python3")

    assert validate_docker_identifier("dev_postgres-1") == "dev_postgres-1"
    assert validate_image_reference("postgres:16-alpine") == "postgres:16-alpine"

    redacted = redact_docker_env_list(["APP_ENV=dev", "POSTGRES_PASSWORD=supersecret", "API_TOKEN=tok_99"])
    env_map = {e["key"]: e for e in redacted}
    assert env_map["APP_ENV"]["value"] == "dev"
    assert env_map["POSTGRES_PASSWORD"]["value"] == "••••••••"
    assert env_map["API_TOKEN"]["value"] == "••••••••"

    set_docker_command_runner(
        lambda args, cwd, timeout: DockerCmdResult(124, "", "", timed_out=True, error="Command timed out")
    )
    with pytest.raises(DockerIntegrationError) as exc:
        from src.integrations.docker.client import docker_client

        docker_client.run_checked(["ps"])
    assert exc.value.status_code == 504


def test_daemon_stopped_and_context_switch_confirmation(client):
    def _runner(args, cwd, timeout):
        sub = args[1:]
        if sub[:2] == ["version", "--format"]:
            return DockerCmdResult(
                1,
                stdout='{"Client":{"Version":"29.6.1","Context":"desktop-linux"},"Server":null}',
                stderr="error during connect: open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified.",
            )
        if sub[:2] == ["--version"]:
            return DockerCmdResult(0, "Docker version 29.6.1", "")
        if sub[:2] == ["compose", "version"]:
            return DockerCmdResult(0, "Docker Compose version v2.33.0", "")
        if sub[:2] == ["context", "ls"]:
            return DockerCmdResult(
                0,
                stdout='{"Name":"default","DockerEndpoint":"npipe:////./pipe/docker_engine","Current":false}\n'
                '{"Name":"desktop-linux","DockerEndpoint":"npipe:////./pipe/dockerDesktopLinuxEngine","Current":true}',
                stderr="",
            )
        if sub[:2] == ["context", "use"]:
            return DockerCmdResult(0, stdout=sub[2], stderr="")
        return DockerCmdResult(1, "", "daemon stopped")

    set_docker_command_runner(_runner)

    st = client.get("/api/v1/docker/status").json()
    assert st["cli_available"] is True
    assert st["daemon_running"] is False
    assert st["engine_status"] == "daemon_stopped"
    assert st["compose_version"] == "2.33.0"

    ctx_list = client.get("/api/v1/docker/contexts").json()
    assert len(ctx_list) == 2

    # Switch context requires confirmation
    assert client.post("/api/v1/docker/contexts/switch", json={"context_name": "default", "confirm_switch": False}).status_code == 409
    assert client.post("/api/v1/docker/contexts/switch", json={"context_name": "default", "confirm_switch": True}).status_code == 200


def test_containers_images_volumes_networks_and_exec(client):
    container_state = {"running": True}

    def _runner(args, cwd, timeout):
        sub = args[1:]
        if sub[0] == "ps" and "--filter" not in sub:
            return DockerCmdResult(
                0,
                stdout=json.dumps(
                    {
                        "ID": "abc1234567890000",
                        "Names": "api_dev",
                        "Image": "python:3.13-slim",
                        "State": "running" if container_state["running"] else "exited",
                        "Status": "Up 2 minutes",
                        "Ports": "0.0.0.0:8000->8000/tcp",
                        "Networks": "dev_net",
                    }
                ),
                stderr="",
            )
        if sub[0] == "inspect":
            return DockerCmdResult(
                0,
                stdout=json.dumps(
                    [
                        {
                            "Id": "abc1234567890000",
                            "Name": "/api_dev",
                            "State": {
                                "Status": "running" if container_state["running"] else "exited",
                                "Running": container_state["running"],
                                "Paused": False,
                                "ExitCode": 0,
                            },
                            "Config": {
                                "Image": "python:3.13-slim",
                                "Env": ["SECRET_KEY=topsecret123", "PORT=8000"],
                            },
                            "HostConfig": {"RestartPolicy": {"Name": "unless-stopped"}},
                            "NetworkSettings": {"Ports": {"8000/tcp": [{"HostIp": "0.0.0.0", "HostPort": "8000"}]}, "Networks": {"dev_net": {"IPAddress": "172.18.0.2"}}},
                            "Mounts": [],
                            "RestartCount": 0,
                        }
                    ]
                ),
                stderr="",
            )
        if sub[0] in {"start", "stop", "restart", "pause", "unpause", "rm", "pull", "rmi"}:
            return DockerCmdResult(0, stdout="ok", stderr="")
        if sub[0] == "logs":
            return DockerCmdResult(0, stdout="2026-12-22T10:00:00Z Server ready\n", stderr="")
        if sub[0] == "stats":
            return DockerCmdResult(
                0,
                stdout=json.dumps({"Name": "api_dev", "CPUPerc": "1.25%", "MemUsage": "45MiB / 2GiB", "MemPerc": "2.20%", "NetIO": "1.2kB / 900B", "BlockIO": "0B / 0B", "PIDs": "4"}),
                stderr="",
            )
        if sub[0] == "exec":
            return DockerCmdResult(0, stdout="app.py\nrequirements.txt\n", stderr="")
        if sub[0] == "images":
            return DockerCmdResult(0, stdout=json.dumps({"Repository": "python", "Tag": "3.13-slim", "ID": "sha256:112233445566", "Size": "130MB", "CreatedSince": "2 weeks ago"}), stderr="")
        if sub[:2] == ["image", "inspect"]:
            return DockerCmdResult(0, stdout=json.dumps([{"Id": "sha256:112233445566", "RepoTags": ["python:3.13-slim"], "Size": 130000000, "Architecture": "amd64", "Os": "linux"}]), stderr="")
        if sub[0] == "history":
            return DockerCmdResult(0, stdout=json.dumps({"ID": "layer1", "CreatedBy": "CMD [\"python3\"]", "Size": "130MB"}), stderr="")
        if sub[0] == "ps" and "ancestor=sha256:112233445566" in sub:
            return DockerCmdResult(0, stdout=json.dumps({"ID": "abc1234567890000", "Names": "api_dev", "State": "running"}), stderr="")
        if sub[0] == "ps" and "volume=pgdata" in sub:
            return DockerCmdResult(0, stdout="", stderr="")
        if sub[:2] == ["volume", "ls"]:
            return DockerCmdResult(0, stdout=json.dumps({"Name": "pgdata", "Driver": "local", "Mountpoint": "/var/lib/docker/volumes/pgdata/_data"}), stderr="")
        if sub[:2] == ["volume", "inspect"]:
            return DockerCmdResult(0, stdout=json.dumps([{"Name": "pgdata", "Driver": "local", "Scope": "local", "Mountpoint": "/var/lib/docker/volumes/pgdata/_data"}]), stderr="")
        if sub[:2] in (["volume", "create"], ["volume", "rm"]):
            return DockerCmdResult(0, stdout="pgdata", stderr="")
        if sub[:2] == ["network", "ls"]:
            return DockerCmdResult(0, stdout=json.dumps({"ID": "net1234567890", "Name": "dev_net", "Driver": "bridge", "Scope": "local"}), stderr="")
        if sub[:2] == ["network", "inspect"]:
            return DockerCmdResult(0, stdout=json.dumps([{"Id": "net1234567890", "Name": "dev_net", "Driver": "bridge", "Scope": "local", "IPAM": {"Config": [{"Subnet": "172.18.0.0/16", "Gateway": "172.18.0.1"}]}, "Containers": {"abc123": {"Name": "api_dev", "IPv4Address": "172.18.0.2/16"}}}]), stderr="")
        if sub[:2] in (["network", "create"], ["network", "rm"]):
            return DockerCmdResult(0, stdout="net1234567890", stderr="")
        return DockerCmdResult(0, stdout="", stderr="")

    set_docker_command_runner(_runner)

    # Containers & redacted env
    assert len(client.get("/api/v1/docker/containers").json()) == 1
    det = client.get("/api/v1/docker/containers/abc1234567890000").json()
    assert "topsecret123" not in json.dumps(det)
    assert client.get("/api/v1/docker/containers/abc1234567890000/stats").json()["cpu_percent"] == "1.25%"
    assert "Server ready" in client.get("/api/v1/docker/containers/abc1234567890000/logs").json()["lines"][0]

    # Exec inside container
    exec_res = client.post(
        "/api/v1/docker/containers/abc1234567890000/exec",
        json={"command": "ls", "shell": "/bin/sh"},
    )
    assert exec_res.status_code == 200
    assert exec_res.json()["executed_inside_container"] is True

    # Running container remove requires confirmation AND force flag
    assert client.delete("/api/v1/docker/containers/abc1234567890000").status_code == 409
    assert client.delete("/api/v1/docker/containers/abc1234567890000?confirm_remove=true").status_code == 409
    assert client.delete("/api/v1/docker/containers/abc1234567890000?confirm_remove=true&force=true").status_code == 200

    # Images: referencing container blocks unforced removal
    assert client.delete("/api/v1/docker/images/sha256:112233445566?confirm_remove=true").status_code == 409
    assert client.delete("/api/v1/docker/images/sha256:112233445566?confirm_remove=true&force=true").status_code == 200
    assert client.post("/api/v1/docker/images/pull", json={"image": "alpine:3.20"}).status_code == 200

    # Volumes require confirm_permanent_data_loss
    assert len(client.get("/api/v1/docker/volumes").json()) == 1
    assert client.delete("/api/v1/docker/volumes/pgdata").status_code == 409
    assert client.delete("/api/v1/docker/volumes/pgdata?confirm_permanent_data_loss=true").status_code == 200

    # Networks check connected containers before removal
    assert len(client.get("/api/v1/docker/networks").json()) == 1
    assert client.delete("/api/v1/docker/networks/net1234567890?confirm_remove=true").status_code == 409


def test_compose_discovery_validation_and_actions(client, tmp_path: Path):
    proj_dir = tmp_path / "compose-app"
    proj_dir.mkdir()
    (proj_dir / "compose.yml").write_text("services:\n  web:\n    image: nginx:alpine\n", encoding="utf-8")

    # Register DevStation project (Phase 2 integration)
    proj_res = client.post(
        "/api/v1/projects",
        json={"name": "Compose App", "path": str(proj_dir)},
    )
    assert proj_res.status_code == 201
    proj_id = proj_res.json()["id"]

    executed_calls = []

    def _compose_runner(args, cwd, timeout):
        executed_calls.append((args, cwd))
        sub = args[1:]
        if "config" in sub and "--format" in sub:
            return DockerCmdResult(
                0,
                stdout=json.dumps({"name": "compose-app", "services": {"web": {"image": "nginx:alpine", "ports": [{"published": "8080", "target": "80"}]}}}),
                stderr="",
            )
        if "ps" in sub:
            return DockerCmdResult(0, stdout=json.dumps({"Service": "web", "ID": "cont99", "Name": "compose-app-web-1", "State": "running", "Status": "Up 5m"}), stderr="")
        if "logs" in sub:
            return DockerCmdResult(0, stdout="web-1 | GET / 200\n", stderr="")
        return DockerCmdResult(0, stdout="Started\n", stderr="")

    set_docker_command_runner(_compose_runner)

    # Discovery must never execute compose CLI
    disc = client.get("/api/v1/docker/compose/projects")
    assert disc.status_code == 200
    assert len(disc.json()) == 1
    assert executed_calls == []

    # Inspect compose
    insp = client.post("/api/v1/docker/compose/inspect", json={"project_id": proj_id})
    assert insp.status_code == 200
    assert insp.json()["services"][0]["name"] == "web"

    # Compose up/down require confirmation
    assert client.post("/api/v1/docker/compose/up", json={"project_id": proj_id, "confirm_action": False}).status_code == 409
    assert client.post("/api/v1/docker/compose/up", json={"project_id": proj_id, "confirm_action": True}).status_code == 200
    assert Path(executed_calls[-1][1]) == proj_dir.resolve()
