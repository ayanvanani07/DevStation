"""Docker network listing, inspection, creation, and removal."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

from src.integrations.docker.base import (
    DockerIntegrationError,
    split_json_lines_or_array,
    validate_docker_identifier,
)
from src.integrations.docker.client import DockerCliClient, docker_client

_SUBNET_RE = re.compile(r"^[0-9a-fA-F.:]+/[0-9]{1,3}$")


def list_networks(client: DockerCliClient = docker_client) -> List[Dict[str, Any]]:
    raw = client.run_checked(["network", "ls", "--no-trunc", "--format", "json"], timeout=10.0)
    rows = split_json_lines_or_array(raw)
    return [
        {
            "id": str(item.get("ID") or ""),
            "short_id": str(item.get("ID") or "")[:12],
            "name": str(item.get("Name") or ""),
            "driver": str(item.get("Driver") or ""),
            "scope": str(item.get("Scope") or ""),
        }
        for item in rows
    ]


def inspect_network(network_id: str, client: DockerCliClient = docker_client) -> Dict[str, Any]:
    nid = validate_docker_identifier(network_id, "network")
    raw = client.run_checked(["network", "inspect", nid], timeout=10.0)
    parsed = json.loads(raw.strip() or "[]")
    if not isinstance(parsed, list) or not parsed:
        raise DockerIntegrationError(f"Docker network '{nid}' not found.", status_code=404)
    net = parsed[0]

    ipam = net.get("IPAM") or {}
    ipam_configs = []
    for cfg in ipam.get("Config") or []:
        if isinstance(cfg, dict):
            ipam_configs.append(
                {
                    "subnet": cfg.get("Subnet"),
                    "gateway": cfg.get("Gateway"),
                    "ip_range": cfg.get("IPRange"),
                }
            )

    connected = []
    for cid, cdata in (net.get("Containers") or {}).items():
        if isinstance(cdata, dict):
            connected.append(
                {
                    "id": str(cid)[:12],
                    "name": cdata.get("Name"),
                    "ipv4_address": cdata.get("IPv4Address"),
                    "ipv6_address": cdata.get("IPv6Address"),
                }
            )

    return {
        "id": str(net.get("Id") or nid),
        "short_id": str(net.get("Id") or nid)[:12],
        "name": str(net.get("Name") or nid),
        "driver": str(net.get("Driver") or ""),
        "scope": str(net.get("Scope") or ""),
        "internal": bool(net.get("Internal")),
        "created_at": net.get("Created"),
        "ipam": ipam_configs,
        "connected_containers": connected,
    }


def create_network(
    name: str,
    *,
    driver: str = "bridge",
    subnet: Optional[str] = None,
    client: DockerCliClient = docker_client,
) -> Dict[str, Any]:
    nname = validate_docker_identifier(name, "network")
    ndrv = validate_docker_identifier(driver or "bridge", "driver")
    args = ["network", "create", "--driver", ndrv]
    if subnet and subnet.strip():
        s = subnet.strip()
        if not _SUBNET_RE.match(s):
            raise DockerIntegrationError("Invalid CIDR subnet format (expected e.g. 172.28.0.0/16).")
        args.extend(["--subnet", s])
    args.append(nname)
    client.run_checked(args, timeout=10.0)
    return inspect_network(nname, client=client)


def remove_network(network_id: str, client: DockerCliClient = docker_client) -> Dict[str, Any]:
    nid = validate_docker_identifier(network_id, "network")
    client.run_checked(["network", "rm", nid], timeout=20.0)
    return {"removed": True, "network_id": nid}
