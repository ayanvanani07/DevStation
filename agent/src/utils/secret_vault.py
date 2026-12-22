"""Windows DPAPI-backed secret vault and history/log redaction helpers."""

from __future__ import annotations

import base64
import ctypes
import sys
import uuid
from ctypes import wintypes
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from sqlalchemy.orm import Session

from src.models.api_workbench import ApiSecret

VAULT_PREFIX = "vault:"
_SENSITIVE_HEADER_NAMES = {
    "authorization",
    "proxy-authorization",
    "x-api-key",
    "api-key",
    "x-auth-token",
    "cookie",
    "set-cookie",
}
_SENSITIVE_KEY_FRAGMENTS = (
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "auth",
    "credential",
    "private_key",
)


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def _dpapi_protect(plaintext: bytes) -> bytes:
    if sys.platform != "win32":  # pragma: no cover - non-Windows fallback
        return base64.b64encode(plaintext)

    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    buf = ctypes.create_string_buffer(plaintext, len(plaintext))
    in_blob = _DATA_BLOB(len(plaintext), buf)
    out_blob = _DATA_BLOB()

    # CRYPTPROTECT_UI_FORBIDDEN = 0x1
    ok = crypt32.CryptProtectData(
        ctypes.byref(in_blob),
        "DevStationApiSecret",
        None,
        None,
        None,
        0x01,
        ctypes.byref(out_blob),
    )
    if not ok:
        raise RuntimeError("Windows DPAPI CryptProtectData failed.")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def _dpapi_unprotect(ciphertext: bytes) -> bytes:
    if sys.platform != "win32":  # pragma: no cover - non-Windows fallback
        return base64.b64decode(ciphertext)

    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    buf = ctypes.create_string_buffer(ciphertext, len(ciphertext))
    in_blob = _DATA_BLOB(len(ciphertext), buf)
    out_blob = _DATA_BLOB()

    ok = crypt32.CryptUnprotectData(
        ctypes.byref(in_blob),
        None,
        None,
        None,
        None,
        0x01,
        ctypes.byref(out_blob),
    )
    if not ok:
        raise RuntimeError("Windows DPAPI CryptUnprotectData failed.")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def encrypt_secret(plaintext: str) -> Tuple[str, str]:
    """Encrypt secret bytes using Windows DPAPI and return (base64_blob, scheme)."""
    raw = plaintext.encode("utf-8")
    protected = _dpapi_protect(raw)
    scheme = "dpapi" if sys.platform == "win32" else "b64"
    return base64.b64encode(protected).decode("ascii"), scheme


def decrypt_secret(encrypted_blob: str, scheme: str) -> str:
    """Decrypt a stored secret blob back to UTF-8 plaintext."""
    raw = base64.b64decode(encrypted_blob.encode("ascii"))
    if scheme == "dpapi":
        return _dpapi_unprotect(raw).decode("utf-8")
    return raw.decode("utf-8")


def store_secret(db: Session, plaintext: str, existing_ref: Optional[str] = None) -> str:
    """Create or update an encrypted ApiSecret entry and return its `vault:...` reference."""
    blob, scheme = encrypt_secret(plaintext)
    if existing_ref and existing_ref.startswith(VAULT_PREFIX):
        record = db.query(ApiSecret).filter(ApiSecret.secret_key == existing_ref).first()
        if record is not None:
            record.encrypted_blob = blob
            record.encryption_scheme = scheme
            return record.secret_key

    secret_key = f"{VAULT_PREFIX}{uuid.uuid4().hex}"
    db.add(
        ApiSecret(
            secret_key=secret_key,
            encrypted_blob=blob,
            encryption_scheme=scheme,
        )
    )
    return secret_key


def resolve_secret(db: Session, secret_ref: Optional[str]) -> Optional[str]:
    """Decrypt a `vault:...` reference into memory for outbound request execution."""
    if not secret_ref or not secret_ref.startswith(VAULT_PREFIX):
        return None
    record = db.query(ApiSecret).filter(ApiSecret.secret_key == secret_ref).first()
    if record is None:
        return None
    return decrypt_secret(record.encrypted_blob, record.encryption_scheme)


def delete_secret(db: Session, secret_ref: Optional[str]) -> None:
    """Delete an encrypted secret row if it exists."""
    if not secret_ref or not secret_ref.startswith(VAULT_PREFIX):
        return
    db.query(ApiSecret).filter(ApiSecret.secret_key == secret_ref).delete()


def is_sensitive_key(key: str) -> bool:
    """Return True if a parameter/field/header name likely carries credentials."""
    lower = (key or "").strip().lower()
    if lower in _SENSITIVE_HEADER_NAMES:
        return True
    return any(frag in lower for frag in _SENSITIVE_KEY_FRAGMENTS)


def redact_url(raw_url: str, sensitive_values: Optional[List[str]] = None) -> str:
    """Redact userinfo, sensitive query parameter values, and known secret strings from URLs."""
    try:
        parsed = urlparse(raw_url)
    except ValueError:
        return raw_url

    netloc = parsed.netloc
    if "@" in netloc:
        netloc = f"[REDACTED]@{netloc.split('@', 1)[1]}"

    query_pairs = parse_qsl(parsed.query, keep_blank_values=True)
    redacted_pairs = [
        (k, "[REDACTED]" if is_sensitive_key(k) else v) for k, v in query_pairs
    ]
    cleaned = urlunparse(
        parsed._replace(netloc=netloc, query=urlencode(redacted_pairs, doseq=True))
    )

    if sensitive_values:
        for secret in sensitive_values:
            if secret and len(secret) >= 3:
                cleaned = cleaned.replace(secret, "[REDACTED]")
    return cleaned


def redact_headers(
    headers: List[Dict[str, Any]], sensitive_values: Optional[List[str]] = None
) -> List[Dict[str, Any]]:
    """Return header list with sensitive header values replaced by [REDACTED]."""
    result: List[Dict[str, Any]] = []
    for item in headers:
        key = str(item.get("key", ""))
        val = str(item.get("value", ""))
        if is_sensitive_key(key) or (
            sensitive_values and any(s and s in val for s in sensitive_values)
        ):
            val = "[REDACTED]"
        result.append(
            {
                "key": key,
                "value": val,
                "enabled": bool(item.get("enabled", True)),
            }
        )
    return result


def redact_json_or_text(
    text: Optional[str], sensitive_values: Optional[List[str]] = None
) -> Optional[str]:
    """Redact known secret strings and sensitive JSON fields from body snapshots."""
    if text is None:
        return None
    output = text
    if sensitive_values:
        for secret in sensitive_values:
            if secret and len(secret) >= 3:
                output = output.replace(secret, "[REDACTED]")
    return output
