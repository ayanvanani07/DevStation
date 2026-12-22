"""Docker Compose file discovery, read-only config inspection, lifecycle actions, and logs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.integrations.docker.base import (
    DockerIntegrationError,
    split_json_lines_or_array,
    validate_docker_identifier,
)
from src.integrations.docker.client import DockerCliClient, docker_client

COMPOSE_FILENAMES = (
    "compose.yaml",
    "compose.yml",
    "docker-compose.yaml",
    "docker-compose.yml",
)


def find_compose_file(project_dir: Path) -> Optional[Path]:
    """Locate a standard Compose filename inside an approved DevStation project root (read-only)."""
    for fname in COMPOSE_FILENAMES:
        candidate = project_dir / fname
        if candidate.is_file():
            return candidate
    return None


def inspect_compose_project(
    project_dir: Path,
    compose_file: Path,
    client: DockerCliClient = docker_client,
) -> Dict[str, Any]:
    """Inspect validated Compose configuration and service status without executing anything."""
    cfg_raw = client.run_checked(
        ["compose", "-f", str(compose_file), "config", "--format", "json"],
        cwd=project_dir,
        timeout=12.0,
    )
    cfg_data = json.loads(cfg_raw.strip() or "{}")
    services_map = cfg_data.get("services") if isinstance(cfg_data.get("services"), dict) else {}

    ps_rows: List[Dict[str, Any]] = []
    ps_res = client.run_raw(
        ["compose", "-f", str(compose_file), "ps", "--all", "--format", "json"],
        cwd=project_dir,
        timeout=10.0,
    )
    if ps_res.ok:
        ps_rows = split_json_lines_or_array(ps_res.stdout)

    ps_by_service = {str(r.get("Service") or ""): r for r in ps_rows}
    services: List[Dict[str, Any]] = []
    for svc_name, svc_def in services_map.items():
        if not isinstance(svc_def, dict):
            continue
        ps = ps_by_service.get(svc_name) or {}
        ports = []
        for p in svc_def.get("ports") or []:
            if isinstance(p, dict):
                ports.append(f"{p.get('published', '')}:{p.get('target', '')}")
            else:
                ports.append(str(p))

        services.append(
            {
                "name": svc_name,
                "image": svc_def.get("image") or ("(build)" if svc_def.get("build") else None),
                "ports": ports,
                "container_id": str(ps.get("ID") or "")[:12] or None,
                "container_name": ps.get("Name"),
                "state": str(ps.get("State") or "not_created").lower(),
                "status": ps.get("Status") or "Not created",
            }
        )

    return {
        "compose_name": cfg_data.get("name") or project_dir.name,
        "compose_file": str(compose_file),
        "project_dir": str(project_dir),
        "services": services,
        "volumes": list((cfg_data.get("volumes") or {}).keys()),
        "networks": list((cfg_data.get("networks") or {}).keys()),
    }


def run_compose_operation(
    project_dir: Path,
    compose_file: Path,
    operation: str,
    *,
    build: bool = False,
    remove_volumes: bool = False,
    client: DockerCliClient = docker_client,
) -> Dict[str, Any]:
    """Run an allowlisted `docker compose` operation using safe argument lists."""
    allowed = {"up", "down", "start", "stop", "restart", "pull", "build"}
    if operation not in allowed:
        raise DockerIntegrationError(f"Unsupported Compose operation '{operation}'.")

    # Validate compose configuration before any lifecycle execution
    client.run_checked(
        ["compose", "-f", str(compose_file), "config", "-q"],
        cwd=project_dir,
        timeout=10.0,
    )

    args = ["compose", "-f", str(compose_file)]
    if operation == "up":
        args.extend(["up", "-d"])
        if build:
            args.append("--build")
    elif operation == "down":
        args.append("down")
        if remove_volumes:
            args.append("--volumes")
    else:
        args.append(operation)

    res = client.run_raw(args, cwd=project_dir, timeout=120.0)
    if res.returncode != 0:
        from src.integrations.docker.base import classify_docker_cli_error

        raise classify_docker_cli_error(res.stderr or res.stdout, res.returncode)
    combined = "\n".join(part for part in (res.stdout, res.stderr) if part).strip()
    return {
        "success": True,
        "operation": operation,
        "compose_file": str(compose_file),
        "output": combined[-2000:],
    }


def get_compose_logs(
    project_dir: Path,
    compose_file: Path,
    *,
    service: Optional[str] = None,
    tail: int = 200,
    client: DockerCliClient = docker_client,
) -> List[str]:
    bounded = max(1, min(2000, int(tail)))
    args = ["compose", "-f", str(compose_file), "logs", "--no-color", "--tail", str(bounded)]
    if service and service.strip():
        args.append(validate_docker_identifier(service, "service"))

    res = client.run_raw(args, cwd=project_dir, timeout=12.0)
    if res.returncode != 0 and res.stderr:
        from src.integrations.docker.base import classify_docker_cli_error

        raise classify_docker_cli_error(res.stderr, res.returncode)
    combined = "\n".join(part for part in (res.stdout, res.stderr) if part)
    return combined.splitlines()[-bounded:]
