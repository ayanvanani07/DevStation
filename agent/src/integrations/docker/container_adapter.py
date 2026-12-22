"""Docker container listing, inspection, lifecycle, logs, live stats, and in-container exec."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

from src.integrations.docker.base import (
    DockerIntegrationError,
    redact_docker_env_list,
    split_json_lines_or_array,
    validate_docker_identifier,
    validate_exec_shell,
)
from src.integrations.docker.client import DockerCliClient, docker_client


def list_containers(
    all_containers: bool = True, client: DockerCliClient = docker_client
) -> List[Dict[str, Any]]:
    args = ["ps", "--no-trunc", "--format", "json"]
    if all_containers:
        args.insert(1, "--all")
    raw = client.run_checked(args, timeout=10.0)
    rows = split_json_lines_or_array(raw)
    out: List[Dict[str, Any]] = []
    for item in rows:
        cid = str(item.get("ID") or "")
        names_raw = str(item.get("Names") or cid[:12])
        ports_raw = str(item.get("Ports") or "")
        out.append(
            {
                "id": cid,
                "short_id": cid[:12],
                "name": names_raw.lstrip("/"),
                "image": str(item.get("Image") or ""),
                "state": str(item.get("State") or "unknown").lower(),
                "status": str(item.get("Status") or ""),
                "created_at": item.get("CreatedAt"),
                "ports": [p.strip() for p in ports_raw.split(",") if p.strip()],
                "networks": [
                    n.strip()
                    for n in str(item.get("Networks") or "").split(",")
                    if n.strip()
                ],
                "command": item.get("Command"),
            }
        )
    return out


def inspect_container(
    container_id: str, client: DockerCliClient = docker_client
) -> Dict[str, Any]:
    cid = validate_docker_identifier(container_id, "container")
    raw = client.run_checked(["inspect", cid], timeout=10.0)
    parsed = json.loads(raw.strip() or "[]")
    if not isinstance(parsed, list) or not parsed:
        raise DockerIntegrationError(f"Container '{cid}' not found.", status_code=404)
    c = parsed[0]

    state_obj = c.get("State") or {}
    cfg_obj = c.get("Config") or {}
    host_cfg = c.get("HostConfig") or {}
    net_settings = c.get("NetworkSettings") or {}

    mounts = []
    for m in c.get("Mounts") or []:
        if isinstance(m, dict):
            mounts.append(
                {
                    "type": m.get("Type"),
                    "name": m.get("Name"),
                    "source": m.get("Source"),
                    "destination": m.get("Destination"),
                    "mode": m.get("Mode"),
                    "rw": m.get("RW"),
                }
            )

    ports: List[str] = []
    for c_port, bindings in (net_settings.get("Ports") or {}).items():
        if isinstance(bindings, list) and bindings:
            for b in bindings:
                host_ip = b.get("HostIp") or "0.0.0.0"
                host_port = b.get("HostPort") or ""
                ports.append(f"{host_ip}:{host_port}->{c_port}")
        else:
            ports.append(str(c_port))

    networks = {}
    for net_name, net_data in (net_settings.get("Networks") or {}).items():
        if isinstance(net_data, dict):
            networks[net_name] = {
                "network_id": net_data.get("NetworkID"),
                "ip_address": net_data.get("IPAddress"),
                "gateway": net_data.get("Gateway"),
                "mac_address": net_data.get("MacAddress"),
            }

    return {
        "id": str(c.get("Id") or cid),
        "short_id": str(c.get("Id") or cid)[:12],
        "name": str(c.get("Name") or cid).lstrip("/"),
        "image": str(cfg_obj.get("Image") or c.get("Image") or ""),
        "state": str(state_obj.get("Status") or "unknown").lower(),
        "running": bool(state_obj.get("Running")),
        "paused": bool(state_obj.get("Paused")),
        "exit_code": state_obj.get("ExitCode"),
        "restart_count": c.get("RestartCount", 0),
        "created_at": c.get("Created"),
        "started_at": state_obj.get("StartedAt"),
        "finished_at": state_obj.get("FinishedAt"),
        "ports": ports,
        "mounts": mounts,
        "networks": networks,
        "env": redact_docker_env_list(cfg_obj.get("Env")),
        "restart_policy": (host_cfg.get("RestartPolicy") or {}).get("Name"),
    }


def container_lifecycle_action(
    container_id: str,
    action: str,
    *,
    force: bool = False,
    client: DockerCliClient = docker_client,
) -> Dict[str, Any]:
    cid = validate_docker_identifier(container_id, "container")
    allowed = {"start", "stop", "restart", "pause", "unpause", "rm"}
    if action not in allowed:
        raise DockerIntegrationError(f"Unsupported container action '{action}'.")

    args = [action]
    if action == "rm" and force:
        args.append("--force")
    args.append(cid)

    client.run_checked(args, timeout=25.0)
    return {"success": True, "container_id": cid, "action": action}


def get_container_logs(
    container_id: str,
    *,
    tail: int = 200,
    since: Optional[str] = None,
    client: DockerCliClient = docker_client,
) -> List[str]:
    cid = validate_docker_identifier(container_id, "container")
    bounded_tail = max(1, min(2000, int(tail)))
    args = ["logs", "--timestamps", "--tail", str(bounded_tail)]
    if since and re.match(r"^[0-9A-Za-z:T.+_-]+$", since.strip()):
        args.extend(["--since", since.strip()])
    args.append(cid)

    res = client.run_raw(args, timeout=12.0)
    if res.returncode != 0 and res.stderr:
        from src.integrations.docker.base import classify_docker_cli_error

        raise classify_docker_cli_error(res.stderr, res.returncode)
    combined = "\n".join(part for part in (res.stdout, res.stderr) if part)
    return combined.splitlines()[-bounded_tail:]


def get_container_stats(
    container_id: str, client: DockerCliClient = docker_client
) -> Dict[str, Any]:
    cid = validate_docker_identifier(container_id, "container")
    raw = client.run_checked(
        ["stats", "--no-stream", "--format", "{{json .}}", cid],
        timeout=10.0,
    )
    rows = split_json_lines_or_array(raw)
    if not rows:
        return {
            "container_id": cid,
            "available": False,
            "cpu_percent": None,
            "mem_usage": None,
            "mem_percent": None,
            "net_io": None,
            "block_io": None,
            "pids": None,
        }
    row = rows[0]
    return {
        "container_id": cid,
        "available": True,
        "name": row.get("Name"),
        "cpu_percent": row.get("CPUPerc"),
        "mem_usage": row.get("MemUsage"),
        "mem_percent": row.get("MemPerc"),
        "net_io": row.get("NetIO"),
        "block_io": row.get("BlockIO"),
        "pids": row.get("PIDs"),
    }


def exec_in_container(
    container_id: str,
    *,
    command: str,
    shell: str = "/bin/sh",
    workdir: Optional[str] = None,
    timeout: float = 20.0,
    client: DockerCliClient = docker_client,
) -> Dict[str, Any]:
    cid = validate_docker_identifier(container_id, "container")
    chosen_shell = validate_exec_shell(shell)
    cmd_text = (command or "").strip()
    if not cmd_text or "\x00" in cmd_text:
        raise DockerIntegrationError("Container command cannot be empty or contain null bytes.")

    # Verify container is actually running before invoking exec
    detail = inspect_container(cid, client=client)
    if not detail.get("running"):
        raise DockerIntegrationError(
            f"Container '{detail['name']}' is not running (state={detail['state']}). Start it before executing commands.",
            status_code=400,
        )

    args = ["exec"]
    if workdir and workdir.strip():
        if "\x00" in workdir or workdir.strip().startswith("-"):
            raise DockerIntegrationError("Invalid container working directory.")
        args.extend(["--workdir", workdir.strip()])
    args.extend([cid, chosen_shell, "-c", cmd_text])

    res = client.run_raw(args, timeout=max(1.0, min(60.0, timeout)))
    return {
        "container_id": cid,
        "shell": chosen_shell,
        "command": cmd_text,
        "exit_code": res.returncode,
        "stdout": res.stdout,
        "stderr": res.stderr,
        "executed_inside_container": True,
    }
