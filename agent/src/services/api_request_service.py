"""Service layer for HTTP request validation, secure persistence, and execution."""

from __future__ import annotations

import base64
import logging
from typing import Any, Dict, List, Optional, Tuple

import httpx
from fastapi import HTTPException
from sqlalchemy import asc
from sqlalchemy.orm import Session

from src.integrations.http.http_client import OutboundRequestPayload, execute_outbound_request
from src.integrations.http.request_validator import (
    RequestValidationError,
    validate_method,
    validate_outbound_url,
    validate_tls_option,
)
from src.integrations.http.variable_resolver import VariableMap
from src.models.api_workbench import ApiCollection, ApiFolder, ApiSavedRequest
from src.schema.api_request_schema import (
    AssertionRuleSchema,
    ExecuteHttpRequestPayload,
    KeyValueItemSchema,
    MultipartFieldSchema,
    RequestAuthInputSchema,
    RequestAuthOutputSchema,
    RequestBodyConfigSchema,
    RequestConfigurationInputSchema,
    RequestConfigurationOutputSchema,
    SaveHttpRequestPayload,
    SavedRequestSchema,
    UpdateHttpRequestPayload,
    ValidateHttpRequestPayload,
)
from src.schema.api_response_schema import (
    HttpExecutionResponseSchema,
    RequestValidationResponseSchema,
)
from src.services.api_environment_service import build_variable_map
from src.services.api_history_service import record_history_entry
from src.services.api_test_service import evaluate_assertions
from src.utils.secret_vault import (
    delete_secret,
    redact_url,
    resolve_secret,
    store_secret,
)

logger = logging.getLogger("devstation.api_workbench")

_MASK = "••••••••"


def _is_template_only(value: Optional[str]) -> bool:
    v = (value or "").strip()
    return v.startswith("{{") and v.endswith("}}") and len(v) > 4


