"""Docker image listing, layer inspection, pull, and removal."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from src.integrations.docker.base import (
    DockerIntegrationError,
    split_json_lines_or_array,
    validate_docker_identifier,
    validate_image_reference,
)
from src.integrations.docker.client import DockerCliClient, docker_client


def list_images(
    search: Optional[str] = None, client: DockerCliClient = docker_client
) -> List[Dict[str, Any]]:
    raw = client.run_checked(["images", "--no-trunc", "--format", "json"], timeout=10.0)
    rows = split_json_lines_or_array(raw)
    q = (search or "").strip().lower()
    out: List[Dict[str, Any]] = []
    for item in rows:
        repo = str(item.get("Repository") or "<none>")
        tag = str(item.get("Tag") or "<none>")
        img_id = str(item.get("ID") or "")
        if q and q not in f"{repo}:{tag} {img_id}".lower():
            continue
        out.append(
            {
                "id": img_id,
                "short_id": img_id.replace("sha256:", "")[:12],
                "repository": repo,
                "tag": tag,
                "size": str(item.get("Size") or ""),
                "created_since": item.get("CreatedSince"),
                "created_at": item.get("CreatedAt"),
            }
        )
    return out


def inspect_image(
    image_id: str, client: DockerCliClient = docker_client
) -> Dict[str, Any]:
    ref = validate_image_reference(image_id)
    raw = client.run_checked(["image", "inspect", ref], timeout=10.0)
    parsed = json.loads(raw.strip() or "[]")
    if not isinstance(parsed, list) or not parsed:
        raise DockerIntegrationError(f"Docker image '{ref}' not found.", status_code=404)
    img = parsed[0]

    layers: List[Dict[str, Any]] = []
    hist_res = client.run_raw(["history", "--no-trunc", "--format", "json", ref], timeout=8.0)
    if hist_res.ok:
        for h in split_json_lines_or_array(hist_res.stdout):
            layers.append(
                {
                    "id": str(h.get("ID") or ""),
                    "created_since": h.get("CreatedSince"),
                    "created_by": h.get("CreatedBy"),
                    "size": h.get("Size"),
                }
            )

    associated: List[Dict[str, Any]] = []
    ps_res = client.run_raw(
        ["ps", "--all", "--filter", f"ancestor={ref}", "--format", "json"],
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

    cfg = img.get("Config") or {}
    return {
        "id": str(img.get("Id") or ref),
        "short_id": str(img.get("Id") or ref).replace("sha256:", "")[:12],
        "repo_tags": img.get("RepoTags") or [],
        "repo_digests": img.get("RepoDigests") or [],
        "size_bytes": img.get("Size"),
        "created_at": img.get("Created"),
        "architecture": img.get("Architecture"),
        "os": img.get("Os"),
        "exposed_ports": list((cfg.get("ExposedPorts") or {}).keys()),
        "layers": layers,
        "associated_containers": associated,
    }


def pull_image(image_ref: str, client: DockerCliClient = docker_client) -> Dict[str, Any]:
    ref = validate_image_reference(image_ref)
    out = client.run_checked(["pull", ref], timeout=120.0)
    return {"pulled": True, "image": ref, "output": out.strip()[-1500:]}


def remove_image(
    image_id: str, *, force: bool = False, client: DockerCliClient = docker_client
) -> Dict[str, Any]:
    ref = validate_image_reference(image_id)
    args = ["rmi"]
    if force:
        args.append("--force")
    args.append(ref)
    out = client.run_checked(args, timeout=25.0)
    return {"removed": True, "image_id": ref, "output": out.strip()}
