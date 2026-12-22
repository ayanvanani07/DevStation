"""OpenAPI 3.x document validator, endpoint inspector, and Phase 6 prefill adapter."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

import yaml
from fastapi import HTTPException

_HTTP_METHODS = ("get", "post", "put", "patch", "delete", "head", "options")


def parse_openapi_text(raw_text: str) -> Dict[str, Any]:
    """Parse JSON or YAML OpenAPI text cleanly without executing anything."""
    cleaned = (raw_text or "").strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail="OpenAPI document content cannot be empty.")
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        try:
            parsed = yaml.safe_load(cleaned)
        except yaml.YAMLError as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Document is neither valid JSON nor valid YAML: {exc}",
            ) from exc

    if not isinstance(parsed, dict):
        raise HTTPException(status_code=400, detail="OpenAPI root document must be an object.")
    return parsed


def inspect_openapi_spec(raw_text: str, source_name: str = "openapi") -> Dict[str, Any]:
    """Validate an OpenAPI 3.x document and extract endpoints, schemas, auth, and unsupported notes."""
    data = parse_openapi_text(raw_text)
    version = str(data.get("openapi") or "")
    errors: List[str] = []
    unsupported: List[str] = []

    if not version.startswith("3."):
        if "swagger" in data:
            errors.append(f"Swagger {data.get('swagger')} detected; only OpenAPI 3.x is supported.")
        else:
            errors.append("Missing or unsupported 'openapi' version field (expected 3.x).")

    info = data.get("info") if isinstance(data.get("info"), dict) else {}
    if not info.get("title"):
        errors.append("Missing required OpenAPI 'info.title' field.")
    paths = data.get("paths")
    if paths is None or not isinstance(paths, dict):
        errors.append("Missing or invalid 'paths' object.")
        paths = {}

    if data.get("webhooks"):
        unsupported.append("OpenAPI 3.1 webhooks are listed in spec metadata only and not executed.")

    servers = [
        str(s.get("url") or "")
        for s in (data.get("servers") or [])
        if isinstance(s, dict) and s.get("url")
    ]
    base_url = servers[0] if servers else "{{base_url}}"

    components = data.get("components") if isinstance(data.get("components"), dict) else {}
    security_schemes = components.get("securitySchemes") if isinstance(components.get("securitySchemes"), dict) else {}
    schemas = components.get("schemas") if isinstance(components.get("schemas"), dict) else {}

    def _resolve_ref(node: Any, depth: int = 0) -> Any:
        if depth > 4 or not isinstance(node, dict):
            return node
        ref = node.get("$ref")
        if isinstance(ref, str):
            if ref.startswith("#/components/schemas/"):
                key = ref.split("#/components/schemas/", 1)[1]
                target = schemas.get(key)
                if isinstance(target, dict):
                    return _resolve_ref(target, depth + 1)
            elif not ref.startswith("#/"):
                unsupported.append(f"External $ref '{ref}' is not fetched automatically for security.")
        return node

    endpoints: List[Dict[str, Any]] = []
    tags_set: set[str] = set()
    global_security = data.get("security") or []

    for path_str, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        path_params = path_item.get("parameters") if isinstance(path_item.get("parameters"), list) else []
        for method in _HTTP_METHODS:
            op = path_item.get(method)
            if not isinstance(op, dict):
                continue
            op_tags = [str(t) for t in (op.get("tags") or ["untagged"])]
            tags_set.update(op_tags)

            raw_params = [*path_params, *(op.get("parameters") or [])]
            parsed_params: List[Dict[str, Any]] = []
            query_items: List[Dict[str, Any]] = []
            header_items: List[Dict[str, Any]] = []

            for p in raw_params:
                if not isinstance(p, dict):
                    continue
                p_schema = _resolve_ref(p.get("schema") or {})
                entry = {
                    "name": str(p.get("name") or ""),
                    "location": str(p.get("in") or "query"),
                    "required": bool(p.get("required", False)),
                    "description": str(p.get("description") or ""),
                    "schema_type": str((p_schema or {}).get("type") or "string"),
                }
                parsed_params.append(entry)
                if entry["location"] == "query":
                    query_items.append({"key": entry["name"], "value": "", "enabled": entry["required"]})
                elif entry["location"] == "header":
                    header_items.append({"key": entry["name"], "value": "", "enabled": entry["required"]})

            req_body_summary: Optional[Dict[str, Any]] = None
            workbench_body = {"type": "none", "text": "", "form_fields": [], "multipart_fields": []}
            rb = op.get("requestBody")
            if isinstance(rb, dict):
                content = rb.get("content") if isinstance(rb.get("content"), dict) else {}
                json_ct = content.get("application/json")
                if isinstance(json_ct, dict):
                    body_schema = _resolve_ref(json_ct.get("schema") or {})
                    if isinstance(body_schema, dict) and any(k in body_schema for k in ("oneOf", "anyOf", "allOf")):
                        unsupported.append(f"{method.upper()} {path_str}: schema uses polymorphic composition (oneOf/anyOf/allOf).")
                    props = (body_schema or {}).get("properties") if isinstance(body_schema, dict) else {}
                    sample_obj = {}
                    if isinstance(props, dict):
                        for k, v in props.items():
                            vtype = v.get("type") if isinstance(v, dict) else "string"
                            sample_obj[k] = "" if vtype == "string" else (0 if vtype in ("integer", "number") else (False if vtype == "boolean" else None))
                    req_body_summary = {
                        "required": bool(rb.get("required", False)),
                        "content_types": list(content.keys()),
                        "schema": body_schema,
                    }
                    workbench_body = {
                        "type": "json",
                        "text": json.dumps(sample_obj, indent=2) if sample_obj else "{}",
                        "form_fields": [],
                        "multipart_fields": [],
                    }
                else:
                    req_body_summary = {
                        "required": bool(rb.get("required", False)),
                        "content_types": list(content.keys()),
                        "schema": None,
                    }

            responses_summary: List[Dict[str, Any]] = []
            for code, resp in (op.get("responses") or {}).items():
                if not isinstance(resp, dict):
                    continue
                rc = resp.get("content") if isinstance(resp.get("content"), dict) else {}
                r_schema = None
                if "application/json" in rc and isinstance(rc["application/json"], dict):
                    r_schema = _resolve_ref(rc["application/json"].get("schema"))
                responses_summary.append(
                    {
                        "status_code": str(code),
                        "description": str(resp.get("description") or ""),
                        "content_types": list(rc.keys()),
                        "schema": r_schema,
                    }
                )

            op_security = op.get("security") if op.get("security") is not None else global_security
            auth_names: List[str] = []
            for sec_req in op_security:
                if isinstance(sec_req, dict):
                    auth_names.extend(sec_req.keys())

            full_url = f"{base_url.rstrip('/')}{path_str}" if base_url != "{{base_url}}" else f"{{{{base_url}}}}{path_str}"
            endpoints.append(
                {
                    "id": f"{method.upper()}:{path_str}",
                    "method": method.upper(),
                    "path": path_str,
                    "summary": str(op.get("summary") or op.get("operationId") or f"{method.upper()} {path_str}"),
                    "description": str(op.get("description") or ""),
                    "tags": op_tags,
                    "parameters": parsed_params,
                    "request_body": req_body_summary,
                    "responses": responses_summary,
                    "security": sorted(set(auth_names)),
                    "workbench_prefill": {
                        "name": str(op.get("summary") or f"{method.upper()} {path_str}")[:120],
                        "method": method.upper(),
                        "url": full_url,
                        "configuration": {
                            "headers": header_items,
                            "query_params": query_items,
                            "body": workbench_body,
                            "auth": {"type": "none"},
                        },
                    },
                }
            )

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "unsupported_features": sorted(set(unsupported)),
        "source_name": source_name,
        "openapi_version": version,
        "title": str(info.get("title") or source_name),
        "api_version": str(info.get("version") or ""),
        "description": str(info.get("description") or ""),
        "servers": servers,
        "tags": sorted(tags_set),
        "security_schemes": list(security_schemes.keys()),
        "endpoint_count": len(endpoints),
        "endpoints": endpoints,
    }