def _serialize_configuration_for_storage(
    db: Session,
    cfg: RequestConfigurationInputSchema,
    existing_config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Convert request configuration into JSON dict, moving literal secrets to DPAPI vault."""
    old_auth = (existing_config or {}).get("auth") or {}
    old_ref: Optional[str] = old_auth.get("secret_ref")
    auth_in = cfg.auth
    auth_type = (auth_in.type or "none").lower()

    if auth_type == "none" or auth_in.clear_secret:
        if old_ref:
            delete_secret(db, old_ref)
        old_ref = None

    secret_ref = old_ref
    token_template: Optional[str] = None

    if auth_type == "bearer":
        raw_token = auth_in.token
        if _is_template_only(raw_token):
            token_template = raw_token.strip()
            if secret_ref:
                delete_secret(db, secret_ref)
                secret_ref = None
        elif raw_token:
            secret_ref = store_secret(db, raw_token, existing_ref=old_ref)
        elif old_auth.get("token_template") and raw_token is None:
            token_template = old_auth.get("token_template")
    elif auth_type == "basic":
        raw_pass = auth_in.password
        if _is_template_only(raw_pass):
            token_template = raw_pass.strip()
            if secret_ref:
                delete_secret(db, secret_ref)
                secret_ref = None
        elif raw_pass:
            secret_ref = store_secret(db, raw_pass, existing_ref=old_ref)
        elif old_auth.get("token_template") and raw_pass is None:
            token_template = old_auth.get("token_template")
    elif auth_type == "api_key":
        raw_key = auth_in.api_key_value
        if _is_template_only(raw_key):
            token_template = raw_key.strip()
            if secret_ref:
                delete_secret(db, secret_ref)
                secret_ref = None
        elif raw_key:
            secret_ref = store_secret(db, raw_key, existing_ref=old_ref)
        elif old_auth.get("token_template") and raw_key is None:
            token_template = old_auth.get("token_template")

    return {
        "headers": [h.model_dump() for h in cfg.headers],
        "query_params": [q.model_dump() for q in cfg.query_params],
        "body": cfg.body.model_dump(),
        "auth": {
            "type": auth_type,
            "username": auth_in.username,
            "api_key_name": auth_in.api_key_name,
            "api_key_location": auth_in.api_key_location or "header",
            "secret_ref": secret_ref,
            "token_template": token_template,
        },
        "assertions": [a.model_dump() for a in cfg.assertions],
        "timeout_seconds": cfg.timeout_seconds,
        "follow_redirects": cfg.follow_redirects,
        "verify_tls": cfg.verify_tls,
        "confirm_insecure_tls": cfg.confirm_insecure_tls,
    }


def to_saved_request_schema(row: ApiSavedRequest) -> SavedRequestSchema:
    """Serialize ApiSavedRequest with auth secrets strictly masked."""
    raw = row.request_configuration or {}
    auth_raw = raw.get("auth") or {}
    has_secret = bool(auth_raw.get("secret_ref"))

    config_out = RequestConfigurationOutputSchema(
        headers=[KeyValueItemSchema(**h) for h in raw.get("headers", [])],
        query_params=[KeyValueItemSchema(**q) for q in raw.get("query_params", [])],
        body=RequestBodyConfigSchema(**(raw.get("body") or {})),
        auth=RequestAuthOutputSchema(
            type=auth_raw.get("type", "none"),
            username=auth_raw.get("username"),
            api_key_name=auth_raw.get("api_key_name"),
            api_key_location=auth_raw.get("api_key_location", "header"),
            has_secret=has_secret,
            masked_secret=_MASK if has_secret else None,
            token_template=auth_raw.get("token_template"),
        ),
        assertions=[AssertionRuleSchema(**a) for a in raw.get("assertions", [])],
        timeout_seconds=float(raw.get("timeout_seconds", 15.0)),
        follow_redirects=bool(raw.get("follow_redirects", True)),
        verify_tls=bool(raw.get("verify_tls", True)),
        confirm_insecure_tls=bool(raw.get("confirm_insecure_tls", False)),
    )

    return SavedRequestSchema(
        id=row.id,
        collection_id=row.collection_id,
        folder_id=row.folder_id,
        name=row.name,
        method=row.method,
        url=row.url,
        position=row.position,
        configuration=config_out,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _get_saved_request_or_404(db: Session, request_id: int) -> ApiSavedRequest:
    row = db.query(ApiSavedRequest).filter(ApiSavedRequest.id == request_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Saved request {request_id} not found.")
    return row


def list_saved_requests(
    db: Session,
    collection_id: Optional[int] = None,
    search: Optional[str] = None,
) -> List[SavedRequestSchema]:
    query = db.query(ApiSavedRequest)
    if collection_id is not None:
        query = query.filter(ApiSavedRequest.collection_id == collection_id)
    rows = query.order_by(asc(ApiSavedRequest.position), asc(ApiSavedRequest.id)).all()
    q = (search or "").strip().lower()
    result = []
    for row in rows:
        if q and q not in f"{row.name} {row.method} {row.url}".lower():
            continue
        result.append(to_saved_request_schema(row))
    return result


def get_saved_request(db: Session, request_id: int) -> SavedRequestSchema:
    return to_saved_request_schema(_get_saved_request_or_404(db, request_id))


def save_request(db: Session, payload: SaveHttpRequestPayload) -> SavedRequestSchema:
    try:
        method = validate_method(payload.method)
    except RequestValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    if payload.collection_id is not None:
        if db.query(ApiCollection).filter(ApiCollection.id == payload.collection_id).first() is None:
            raise HTTPException(status_code=404, detail=f"Collection {payload.collection_id} not found.")
    if payload.folder_id is not None:
        folder = db.query(ApiFolder).filter(ApiFolder.id == payload.folder_id).first()
        if folder is None:
            raise HTTPException(status_code=404, detail=f"Folder {payload.folder_id} not found.")

    config_json = _serialize_configuration_for_storage(db, payload.configuration)
    row = ApiSavedRequest(
        name=payload.name.strip(),
        method=method,
        url=payload.url.strip(),
        collection_id=payload.collection_id,
        folder_id=payload.folder_id,
        position=payload.position,
        request_configuration=config_json,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return to_saved_request_schema(row)


def update_saved_request(
    db: Session, request_id: int, payload: UpdateHttpRequestPayload
) -> SavedRequestSchema:
    row = _get_saved_request_or_404(db, request_id)
    if payload.name is not None:
        cleaned = payload.name.strip()
        if not cleaned:
            raise HTTPException(status_code=400, detail="Request name cannot be empty.")
        row.name = cleaned
    if payload.method is not None:
        try:
            row.method = validate_method(payload.method)
        except RequestValidationError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    if payload.url is not None:
        row.url = payload.url.strip()
    if payload.collection_id is not None:
        row.collection_id = payload.collection_id
    if payload.folder_id is not None:
        row.folder_id = payload.folder_id
    if payload.position is not None:
        row.position = payload.position
    if payload.configuration is not None:
        row.request_configuration = _serialize_configuration_for_storage(
            db, payload.configuration, existing_config=row.request_configuration
        )
    db.commit()
    db.refresh(row)
    return to_saved_request_schema(row)


def delete_saved_request(db: Session, request_id: int) -> dict:
    row = _get_saved_request_or_404(db, request_id)
    auth = (row.request_configuration or {}).get("auth") or {}
    if auth.get("secret_ref"):
        delete_secret(db, auth["secret_ref"])
    db.delete(row)
    db.commit()
    return {"deleted": True, "request_id": request_id}


def duplicate_saved_request(db: Session, request_id: int) -> SavedRequestSchema:
    original = _get_saved_request_or_404(db, request_id)
    cloned_cfg = dict(original.request_configuration or {})
    auth_raw = dict(cloned_cfg.get("auth") or {})
    if auth_raw.get("secret_ref"):
        plaintext = resolve_secret(db, auth_raw["secret_ref"])
        if plaintext is not None:
            auth_raw["secret_ref"] = store_secret(db, plaintext)
        else:
            auth_raw["secret_ref"] = None
    cloned_cfg["auth"] = auth_raw

    copy_row = ApiSavedRequest(
        collection_id=original.collection_id,
        folder_id=original.folder_id,
        name=f"{original.name} (Copy)",
        method=original.method,
        url=original.url,
        position=original.position + 1,
        request_configuration=cloned_cfg,
    )
    db.add(copy_row)
    db.commit()
    db.refresh(copy_row)
    return to_saved_request_schema(copy_row)


def _resolve_request_inputs(
    db: Session,
    *,
    raw_url: str,
    cfg: RequestConfigurationInputSchema,
    var_map: VariableMap,
) -> Tuple[
    str,
    List[Tuple[str, str]],
    Dict[str, str],
    Optional[str],
    List[Tuple[str, str]],
    List[Tuple[str, str]],
    List[str],
    List[str],
]:
    unresolved: List[str] = []
    sensitive_values: List[str] = []

    def _res(val: str) -> str:
        text, missing, secrets = var_map.resolve_text(val)
        for m in missing:
            if m not in unresolved:
                unresolved.append(m)
        sensitive_values.extend(secrets)
        return text

    resolved_url = _res(raw_url)

    query_pairs: List[Tuple[str, str]] = []
    for item in cfg.query_params:
        if item.enabled and item.key.strip():
            query_pairs.append((_res(item.key.strip()), _res(item.value)))

    headers_dict: Dict[str, str] = {}
    for item in cfg.headers:
        if item.enabled and item.key.strip():
            headers_dict[_res(item.key.strip())] = _res(item.value)

    # Resolve auth cleanly in memory.
    auth_in = cfg.auth
    auth_type = (auth_in.type or "none").lower()
    if auth_type == "bearer":
        raw_tok = auth_in.token
        if not raw_tok and auth_in.secret_ref:
            raw_tok = resolve_secret(db, auth_in.secret_ref)
        if raw_tok:
            resolved_tok = _res(raw_tok)
            sensitive_values.append(resolved_tok)
            headers_dict.setdefault("Authorization", f"Bearer {resolved_tok}")
    elif auth_type == "basic":
        user = _res(auth_in.username or "")
        raw_pwd = auth_in.password
        if not raw_pwd and auth_in.secret_ref:
            raw_pwd = resolve_secret(db, auth_in.secret_ref)
        pwd = _res(raw_pwd or "")
        if pwd:
            sensitive_values.append(pwd)
        encoded = base64.b64encode(f"{user}:{pwd}".encode("utf-8")).decode("ascii")
        sensitive_values.append(encoded)
        headers_dict.setdefault("Authorization", f"Basic {encoded}")
    elif auth_type == "api_key":
        key_name = _res((auth_in.api_key_name or "").strip())
        raw_val = auth_in.api_key_value
        if not raw_val and auth_in.secret_ref:
            raw_val = resolve_secret(db, auth_in.secret_ref)
        key_val = _res(raw_val or "")
        if key_val:
            sensitive_values.append(key_val)
        if key_name:
            if (auth_in.api_key_location or "header").lower() == "query":
                query_pairs.append((key_name, key_val))
            else:
                headers_dict.setdefault(key_name, key_val)

    body_text: Optional[str] = None
    form_fields: List[Tuple[str, str]] = []
    file_fields: List[Tuple[str, str]] = []
    body_type = (cfg.body.type or "none").lower()

    if body_type in {"json", "raw"}:
        body_text = _res(cfg.body.text or "")
    elif body_type == "form_urlencoded":
        for f in cfg.body.form_fields:
            if f.enabled and f.key.strip():
                form_fields.append((_res(f.key.strip()), _res(f.value)))
    elif body_type == "multipart":
        for mf in cfg.body.multipart_fields:
            if not mf.enabled or not mf.key.strip():
                continue
            if mf.field_type == "file" and mf.file_path:
                file_fields.append((_res(mf.key.strip()), mf.file_path))
            else:
                form_fields.append((_res(mf.key.strip()), _res(mf.value)))

    return (
        resolved_url,
        query_pairs,
        headers_dict,
        body_text,
        form_fields,
        file_fields,
        unresolved,
        sensitive_values,
    )


def validate_request(
    db: Session,
    payload: ValidateHttpRequestPayload,
    client_context: str = "local_desktop",
) -> RequestValidationResponseSchema:
    errors: List[str] = []
    warnings: List[str] = []

    try:
        validate_method(payload.method)
    except RequestValidationError as exc:
        errors.append(exc.message)

    try:
        validate_tls_option(payload.configuration.verify_tls, payload.configuration.confirm_insecure_tls)
    except RequestValidationError as exc:
        errors.append(exc.message)

    var_map = build_variable_map(
        db,
        environment_id=payload.environment_id,
        collection_id=payload.collection_id,
    )
    resolved_url, unresolved, _ = var_map.resolve_text(payload.url)
    if unresolved:
        warnings.append(f"Unresolved variable(s): {', '.join(unresolved)}")

    try:
        validate_outbound_url(resolved_url, client_context=client_context, resolve_dns=False)
    except RequestValidationError as exc:
        errors.append(exc.message)

    return RequestValidationResponseSchema(
        valid=len(errors) == 0,
        client_context=client_context,
        resolved_url=redact_url(resolved_url),
        unresolved_variables=unresolved,
        errors=errors,
        warnings=warnings,
    )


def execute_request(
    db: Session,
    payload: ExecuteHttpRequestPayload,
    *,
    client_context: str = "local_desktop",
    transport: Optional[httpx.BaseTransport] = None,
    skip_dns_check: bool = False,
) -> HttpExecutionResponseSchema:
    """Resolve variables/auth, enforce SSRF/TLS policy, execute via HTTPX, run assertions, and log redacted history."""
    cfg = payload.configuration

    # If executing a saved request without overwriting its stored secret_ref, preserve DB ref.
    if payload.saved_request_id is not None and not cfg.auth.secret_ref:
        saved = db.query(ApiSavedRequest).filter(ApiSavedRequest.id == payload.saved_request_id).first()
        if saved is not None:
            saved_auth = (saved.request_configuration or {}).get("auth") or {}
            if saved_auth.get("secret_ref") and not cfg.auth.clear_secret:
                cfg.auth.secret_ref = saved_auth.get("secret_ref")
            if saved_auth.get("token_template") and not cfg.auth.token and not cfg.auth.password and not cfg.auth.api_key_value:
                tmpl = saved_auth.get("token_template")
                if cfg.auth.type == "bearer":
                    cfg.auth.token = tmpl
                elif cfg.auth.type == "basic":
                    cfg.auth.password = tmpl
                elif cfg.auth.type == "api_key":
                    cfg.auth.api_key_value = tmpl

    var_map = build_variable_map(
        db,
        environment_id=payload.environment_id,
        collection_id=payload.collection_id,
    )
    (
        resolved_url,
        query_pairs,
        headers_dict,
        body_text,
        form_fields,
        file_fields,
        unresolved,
        sensitive_values,
    ) = _resolve_request_inputs(db, raw_url=payload.url, cfg=cfg, var_map=var_map)

    safe_redacted_url = redact_url(resolved_url, sensitive_values=sensitive_values)
    logger.info(
        "Executing %s %s (context=%s)",
        payload.method.upper(),
        safe_redacted_url,
        client_context,
    )

    try:
        outbound = OutboundRequestPayload(
            method=payload.method,
            url=resolved_url,
            query_params=query_pairs,
            headers=headers_dict,
            body_type=cfg.body.type,
            body_text=body_text,
            form_fields=form_fields,
            file_fields=file_fields,
            timeout_seconds=cfg.timeout_seconds,
            follow_redirects=cfg.follow_redirects,
            verify_tls=cfg.verify_tls,
            confirm_insecure_tls=cfg.confirm_insecure_tls,
        )
        parsed_resp = execute_outbound_request(
            outbound,
            client_context=client_context,
            transport=transport,
            skip_dns_check=skip_dns_check,
        )
    except RequestValidationError as exc:
        record_history_entry(
            db,
            saved_request_id=payload.saved_request_id,
            collection_id=payload.collection_id,
            request_name=payload.name,
            method=payload.method.upper(),
            raw_url=resolved_url,
            headers=[h.model_dump() for h in cfg.headers],
            query_params=[q.model_dump() for q in cfg.query_params],
            body_type=cfg.body.type,
            body_text=body_text,
            auth_type=cfg.auth.type,
            status_code=None,
            duration_ms=None,
            response_size=0,
            response_content_type=None,
            execution_status="timeout" if exc.status_code == 504 else "error",
            error_message=exc.message,
            assertions_summary=None,
            sensitive_values=sensitive_values,
        )
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    assertions_summary = evaluate_assertions(cfg.assertions, parsed_resp)
    history_row = record_history_entry(
        db,
        saved_request_id=payload.saved_request_id,
        collection_id=payload.collection_id,
        request_name=payload.name,
        method=payload.method.upper(),
        raw_url=resolved_url,
        headers=[h.model_dump() for h in cfg.headers],
        query_params=[q.model_dump() for q in cfg.query_params],
        body_type=cfg.body.type,
        body_text=body_text,
        auth_type=cfg.auth.type,
        status_code=parsed_resp.status_code,
        duration_ms=parsed_resp.duration_ms,
        response_size=parsed_resp.size_bytes,
        response_content_type=parsed_resp.content_type,
        execution_status="success",
        error_message=None,
        assertions_summary=assertions_summary.model_dump() if assertions_summary else None,
        sensitive_values=sensitive_values,
    )

    return HttpExecutionResponseSchema(
        success=True,
        status_code=parsed_resp.status_code,
        status_text=parsed_resp.status_text,
        final_url=redact_url(parsed_resp.final_url, sensitive_values=sensitive_values),
        redacted_url=safe_redacted_url,
        duration_ms=parsed_resp.duration_ms,
        size_bytes=parsed_resp.size_bytes,
        content_type=parsed_resp.content_type,
        is_json=parsed_resp.is_json,
        is_binary=parsed_resp.is_binary,
        is_html=parsed_resp.is_html,
        truncated=parsed_resp.truncated,
        pretty_body=parsed_resp.pretty_body,
        raw_body=parsed_resp.raw_body,
        binary_base64=parsed_resp.binary_base64,
        headers=parsed_resp.headers,  # type: ignore[arg-type]
        cookies=parsed_resp.cookies,  # type: ignore[arg-type]
        notice=parsed_resp.notice,
        unresolved_variables=unresolved,
        assertions=assertions_summary,
        history_id=history_row.id,
        client_context=client_context,
    )


def execute_saved_request_by_id(
    db: Session,
    request_id: int,
    *,
    environment_id: Optional[int] = None,
    client_context: str = "local_desktop",
    transport: Optional[httpx.BaseTransport] = None,
    skip_dns_check: bool = False,
) -> HttpExecutionResponseSchema:
    row = _get_saved_request_or_404(db, request_id)
    raw = row.request_configuration or {}
    auth_raw = raw.get("auth") or {}
    cfg = RequestConfigurationInputSchema(
        headers=[KeyValueItemSchema(**h) for h in raw.get("headers", [])],
        query_params=[KeyValueItemSchema(**q) for q in raw.get("query_params", [])],
        body=RequestBodyConfigSchema(**(raw.get("body") or {})),
        auth=RequestAuthInputSchema(
            type=auth_raw.get("type", "none"),
            username=auth_raw.get("username"),
            api_key_name=auth_raw.get("api_key_name"),
            api_key_location=auth_raw.get("api_key_location", "header"),
            secret_ref=auth_raw.get("secret_ref"),
        ),
        assertions=[AssertionRuleSchema(**a) for a in raw.get("assertions", [])],
        timeout_seconds=float(raw.get("timeout_seconds", 15.0)),
        follow_redirects=bool(raw.get("follow_redirects", True)),
        verify_tls=bool(raw.get("verify_tls", True)),
        confirm_insecure_tls=bool(raw.get("confirm_insecure_tls", False)),
    )
    payload = ExecuteHttpRequestPayload(
        name=row.name,
        method=row.method,
        url=row.url,
        saved_request_id=row.id,
        collection_id=row.collection_id,
        environment_id=environment_id,
        configuration=cfg,
    )
    return execute_request(
        db,
        payload,
        client_context=client_context,
        transport=transport,
        skip_dns_check=skip_dns_check,
    )
