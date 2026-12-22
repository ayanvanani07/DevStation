"""Controlled outbound HTTPX client with DNS-revalidating redirect loop and size caps."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlencode, urljoin

import httpx

from src.integrations.http.request_validator import (
    RequestValidationError,
    clamp_timeout,
    validate_method,
    validate_outbound_url,
    validate_tls_option,
    validate_upload_files,
)
from src.integrations.http.response_parser import (
    MAX_RESPONSE_BYTES,
    ParsedHttpResponse,
    parse_http_response,
)

MAX_REDIRECT_HOPS = 5


@dataclass
class OutboundRequestPayload:
    method: str
    url: str
    query_params: List[Tuple[str, str]]
    headers: Dict[str, str]
    body_type: str  # none | json | raw | form_urlencoded | multipart
    body_text: Optional[str] = None
    form_fields: List[Tuple[str, str]] = None  # type: ignore[assignment]
    file_fields: List[Tuple[str, str]] = None  # type: ignore[assignment]
    timeout_seconds: float = 15.0
    follow_redirects: bool = True
    verify_tls: bool = True
    confirm_insecure_tls: bool = False


def execute_outbound_request(
    payload: OutboundRequestPayload,
    *,
    client_context: str = "local_desktop",
    transport: Optional[httpx.BaseTransport] = None,
    skip_dns_check: bool = False,
) -> ParsedHttpResponse:
    """Execute a validated HTTP request with bounded redirects, timeout, and size limits."""
    method = validate_method(payload.method)
    timeout = clamp_timeout(payload.timeout_seconds)
    validate_tls_option(payload.verify_tls, payload.confirm_insecure_tls)

    current_url, _ = validate_outbound_url(
        payload.url,
        client_context=client_context,
        resolve_dns=(not skip_dns_check and transport is None),
    )

    body_type = (payload.body_type or "none").lower()
    headers = dict(payload.headers or {})
    request_kwargs: Dict[str, Any] = {
        "params": payload.query_params or None,
    }

    opened_files = []
    try:
        if method not in {"GET", "HEAD"}:
            if body_type == "json":
                text = (payload.body_text or "").strip()
                if text:
                    try:
                        parsed_json = json.loads(text)
                    except json.JSONDecodeError as exc:
                        raise RequestValidationError(
                            f"Invalid JSON request body at line {exc.lineno}, column {exc.colno}: {exc.msg}"
                        ) from exc
                    request_kwargs["json"] = parsed_json
            elif body_type == "raw":
                request_kwargs["content"] = (payload.body_text or "").encode("utf-8")
            elif body_type == "form_urlencoded":
                encoded_form = urlencode(payload.form_fields or [])
                request_kwargs["content"] = encoded_form.encode("utf-8")
                if not any(k.lower() == "content-type" for k in headers):
                    headers["Content-Type"] = "application/x-www-form-urlencoded"
            elif body_type == "multipart":
                form_data = payload.form_fields or []
                file_pairs = payload.file_fields or []
                validated_paths = validate_upload_files(
                    [path for _, path in file_pairs], client_context=client_context
                )
                files_list = []
                for (field_name, _), resolved_path in zip(file_pairs, validated_paths):
                    fh = resolved_path.open("rb")
                    opened_files.append(fh)
                    files_list.append((field_name or "file", (resolved_path.name, fh)))
                if form_data:
                    request_kwargs["data"] = form_data
                if files_list:
                    request_kwargs["files"] = files_list

        client_kwargs: Dict[str, Any] = {
            "timeout": timeout,
            "verify": payload.verify_tls,
            "follow_redirects": False,
        }
        if transport is not None:
            client_kwargs["transport"] = transport

        start = time.perf_counter()
        redirects_followed = 0
        current_method = method
        current_kwargs = dict(request_kwargs)

        with httpx.Client(**client_kwargs) as client:
            while True:
                with client.stream(
                    current_method,
                    current_url,
                    headers=headers,
                    **current_kwargs,
                ) as response:
                    if (
                        payload.follow_redirects
                        and response.status_code in {301, 302, 303, 307, 308}
                        and response.headers.get("location")
                    ):
                        if redirects_followed >= MAX_REDIRECT_HOPS:
                            raise RequestValidationError(
                                f"Maximum redirect limit ({MAX_REDIRECT_HOPS}) exceeded."
                            )
                        next_url = urljoin(str(response.url), response.headers["location"])
                        validate_outbound_url(
                            next_url,
                            client_context=client_context,
                            resolve_dns=(not skip_dns_check and transport is None),
                        )
                        redirects_followed += 1
                        current_url = next_url
                        if response.status_code == 303 or (
                            response.status_code in {301, 302} and current_method == "POST"
                        ):
                            current_method = "GET"
                            current_kwargs = {}
                        else:
                            # Query params are already in next_url when redirecting.
                            current_kwargs.pop("params", None)
                        continue

                    chunks: List[bytes] = []
                    collected = 0
                    total_seen = 0
                    truncated = False
                    for chunk in response.iter_bytes():
                        total_seen += len(chunk)
                        if not truncated:
                            remaining = MAX_RESPONSE_BYTES - collected
                            if len(chunk) <= remaining:
                                chunks.append(chunk)
                                collected += len(chunk)
                            else:
                                if remaining > 0:
                                    chunks.append(chunk[:remaining])
                                    collected += remaining
                                truncated = True

                    elapsed_ms = (time.perf_counter() - start) * 1000.0
                    resp_headers = [
                        {"key": k, "value": v} for k, v in response.headers.multi_items()
                    ]
                    resp_cookies = [
                        {
                            "name": c.name,
                            "value": c.value,
                            "domain": c.domain or "",
                            "path": c.path or "/",
                        }
                        for c in response.cookies.jar
                    ]

                    return parse_http_response(
                        status_code=response.status_code,
                        reason_phrase=response.reason_phrase or "",
                        final_url=str(response.url),
                        duration_ms=elapsed_ms,
                        raw_bytes=b"".join(chunks),
                        total_size=total_seen,
                        truncated=truncated,
                        headers=resp_headers,
                        cookies=resp_cookies,
                    )
    except httpx.TimeoutException as exc:
        raise RequestValidationError(
            f"Outbound request timed out after {timeout:.1f}s.", status_code=504
        ) from exc
    except httpx.RequestError as exc:
        raise RequestValidationError(
            f"HTTP request failed: {exc}", status_code=502
        ) from exc
    finally:
        for fh in opened_files:
            try:
                fh.close()
            except OSError:
                pass
