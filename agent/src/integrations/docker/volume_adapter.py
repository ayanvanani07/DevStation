"""Docker volume listing, inspection, creation, and confirmation-guarded removal."""

from __future__ import annotations

import json
from typing import Any, Dict, List

from src.integrations.docker.base import (
    DockerIntegrationError,
    split_json_lines_or_array,
    validate_docker_identifier,
)
from src.integrations.docker.client import DockerCliClient, docker_client


def list_volumes(client: DockerCliClient = docker_client) -> List[Dict[str, Any]]:
    raw = client.run_checked(["volume", "ls", "--format", "json"], timeout=10.0)
    rows = split_json_lines_or_array(raw)
    return [
        {
            "name": str(item.get("Name") or ""),
            "driver": str(item.get("Driver") or "local"),
            "mountpoint": item.get("Mountpoint"),
            "scope": item.get("Scope"),
        }
        for item in rows
    ]


def inspect_volume(volume_name: str, client: DockerCliClient = docker_client) -> Dict[str, Any]:
    vname = validate_docker_identifier(volume_name, "volume")
    raw = client.run_checked(["volume", "inspect", vname], timeout=10.0)
    parsed = json.loads(raw.strip() or "[]")
    if not isinstance(parsed, list) or not parsed:
        raise DockerIntegrationError(f"Docker volume '{vname}' not found.", status_code=404)
    v = parsed[0]

    associated: List[Dict[str, Any]] = []
    ps_res = client.run_raw(
        ["ps", "--all", "--filter", f"volume={vname}", "--format", "json"],
        timeout=8.0,
    )
    if ps_res.ok:
        for c in split_json_lines_or_array(ps_res.stdout):
            associated.append(
                {
                    "id": str(c.get("ID") or "")[:12],
                    "name": str(c.get("Names") or "").lstrip("/"),
                    "state": str(c.get("State") or "").lower(),
                }
            )

    return {
        "name": str(v.get("Name") or vname),
        "driver": str(v.get("Driver") or "local"),
        "mountpoint": v.get("Mountpoint"),
        "scope": v.get("Scope"),
        "created_at": v.get("CreatedAt"),
        "labels": v.get("Labels") or {},
        "options": v.get("Options") or {},
        "associated_containers": associated,
    }


def create_volume(
    name: str, *, driver: str = "local", client: DockerCliClient = docker_client
) -> Dict[str, Any]:
    vname = validate_docker_identifier(name, "volume")
    vdrv = validate_docker_identifier(driver or "local", "driver")
    client.run_checked(["volume", "create", "--driver", vdrv, vname], timeout=10.0)
    return inspect_volume(vname, client=client)


def remove_volume(
    name: str, *, force: bool = False, client: DockerCliClient = docker_client
) -> Dict[str, Any]:
    vname = validate_docker_identifier(name, "volume")
    args = ["volume", "rm"]
    if force:
        args.append("--force")
    args.append(vname)
    client.run_checked(args, timeout=20.0)
    return {"removed": True, "volume_name": vname}
