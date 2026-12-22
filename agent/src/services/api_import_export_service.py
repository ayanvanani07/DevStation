"""Postman Collection v2.1 and OpenAPI 3.x import/export service."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import yaml
from fastapi import HTTPException
from sqlalchemy.orm import Session, selectinload

from src.models.api_workbench import ApiCollection, ApiFolder, ApiSavedRequest
from src.schema.api_collection_schema import (
    ExportRequestPayload,
    ExportResponseSchema,
    ImportedRequestPreview,
    ImportRequestPayload,
    ImportResponseSchema,
)
from src.schema.api_environment_schema import ApiEnvironmentCreateRequest, EnvVariableInputSchema
from src.schema.api_request_schema import (
    KeyValueItemSchema,
    MultipartFieldSchema,
    RequestAuthInputSchema,
    RequestBodyConfigSchema,
    RequestConfigurationInputSchema,
)
from src.services.api_environment_service import create_environment
from src.services.api_request_service import _serialize_configuration_for_storage

_OPENAPI_PARAM_RE = re.compile(r"\{([A-Za-z0-9_.-]+)\}")


def _parse_document(raw_content: str) -> Dict[str, Any]:
    text = (raw_content or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Import content cannot be empty.")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        try:
            data = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Import content is neither valid JSON nor valid YAML: {exc}",
            ) from exc

    if not isinstance(data, dict):
        raise HTTPException(status_code=400, detail="Imported document must be a JSON/YAML object.")
    return data


def _detect_format(data: Dict[str, Any], requested: str) -> str:
    req = (requested or "auto").lower()
    if req in {"postman_v2_1", "openapi_3"}:
        return req
    if "openapi" in data and str(data.get("openapi", "")).startswith("3."):
        return "openapi_3"
    if isinstance(data.get("info"), dict) and isinstance(data.get("item"), list):
        return "postman_v2_1"
    raise HTTPException(
        status_code=400,
        detail="Unsupported document format. Provide a Postman Collection v2.1 or OpenAPI 3.x document.",
    )


def _postman_url_to_string(url_node: Any) -> Tuple[str, List[KeyValueItemSchema]]:
    if isinstance(url_node, str):
        return url_node, []
    if isinstance(url_node, dict):
        raw = str(url_node.get("raw") or "")
        params: List[KeyValueItemSchema] = []
        for q in url_node.get("query") or []:
            if isinstance(q, dict):
                params.append(
                    KeyValueItemSchema(
                        key=str(q.get("key") or ""),
                        value=str(q.get("value") or ""),
                        enabled=not bool(q.get("disabled", False)),
                    )
                )
        if raw:
            base = raw.split("?", 1)[0] if params else raw
            return base, params
        host = ".".join(url_node.get("host") or [])
        path = "/".join(url_node.get("path") or [])
        proto = url_node.get("protocol") or "https"
        return (f"{proto}://{host}/{path}".rstrip("/") if host else ""), params
    return "", []


def _postman_auth_to_schema(auth_node: Any, unsupported: List[str]) -> RequestAuthInputSchema:
    if not isinstance(auth_node, dict):
        return RequestAuthInputSchema(type="none")
    atype = str(auth_node.get("type") or "none").lower()
    if atype in {"noauth", "none"}:
        return RequestAuthInputSchema(type="none")

    def _kv_lookup(items: Any) -> Dict[str, str]:
        out: Dict[str, str] = {}
        if isinstance(items, list):
            for entry in items:
                if isinstance(entry, dict) and entry.get("key"):
                    out[str(entry["key"])] = str(entry.get("value") or "")
        return out

    if atype == "bearer":
        vals = _kv_lookup(auth_node.get("bearer"))
        return RequestAuthInputSchema(type="bearer", token=vals.get("token", ""))
    if atype == "basic":
        vals = _kv_lookup(auth_node.get("basic"))
        return RequestAuthInputSchema(
            type="basic",
            username=vals.get("username", ""),
            password=vals.get("password", ""),
        )
    if atype == "apikey":
        vals = _kv_lookup(auth_node.get("apikey"))
        return RequestAuthInputSchema(
            type="api_key",
            api_key_name=vals.get("key", "X-API-Key"),
            api_key_value=vals.get("value", ""),
            api_key_location="query" if vals.get("in") == "query" else "header",
        )

    msg = f"Unsupported Postman auth type '{atype}' (imported as no auth)."
    if msg not in unsupported:
        unsupported.append(msg)
    return RequestAuthInputSchema(type="none")


def _postman_body_to_schema(body_node: Any, unsupported: List[str]) -> RequestBodyConfigSchema:
    if not isinstance(body_node, dict):
        return RequestBodyConfigSchema(type="none")
    mode = str(body_node.get("mode") or "none").lower()
    if mode == "raw":
        raw_text = str(body_node.get("raw") or "")
        lang = ((body_node.get("options") or {}).get("raw") or {}).get("language", "")
        is_json = lang == "json" or raw_text.lstrip().startswith(("{", "["))
        return RequestBodyConfigSchema(type="json" if is_json else "raw", text=raw_text)
    if mode == "urlencoded":
        fields = [
            KeyValueItemSchema(
                key=str(f.get("key") or ""),
                value=str(f.get("value") or ""),
                enabled=not bool(f.get("disabled", False)),
            )
            for f in (body_node.get("urlencoded") or [])
            if isinstance(f, dict)
        ]
        return RequestBodyConfigSchema(type="form_urlencoded", form_fields=fields)
    if mode == "formdata":
        m_fields = [
            MultipartFieldSchema(
                key=str(f.get("key") or ""),
                value=str(f.get("value") or ""),
                field_type="file" if f.get("type") == "file" else "text",
                enabled=not bool(f.get("disabled", False)),
            )
            for f in (body_node.get("formdata") or [])
            if isinstance(f, dict)
        ]
        return RequestBodyConfigSchema(type="multipart", multipart_fields=m_fields)

    if mode != "none":
        msg = f"Unsupported Postman body mode '{mode}'."
        if msg not in unsupported:
            unsupported.append(msg)
    return RequestBodyConfigSchema(type="none")


def _parse_postman(data: Dict[str, Any]) -> Tuple[str, Optional[str], List[dict], List[str], List[str]]:
    info = data.get("info")
    items = data.get("item")
    if not isinstance(info, dict) or not isinstance(items, list):
        raise HTTPException(status_code=400, detail="Invalid Postman Collection v2.1 structure.")

    name = str(info.get("name") or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="Postman collection is missing info.name.")

    description = info.get("description") if isinstance(info.get("description"), str) else None
    unsupported: List[str] = []
    warnings: List[str] = []
    parsed_entries: List[dict] = []

    if data.get("event"):
        unsupported.append("Collection-level Postman scripts are ignored and never executed.")

    def _walk(nodes: List[Any], folder_name: Optional[str]) -> None:
        for node in nodes:
            if not isinstance(node, dict):
                continue
            if node.get("event"):
                msg = "Item-level Postman scripts are ignored and never executed."
                if msg not in unsupported:
                    unsupported.append(msg)
            if isinstance(node.get("item"), list):
                sub_name = str(node.get("name") or "Folder").strip()
                _walk(node["item"], sub_name)
                continue

            req = node.get("request")
            if not isinstance(req, dict):
                continue
            req_name = str(node.get("name") or "Imported Request").strip()
            method = str(req.get("method") or "GET").upper()
            url_str, query_params = _postman_url_to_string(req.get("url"))
            headers = [
                KeyValueItemSchema(
                    key=str(h.get("key") or ""),
                    value=str(h.get("value") or ""),
                    enabled=not bool(h.get("disabled", False)),
                )
                for h in (req.get("header") or [])
                if isinstance(h, dict)
            ]
            body = _postman_body_to_schema(req.get("body"), unsupported)
            auth = _postman_auth_to_schema(req.get("auth"), unsupported)
            parsed_entries.append(
                {
                    "name": req_name,
                    "method": method,
                    "url": url_str or "https://example.com",
                    "folder_name": folder_name,
                    "configuration": RequestConfigurationInputSchema(
                        headers=headers,
                        query_params=query_params,
                        body=body,
                        auth=auth,
                    ),
                }
            )

    _walk(items, None)
    if not parsed_entries:
        warnings.append("Collection contains no importable HTTP requests.")
    return name, description, parsed_entries, unsupported, warnings


def _parse_openapi(data: Dict[str, Any]) -> Tuple[str, Optional[str], Optional[str], List[dict], List[str], List[str]]:
    openapi_ver = str(data.get("openapi") or "")
    if not openapi_ver.startswith("3.") or not isinstance(data.get("paths"), dict):
        raise HTTPException(status_code=400, detail="Invalid OpenAPI 3.x document.")

    info = data.get("info") if isinstance(data.get("info"), dict) else {}
    title = str(info.get("title") or "Imported OpenAPI").strip()
    description = info.get("description") if isinstance(info.get("description"), str) else None

    servers = data.get("servers") or []
    base_url = None
    if isinstance(servers, list) and servers and isinstance(servers[0], dict):
        base_url = str(servers[0].get("url") or "").rstrip("/")

    unsupported: List[str] = []
    warnings: List[str] = []
    parsed_entries: List[dict] = []

    valid_methods = {"get", "post", "put", "patch", "delete", "head", "options"}
    for raw_path, path_item in data["paths"].items():
        if not isinstance(path_item, dict):
            continue
        templated_path = _OPENAPI_PARAM_RE.sub(r"{{\1}}", str(raw_path))
        full_url = f"{{{{base_url}}}}{templated_path}" if base_url else templated_path

        shared_params = path_item.get("parameters") or []
        for method_key, op in path_item.items():
            if method_key.lower() not in valid_methods or not isinstance(op, dict):
                continue
            tags = op.get("tags") or []
            folder_name = str(tags[0]) if tags else None
            op_name = str(op.get("summary") or op.get("operationId") or f"{method_key.upper()} {raw_path}").strip()

            headers: List[KeyValueItemSchema] = []
            query_params: List[KeyValueItemSchema] = []
            for p in [*shared_params, *(op.get("parameters") or [])]:
                if not isinstance(p, dict):
                    continue
                loc = p.get("in")
                p_name = str(p.get("name") or "")
                if loc == "query":
                    query_params.append(KeyValueItemSchema(key=p_name, value="", enabled=False))
                elif loc == "header":
                    headers.append(KeyValueItemSchema(key=p_name, value="", enabled=False))

            body = RequestBodyConfigSchema(type="none")
            req_body = op.get("requestBody")
            if isinstance(req_body, dict):
                content = req_body.get("content") or {}
                if "application/json" in content:
                    json_media = content["application/json"] or {}
                    example_val = json_media.get("example")
                    body = RequestBodyConfigSchema(
                        type="json",
                        text=json.dumps(example_val, indent=2) if example_val is not None else "{}",
                    )
                elif "application/x-www-form-urlencoded" in content:
                    body = RequestBodyConfigSchema(type="form_urlencoded")
                elif "multipart/form-data" in content:
                    body = RequestBodyConfigSchema(type="multipart")
                elif content:
                    unsupported.append(f"Unsupported requestBody media type in '{op_name}'.")

            parsed_entries.append(
                {
                    "name": op_name,
                    "method": method_key.upper(),
                    "url": full_url,
                    "folder_name": folder_name,
                    "configuration": RequestConfigurationInputSchema(
                        headers=headers,
                        query_params=query_params,
                        body=body,
                    ),
                }
            )

    if not parsed_entries:
        warnings.append("OpenAPI specification defines no supported operations.")
    return title, description, base_url, parsed_entries, unsupported, warnings


def import_collection(db: Session, payload: ImportRequestPayload) -> ImportResponseSchema:
    data = _parse_document(payload.content)
    fmt = _detect_format(data, payload.format)

    base_url: Optional[str] = None
    if fmt == "postman_v2_1":
        name, description, entries, unsupported, warnings = _parse_postman(data)
    else:
        name, description, base_url, entries, unsupported, warnings = _parse_openapi(data)

    final_name = (payload.collection_name_override or "").strip() or name
    folder_names = sorted({e["folder_name"] for e in entries if e.get("folder_name")})
    previews = [
        ImportedRequestPreview(
            name=e["name"],
            method=e["method"],
            url=e["url"],
            folder_name=e.get("folder_name"),
        )
        for e in entries[:100]
    ]

    if payload.preview_only:
        return ImportResponseSchema(
            detected_format=fmt,
            collection_name=final_name,
            description=description,
            folders_count=len(folder_names),
            requests_count=len(entries),
            preview_requests=previews,
            unsupported_features=unsupported,
            warnings=warnings,
            imported_collection_id=None,
        )

    col = ApiCollection(
        name=final_name,
        description=description,
        workspace_id=payload.workspace_id,
    )
    db.add(col)
    db.flush()

    folder_map: Dict[str, int] = {}
    for idx, fname in enumerate(folder_names):
        folder = ApiFolder(collection_id=col.id, name=fname, position=idx)
        db.add(folder)
        db.flush()
        folder_map[fname] = folder.id

    for idx, entry in enumerate(entries):
        cfg_dict = _serialize_configuration_for_storage(db, entry["configuration"])
        req_row = ApiSavedRequest(
            collection_id=col.id,
            folder_id=folder_map.get(entry.get("folder_name") or ""),
            name=entry["name"],
            method=entry["method"],
            url=entry["url"],
            position=idx,
            request_configuration=cfg_dict,
        )
        db.add(req_row)

    if base_url:
        try:
            create_environment(
                db,
                ApiEnvironmentCreateRequest(
                    name=f"{final_name} Env",
                    description="Imported OpenAPI server base_url",
                    scope="collection",
                    collection_id=col.id,
                    variables=[EnvVariableInputSchema(key="base_url", value=base_url)],
                ),
            )
        except HTTPException:
            # Collection env name collision is non-fatal on repeated imports.
            pass

    db.commit()
    return ImportResponseSchema(
        detected_format=fmt,
        collection_name=final_name,
        description=description,
        folders_count=len(folder_names),
        requests_count=len(entries),
        preview_requests=previews,
        unsupported_features=unsupported,
        warnings=warnings,
        imported_collection_id=col.id,
    )


def export_collection(db: Session, payload: ExportRequestPayload) -> ExportResponseSchema:
    col = (
        db.query(ApiCollection)
        .options(selectinload(ApiCollection.folders), selectinload(ApiCollection.requests))
        .filter(ApiCollection.id == payload.collection_id)
        .first()
    )
    if col is None:
        raise HTTPException(status_code=404, detail=f"Collection {payload.collection_id} not found.")

    fmt = (payload.format or "postman_v2_1").lower()
    safe_slug = re.sub(r"[^A-Za-z0-9_-]+", "_", col.name.strip()).strip("_") or "collection"

    def _req_to_postman(req: ApiSavedRequest) -> Dict[str, Any]:
        cfg = req.request_configuration or {}
        headers = [
            {"key": h.get("key", ""), "value": h.get("value", ""), "disabled": not h.get("enabled", True)}
            for h in cfg.get("headers", [])
        ]
        query = [
            {"key": q.get("key", ""), "value": q.get("value", ""), "disabled": not q.get("enabled", True)}
            for q in cfg.get("query_params", [])
        ]
        body_cfg = cfg.get("body") or {}
        body_out: Dict[str, Any] = {"mode": "none"}
        if body_cfg.get("type") in {"json", "raw"}:
            body_out = {
                "mode": "raw",
                "raw": body_cfg.get("text", ""),
                "options": {"raw": {"language": "json" if body_cfg.get("type") == "json" else "text"}},
            }
        elif body_cfg.get("type") == "form_urlencoded":
            body_out = {
                "mode": "urlencoded",
                "urlencoded": [
                    {"key": f.get("key", ""), "value": f.get("value", ""), "disabled": not f.get("enabled", True)}
                    for f in body_cfg.get("form_fields", [])
                ],
            }

        auth_cfg = cfg.get("auth") or {}
        auth_type = auth_cfg.get("type", "none")
        auth_out: Dict[str, Any] = {"type": "noauth"}
        if auth_type == "bearer":
            auth_out = {
                "type": "bearer",
                "bearer": [{"key": "token", "value": auth_cfg.get("token_template") or "{{bearer_token}}", "type": "string"}],
            }
        elif auth_type == "basic":
            auth_out = {
                "type": "basic",
                "basic": [
                    {"key": "username", "value": auth_cfg.get("username") or "", "type": "string"},
                    {"key": "password", "value": auth_cfg.get("token_template") or "{{basic_password}}", "type": "string"},
                ],
            }
        elif auth_type == "api_key":
            auth_out = {
                "type": "apikey",
                "apikey": [
                    {"key": "key", "value": auth_cfg.get("api_key_name") or "X-API-Key", "type": "string"},
                    {"key": "value", "value": auth_cfg.get("token_template") or "{{api_key}}", "type": "string"},
                    {"key": "in", "value": auth_cfg.get("api_key_location") or "header", "type": "string"},
                ],
            }

        return {
            "name": req.name,
            "request": {
                "method": req.method,
                "header": headers,
                "url": {"raw": req.url, "query": query},
                "body": body_out,
                "auth": auth_out,
            },
        }

    if fmt == "postman_v2_1":
        folder_buckets: Dict[Optional[int], List[Dict[str, Any]]] = {}
        for req in col.requests:
            folder_buckets.setdefault(req.folder_id, []).append(_req_to_postman(req))

        items: List[Dict[str, Any]] = list(folder_buckets.get(None, []))
        for folder in col.folders:
            items.append(
                {
                    "name": folder.name,
                    "item": folder_buckets.get(folder.id, []),
                }
            )

        doc = {
            "info": {
                "name": col.name,
                "description": col.description or "",
                "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
            },
            "item": items,
        }
        return ExportResponseSchema(
            format="postman_v2_1",
            filename=f"{safe_slug}.postman_collection.json",
            content=doc,
        )

    if fmt == "openapi_3":
        paths: Dict[str, Any] = {}
        folder_names = {f.id: f.name for f in col.folders}
        for req in col.requests:
            parsed = urlparse(req.url)
            path_key = parsed.path or "/"
            if not path_key.startswith("/"):
                path_key = f"/{path_key}"
            op_obj: Dict[str, Any] = {
                "summary": req.name,
                "responses": {"200": {"description": "Response"}},
            }
            if req.folder_id and req.folder_id in folder_names:
                op_obj["tags"] = [folder_names[req.folder_id]]
            paths.setdefault(path_key, {})[req.method.lower()] = op_obj

        doc = {
            "openapi": "3.0.3",
            "info": {
                "title": col.name,
                "description": col.description or "",
                "version": "1.0.0",
            },
            "paths": paths,
        }
        return ExportResponseSchema(
            format="openapi_3",
            filename=f"{safe_slug}.openapi.json",
            content=doc,
        )

    raise HTTPException(status_code=400, detail=f"Unsupported export format '{fmt}'.")
