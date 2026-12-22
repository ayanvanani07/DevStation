"""Bounded HTTP response parser supporting JSON, text, HTML notice, and binary payloads."""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional

MAX_RESPONSE_BYTES = 2 * 1024 * 1024  # 2 MB safety cap


@dataclass
class ParsedHttpResponse:
    status_code: int
    status_text: str
    final_url: str
    duration_ms: float
    size_bytes: int
    content_type: Optional[str]
    is_json: bool = False
    is_binary: bool = False
    is_html: bool = False
    truncated: bool = False
    pretty_body: Optional[str] = None
    raw_body: Optional[str] = None
    binary_base64: Optional[str] = None
    headers: List[Dict[str, str]] = field(default_factory=list)
    cookies: List[Dict[str, str]] = field(default_factory=list)
    notice: Optional[str] = None


def parse_http_response(
    *,
    status_code: int,
    reason_phrase: str,
    final_url: str,
    duration_ms: float,
    raw_bytes: bytes,
    total_size: int,
    truncated: bool,
    headers: List[Dict[str, str]],
    cookies: List[Dict[str, str]],
) -> ParsedHttpResponse:
    """Normalize raw HTTP response bytes into bounded JSON, text, or binary structures."""
    content_type = None
    for h in headers:
        if h["key"].lower() == "content-type":
            content_type = h["value"]
            break

    lower_ct = (content_type or "").lower()
    is_html = "text/html" in lower_ct or "application/xhtml" in lower_ct

    is_binary = False
    if any(
        marker in lower_ct
        for marker in (
            "application/octet-stream",
            "image/",
            "audio/",
            "video/",
            "application/pdf",
            "application/zip",
        )
    ):
        is_binary = True
    elif b"\x00" in raw_bytes[:4096]:
        is_binary = True

    notice = (
        f"Response exceeded {MAX_RESPONSE_BYTES // (1024 * 1024)} MB rendering cap and was truncated."
        if truncated
        else None
    )

    if is_binary:
        b64 = base64.b64encode(raw_bytes[: 512 * 1024]).decode("ascii")
        return ParsedHttpResponse(
            status_code=status_code,
            status_text=reason_phrase,
            final_url=final_url,
            duration_ms=round(duration_ms, 2),
            size_bytes=total_size,
            content_type=content_type,
            is_binary=True,
            truncated=truncated,
            binary_base64=b64,
            headers=headers,
            cookies=cookies,
            notice=notice or "Binary response payload. Use Download to save locally.",
        )

    decoded = raw_bytes.decode("utf-8", errors="replace")
    is_json = False
    pretty_body = decoded

    if "json" in lower_ct or decoded.lstrip().startswith(("{", "[")):
        try:
            parsed_json = json.loads(decoded)
            pretty_body = json.dumps(parsed_json, indent=2, ensure_ascii=False)
            is_json = True
        except json.JSONDecodeError:
            is_json = False

    if is_html and not notice:
        notice = "HTML responses are displayed as source text and are never rendered as active DOM."

    return ParsedHttpResponse(
        status_code=status_code,
        status_text=reason_phrase,
        final_url=final_url,
        duration_ms=round(duration_ms, 2),
        size_bytes=total_size,
        content_type=content_type,
        is_json=is_json,
        is_html=is_html,
        truncated=truncated,
        pretty_body=pretty_body,
        raw_body=decoded,
        headers=headers,
        cookies=cookies,
        notice=notice,
    )
