"""Focused local-only server utility endpoints (YAML via PyYAML, regex, cryptographic hashes, JWT decode)."""

from __future__ import annotations

import base64
import hashlib
import json
import re
from typing import Any, Dict, List

import yaml
from fastapi import APIRouter, HTTPException

from src.schema.documentation_schema import (
    HashRequest,
    JwtDecodeRequest,
    RegexTestRequest,
    YamlConvertRequest,
)

router = APIRouter(prefix="/utilities", tags=["Developer Utilities"])


@router.post("/yaml")
def yaml_utility(payload: YamlConvertRequest) -> Dict[str, Any]:
    """Validate, format, or convert between YAML and JSON cleanly using PyYAML."""
    mode = payload.mode.lower().strip()
    text = payload.content
    if not text.strip():
        raise HTTPException(status_code=400, detail="Input content cannot be empty.")

    if mode == "json_to_yaml":
        try:
            obj = json.loads(text)
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=400, detail=f"Invalid JSON input: {exc}") from exc
        return {
            "valid": True,
            "mode": mode,
            "output": yaml.safe_dump(obj, sort_keys=False, allow_unicode=True),
        }

    try:
        obj = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid YAML input: {exc}") from exc

    if mode == "yaml_to_json":
        return {"valid": True, "mode": mode, "output": json.dumps(obj, indent=2, default=str)}
    if mode == "validate":
        return {"valid": True, "mode": mode, "output": "Valid YAML document."}
    return {
        "valid": True,
        "mode": "format",
        "output": yaml.safe_dump(obj, sort_keys=False, allow_unicode=True),
    }


@router.post("/hash")
def hash_utility(payload: HashRequest) -> Dict[str, str]:
    """Compute local cryptographic digest without sending text to external services."""
    algo = payload.algorithm.lower().strip()
    supported = {
        "md5": hashlib.md5,
        "sha1": hashlib.sha1,
        "sha256": hashlib.sha256,
        "sha512": hashlib.sha512,
    }
    if algo not in supported:
        raise HTTPException(status_code=400, detail=f"Unsupported hash algorithm '{algo}'.")
    digest = supported[algo](payload.text.encode("utf-8")).hexdigest()
    return {"algorithm": algo, "digest": digest}


@router.post("/regex")
def regex_utility(payload: RegexTestRequest) -> Dict[str, Any]:
    """Evaluate a regular expression pattern safely against supplied test text."""
    flag_val = 0
    if "i" in payload.flags:
        flag_val |= re.IGNORECASE
    if "m" in payload.flags:
        flag_val |= re.MULTILINE
    if "s" in payload.flags:
        flag_val |= re.DOTALL

    try:
        compiled = re.compile(payload.pattern, flag_val)
    except re.error as exc:
        raise HTTPException(status_code=400, detail=f"Invalid regular expression: {exc}") from exc

    matches: List[Dict[str, Any]] = []
    for idx, m in enumerate(compiled.finditer(payload.text)):
        if idx >= 200:
            break
        matches.append(
            {
                "match": m.group(0),
                "start": m.start(),
                "end": m.end(),
                "groups": list(m.groups()),
            }
        )
    return {"valid": True, "count": len(matches), "matches": matches}


def _b64url_decode_json(segment: str, label: str) -> Dict[str, Any]:
    padded = segment + "=" * (-len(segment) % 4)
    try:
        raw = base64.urlsafe_b64decode(padded.encode("ascii"))
        obj = json.loads(raw.decode("utf-8"))
        if not isinstance(obj, dict):
            raise ValueError("Decoded segment is not a JSON object.")
        return obj
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid JWT {label} segment: {exc}") from exc


@router.post("/jwt/decode")
def jwt_decode_utility(payload: JwtDecodeRequest) -> Dict[str, Any]:
    """Decode JWT header and payload structure ONLY (explicitly does NOT verify signature authenticity)."""
    parts = (payload.token or "").strip().split(".")
    if len(parts) != 3 or not parts[0] or not parts[1]:
        raise HTTPException(
            status_code=400,
            detail="Invalid JWT structure: expected three dot-separated segments (header.payload.signature).",
        )
    header = _b64url_decode_json(parts[0], "header")
    claims = _b64url_decode_json(parts[1], "payload")
    return {
        "header": header,
        "payload": claims,
        "signature_present": bool(parts[2]),
        "signature_verified": False,
        "security_notice": "Structure decoded locally only. Cryptographic signature has NOT been verified and authenticity is NOT guaranteed.",
    }
