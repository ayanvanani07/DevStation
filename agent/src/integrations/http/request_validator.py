"""URL, SSRF, DNS rebinding, TLS, and multipart file upload validation."""

from __future__ import annotations

import ipaddress
import os
import socket
from pathlib import Path
from typing import Iterable, List, Optional, Tuple
from urllib.parse import urlparse

from src.utils.path_security import is_sensitive_filename, normalize_path_key

ALLOWED_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}
ALLOWED_SCHEMES = {"http", "https"}
MAX_TIMEOUT_SECONDS = 60.0
MIN_TIMEOUT_SECONDS = 1.0
MAX_UPLOAD_FILE_BYTES = 10 * 1024 * 1024


class RequestValidationError(ValueError):
    """Raised when an HTTP request fails validation or network security policy."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _is_always_blocked_ip(ip_obj: ipaddress._BaseAddress) -> bool:
    """Block cloud metadata, link-local, unspecified, and multicast targets in all modes."""
    return bool(ip_obj.is_link_local or ip_obj.is_multicast or ip_obj.is_unspecified)


def _is_private_or_loopback_ip(ip_obj: ipaddress._BaseAddress) -> bool:
    return bool(
        ip_obj.is_loopback
        or ip_obj.is_private
        or ip_obj.is_reserved
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_unspecified
    )


def determine_client_context(client_host: Optional[str], client_header: Optional[str]) -> str:
    """Distinguish trusted local desktop requests from remote/paired web clients."""
    if client_header and client_header.strip().lower() == "remote-web":
        return "remote_web"

    host = (client_host or "").strip()
    if host in {"127.0.0.1", "::1", "localhost", "testclient"}:
        return "local_desktop"

    try:
        ip = ipaddress.ip_address(host)
        if ip.is_loopback:
            return "local_desktop"
    except ValueError:
        pass
    return "remote_web"


def validate_ip_for_context(ip_str: str, client_context: str) -> None:
    """Validate a single resolved IP address against SSRF policy."""
    try:
        ip_obj = ipaddress.ip_address(ip_str)
    except ValueError as exc:
        raise RequestValidationError(f"Invalid resolved IP address '{ip_str}'.", 403) from exc

    if _is_always_blocked_ip(ip_obj):
        raise RequestValidationError(
            f"Outbound request to link-local, metadata, or unspecified address ({ip_str}) is blocked.",
            403,
        )

    if client_context == "remote_web" and _is_private_or_loopback_ip(ip_obj):
        raise RequestValidationError(
            f"Remote web clients cannot target loopback or private network address ({ip_str}).",
            403,
        )


def resolve_and_validate_host(hostname: str, port: int, client_context: str) -> List[str]:
    """Resolve hostname via DNS and validate every returned IP against SSRF policy."""
    lower_host = hostname.strip().lower().rstrip(".")
    if not lower_host:
        raise RequestValidationError("URL hostname is required.")

    if client_context == "remote_web" and (
        lower_host == "localhost"
        or lower_host.endswith(".localhost")
        or lower_host.endswith(".local")
        or lower_host.endswith(".internal")
    ):
        raise RequestValidationError(
            f"Remote web clients cannot access local hostname '{hostname}'.",
            403,
        )

    # Direct IP literal check before DNS lookup.
    ip_literal = None
    try:
        ip_literal = ipaddress.ip_address(lower_host.strip("[]"))
    except ValueError:
        ip_literal = None
    if ip_literal is not None:
        validate_ip_for_context(str(ip_literal), client_context)
        return [str(ip_literal)]

    try:
        infos = socket.getaddrinfo(lower_host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise RequestValidationError(
            f"DNS resolution failed for host '{hostname}': {exc}",
            400,
        ) from exc

    resolved_ips: List[str] = []
    for info in infos:
        sockaddr = info[4]
        if not sockaddr:
            continue
        ip_str = str(sockaddr[0]).split("%", 1)[0]
        validate_ip_for_context(ip_str, client_context)
        if ip_str not in resolved_ips:
            resolved_ips.append(ip_str)

    if not resolved_ips:
        raise RequestValidationError(f"No usable IP addresses resolved for '{hostname}'.", 400)
    return resolved_ips


def validate_outbound_url(
    raw_url: str,
    client_context: str = "local_desktop",
    resolve_dns: bool = True,
) -> Tuple[str, List[str]]:
    """Validate URL scheme, structure, SSRF rules, and optionally DNS-resolved IPs."""
    cleaned = (raw_url or "").strip()
    if not cleaned:
        raise RequestValidationError("Request URL cannot be empty.")

    if any(ch in cleaned for ch in ("\r", "\n", "\x00")):
        raise RequestValidationError("Request URL contains invalid control characters.")

    parsed = urlparse(cleaned)
    scheme = (parsed.scheme or "").lower()
    if scheme not in ALLOWED_SCHEMES:
        raise RequestValidationError(
            f"Unsupported URL scheme '{scheme or 'none'}'. Only http and https are allowed."
        )
    if not parsed.netloc or not parsed.hostname:
        raise RequestValidationError("Request URL must include a valid host.")

    port = parsed.port or (443 if scheme == "https" else 80)
    resolved_ips: List[str] = []
    if resolve_dns:
        resolved_ips = resolve_and_validate_host(parsed.hostname, port, client_context)
    else:
        # Still validate IP literals and remote localhost names during static validation.
        lower_host = parsed.hostname.lower().rstrip(".")
        if client_context == "remote_web" and (
            lower_host == "localhost"
            or lower_host.endswith(".local")
            or lower_host.endswith(".internal")
        ):
            raise RequestValidationError(
                f"Remote web clients cannot target local host '{parsed.hostname}'.",
                403,
            )
        ip_lit = None
        try:
            ip_lit = ipaddress.ip_address(lower_host.strip("[]"))
        except ValueError:
            ip_lit = None
        if ip_lit is not None:
            validate_ip_for_context(str(ip_lit), client_context)

    return cleaned, resolved_ips


def validate_method(method: str) -> str:
    upper = (method or "").strip().upper()
    if upper not in ALLOWED_METHODS:
        raise RequestValidationError(f"Unsupported HTTP method '{method}'.")
    return upper


def validate_tls_option(verify_tls: bool, confirm_insecure_tls: bool) -> None:
    if not verify_tls and not confirm_insecure_tls:
        raise RequestValidationError(
            "Disabling TLS certificate verification requires explicit confirmation."
        )


def clamp_timeout(timeout_seconds: Optional[float]) -> float:
    if timeout_seconds is None:
        return 15.0
    if timeout_seconds < MIN_TIMEOUT_SECONDS or timeout_seconds > MAX_TIMEOUT_SECONDS:
        raise RequestValidationError(
            f"Timeout must be between {MIN_TIMEOUT_SECONDS:.0f} and {MAX_TIMEOUT_SECONDS:.0f} seconds."
        )
    return float(timeout_seconds)


def validate_upload_files(file_paths: Iterable[str], client_context: str) -> List[Path]:
    """Validate multipart file attachments safely before reading."""
    paths = [p.strip() for p in file_paths if p and p.strip()]
    if not paths:
        return []

    if client_context == "remote_web":
        raise RequestValidationError(
            "Remote web clients cannot attach files directly from the host filesystem.",
            403,
        )

    blocked_roots = []
    for env_key in ("SystemRoot", "WINDIR", "ProgramFiles", "ProgramFiles(x86)"):
        val = os.environ.get(env_key)
        if val:
            blocked_roots.append(normalize_path_key(Path(val)))
    ssh_dir = Path.home() / ".ssh"
    if ssh_dir.exists():
        blocked_roots.append(normalize_path_key(ssh_dir))

    validated: List[Path] = []
    for raw in paths:
        resolved = Path(raw).expanduser().resolve()
        if not resolved.is_file():
            raise RequestValidationError(f"Attachment file does not exist: {resolved}")
        norm = normalize_path_key(resolved)
        if any(norm.startswith(root) for root in blocked_roots):
            raise RequestValidationError(
                f"Attaching files from protected system or credential directories is blocked: {resolved}",
                403,
            )
        if is_sensitive_filename(resolved.name):
            raise RequestValidationError(
                f"Attaching sensitive key/secret file '{resolved.name}' is blocked for security.",
                403,
            )
        size = resolved.stat().st_size
        if size > MAX_UPLOAD_FILE_BYTES:
            raise RequestValidationError(
                f"Attachment '{resolved.name}' exceeds {MAX_UPLOAD_FILE_BYTES // (1024 * 1024)} MB limit."
            )
        validated.append(resolved)

    return validated
