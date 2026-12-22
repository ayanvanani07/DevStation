"""Docker environment detection, Engine info, and Docker context management."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List

from src.integrations.docker.base import (
    DockerIntegrationError,
    classify_docker_cli_error,
    split_json_lines_or_array,
    validate_docker_identifier,
)
from src.integrations.docker.client import DockerCliClient, docker_client, find_docker_executable

_VER_RE = re.compile(r"v?(\d+\.\d+\.\d+(?:-[A-Za-z0-9.]+)?)")


def get_docker_status(client: DockerCliClient = docker_client) -> Dict[str, Any]:
    """Detect CLI, Compose, daemon health, active context, and actionable guidance."""
    try:
        exe = client.resolve_executable()
    except DockerIntegrationError as exc:
        return {
            "cli_available": False,
            "cli_version": None,
            "executable_path": None,
            "compose_available": False,
            "compose_version": None,
            "daemon_running": False,
            "engine_status": "not_installed",
            "engine_version": None,
            "active_context": None,
            "operating_system": None,
            "storage_driver": None,
            "troubleshooting": (
                exc.message
                + " Install Docker Desktop for Windows or Docker Engine CLI and restart DevStation."
            ),
        }

    # Check CLI & Server via `docker version --format json`
    cli_ver = None
    server_ver = None
    active_context = None
    daemon_running = False
    engine_status = "unknown"
    troubleshooting = None

    ver_res = client.run_raw(["version", "--format", "{{json .}}"], timeout=6.0)
    if ver_res.stdout.strip().startswith("{"):
        try:
            payload = json.loads(ver_res.stdout.strip())
            client_obj = payload.get("Client") or {}
            server_obj = payload.get("Server") or {}
            cli_ver = client_obj.get("Version")
            active_context = client_obj.get("Context")
            if isinstance(server_obj, dict) and server_obj.get("Version"):
                server_ver = str(server_obj["Version"])
                daemon_running = True
                engine_status = "running"
        except ValueError:
            pass

    if not cli_ver:
        v_plain = client.run_raw(["--version"], timeout=4.0)
        m = _VER_RE.search(v_plain.stdout or v_plain.stderr)
        cli_ver = m.group(1) if m else None

    # Check Compose availability (`docker compose version`)
    comp_res = client.run_raw(["compose", "version"], timeout=4.0)
    compose_available = comp_res.ok
    compose_ver = None
    if compose_available:
        cm = _VER_RE.search(comp_res.stdout)
        compose_ver = cm.group(1) if cm else comp_res.stdout.strip()

    # Check daemon info when reachable, or classify exact daemon error
    operating_system = None
    storage_driver = None
    if daemon_running:
        info_res = client.run_raw(["info", "--format", "{{json .}}"], timeout=6.0)
        if info_res.ok and info_res.stdout.strip().startswith("{"):
            try:
                info = json.loads(info_res.stdout.strip())
                operating_system = info.get("OperatingSystem")
                storage_driver = info.get("Driver")
                server_ver = server_ver or info.get("ServerVersion")
            except ValueError:
                pass
    else:
        err_obj = classify_docker_cli_error(ver_res.stderr or ver_res.stdout, ver_res.returncode)
        if err_obj.permission_denied:
            engine_status = "permission_denied"
            troubleshooting = err_obj.message
        elif err_obj.daemon_unavailable:
            engine_status = "daemon_stopped"
            troubleshooting = (
                "Docker CLI is installed, but the Docker daemon is not running. "
                "Start Docker Desktop on Windows and wait until Engine initialization finishes."
            )
        else:
            engine_status = "connection_failed"
            troubleshooting = err_obj.message

    return {
        "cli_available": True,
        "cli_version": cli_ver,
        "executable_path": find_docker_executable() or exe,
        "compose_available": compose_available,
        "compose_version": compose_ver,
        "daemon_running": daemon_running,
        "engine_status": engine_status,
        "engine_version": server_ver,
        "active_context": active_context,
        "operating_system": operating_system,
        "storage_driver": storage_driver,
        "troubleshooting": troubleshooting,
    }


def get_docker_info(client: DockerCliClient = docker_client) -> Dict[str, Any]:
    """Return structured Engine info when daemon is running."""
    raw = client.run_checked(["info", "--format", "{{json .}}"], timeout=8.0)
    data = json.loads(raw.strip() or "{}")
    return {
        "server_version": data.get("ServerVersion"),
        "operating_system": data.get("OperatingSystem"),
        "os_type": data.get("OSType"),
        "architecture": data.get("Architecture"),
        "driver": data.get("Driver"),
        "cpus": data.get("NCPU"),
        "memory_total_bytes": data.get("MemTotal"),
        "containers": data.get("Containers"),
        "containers_running": data.get("ContainersRunning"),
        "containers_paused": data.get("ContainersPaused"),
        "containers_stopped": data.get("ContainersStopped"),
        "images": data.get("Images"),
        "docker_root_dir": data.get("DockerRootDir"),
    }


def list_docker_contexts(client: DockerCliClient = docker_client) -> List[Dict[str, Any]]:
    raw = client.run_checked(["context", "ls", "--format", "json"], timeout=6.0)
    rows = split_json_lines_or_array(raw)
    return [
        {
            "name": str(item.get("Name") or ""),
            "description": item.get("Description"),
            "docker_endpoint": item.get("DockerEndpoint"),
            "current": bool(item.get("Current")),
            "error": item.get("Error"),
        }
        for item in rows
    ]


def switch_docker_context(name: str, client: DockerCliClient = docker_client) -> Dict[str, Any]:
    ctx_name = validate_docker_identifier(name, "context")
    client.run_checked(["context", "use", ctx_name], timeout=8.0)
    return {"switched": True, "active_context": ctx_name}
