"""Cryptographic JWT / HTTP-only refresh session authentication & permission enforcement."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import os
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
from urllib.parse import urlparse

import jwt
from fastapi import HTTPException, Request, WebSocket
from sqlalchemy import select
from sqlalchemy.orm import Session

from config import settings
from database.connection import get_session_factory
from src.models.security import PairedDevice, PairedSession
from src.models.system import AppSetting
from src.security.scopes import resolve_required_policy
from src.utils.secret_vault import _dpapi_protect, _dpapi_unprotect  # reuse proven Windows DPAPI helpers

NETWORK_POLICY_SETTING_KEY = "security.network_policy"

REFRESH_COOKIE_NAME = "devstation_refresh"
CSRF_COOKIE_NAME = "devstation_csrf"

_EPHEMERAL_FALLBACK_KEY: Optional[str] = None


@dataclass
class AuthPrincipal:
    """Resolved authenticated caller identity attached to request.state.principal."""

    kind: str  # "desktop" | "paired_web" | "local_dev"
    device_id: str
    device_name: str
    session_jti: Optional[str]
    scopes: Set[str]
    is_desktop: bool
    client_context: str  # "local_desktop" | "remote_web"


def hash_secret(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def get_signing_key() -> bytes:
    """Load or generate persistent HS256 signing key inside %USERPROFILE%\\.devstation."""
    global _EPHEMERAL_FALLBACK_KEY
    key_file: Path = settings.resolved_data_dir / "agent-signing.key"
    try:
        key_file.parent.mkdir(parents=True, exist_ok=True)
        if key_file.exists():
            raw = key_file.read_text(encoding="utf-8").strip()
            if raw.startswith("dpapi:") and os.name == "nt":
                try:
                    return _dpapi_unprotect(raw[len("dpapi:") :]).encode("utf-8")
                except Exception:
                    pass
            elif raw:
                return raw.encode("utf-8")

        new_secret = secrets.token_hex(32)
        if os.name == "nt":
            try:
                encoded = "dpapi:" + _dpapi_protect(new_secret)
                key_file.write_text(encoded, encoding="utf-8")
                return new_secret.encode("utf-8")
            except Exception:
                pass
        key_file.write_text(new_secret, encoding="utf-8")
        try:
            os.chmod(key_file, 0o600)
        except OSError:
            pass
        return new_secret.encode("utf-8")
    except OSError:
        if _EPHEMERAL_FALLBACK_KEY is None:
            _EPHEMERAL_FALLBACK_KEY = secrets.token_hex(32)
        return _EPHEMERAL_FALLBACK_KEY.encode("utf-8")


def reset_cached_signing_key_for_tests() -> None:
    global _EPHEMERAL_FALLBACK_KEY
    _EPHEMERAL_FALLBACK_KEY = None


def is_loopback_client(host: Optional[str]) -> bool:
    if not host:
        return True
    low = host.strip().lower()
    if low in {"testclient", "testserver", "localhost", "127.0.0.1", "::1"}:
        return True
    try:
        return ipaddress.ip_address(low).is_loopback
    except ValueError:
        return False


def is_origin_allowed(origin: Optional[str]) -> bool:
    """Validate HTTP/WebSocket Origin headers against explicitly allowed origins (no wildcards)."""
    if not origin or origin == "null":
        # Non-browser native desktop / Electron file:// requests (null) are allowed on loopback when authenticated
        return True
    clean = origin.strip().rstrip("/")
    parsed = urlparse(clean)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return False
    allowed = {o.lower() for o in settings.effective_cors_origins}
    return clean.lower() in allowed


def issue_paired_tokens(
    db: Session,
    device: PairedDevice,
    *,
    previous_session: Optional[PairedSession] = None,
) -> Dict[str, Any]:
    """Mint a short-lived HS256 JWT access token + opaque rotated refresh token + CSRF token."""
    now = datetime.now(timezone.utc)
    access_ttl = max(60, settings.access_token_ttl_seconds)
    refresh_ttl = max(300, settings.refresh_token_ttl_seconds)
    expires_at = now + timedelta(seconds=access_ttl)
    refresh_expires_at = now + timedelta(seconds=refresh_ttl)

    if previous_session is not None:
        previous_session.revoked = True
        previous_session.revoked_at = now

    jti = secrets.token_urlsafe(24)
    raw_refresh = secrets.token_urlsafe(32)
    raw_csrf = secrets.token_urlsafe(24)

    session_row = PairedSession(
        device_pk=device.id,
        session_jti=jti,
        refresh_token_hash=hash_secret(raw_refresh),
        csrf_token_hash=hash_secret(raw_csrf),
        expires_at=expires_at,
        refresh_expires_at=refresh_expires_at,
        revoked=False,
        created_at=now,
        last_used_at=now,
    )
    db.add(session_row)
    device.last_active_at = now
    db.commit()
    db.refresh(session_row)

    payload = {
        "sub": device.device_id,
        "jti": jti,
        "name": device.device_name,
        "scopes": list(device.allowed_scopes or []),
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    access_token = jwt.encode(payload, get_signing_key(), algorithm="HS256")
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": access_ttl,
        "expires_at": expires_at.isoformat(),
        "refresh_token": raw_refresh,
        "csrf_token": raw_csrf,
        "refresh_expires_at": refresh_expires_at,
        "session_jti": jti,
        "device": device,
    }


def verify_access_token(db: Session, token: str) -> AuthPrincipal:
    """Decode JWT, verify non-revoked session + live device scopes, and return AuthPrincipal."""
    try:
        decoded = jwt.decode(token, get_signing_key(), algorithms=["HS256"])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(status_code=401, detail="Session token has expired. Refresh or re-pair your device.") from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=401, detail="Invalid session authentication token.") from exc

    jti = decoded.get("jti")
    sub = decoded.get("sub")
    if not jti or not sub:
        raise HTTPException(status_code=401, detail="Malformed session claims.")

    session_row = db.execute(
        select(PairedSession).where(PairedSession.session_jti == str(jti)).limit(1)
    ).scalar_one_or_none()
    if session_row is None or session_row.revoked:
        raise HTTPException(status_code=401, detail="Paired session has been revoked.")

    now = datetime.now(timezone.utc)
    exp = session_row.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if now >= exp:
        raise HTTPException(status_code=401, detail="Paired session expired.")

    device = db.get(PairedDevice, session_row.device_pk)
    if device is None or device.status != "active" or device.device_id != sub:
        raise HTTPException(status_code=401, detail="Paired device access has been revoked.")

    session_row.last_used_at = now
    device.last_active_at = now
    db.commit()

    return AuthPrincipal(
        kind="paired_web",
        device_id=device.device_id,
        device_name=device.device_name,
        session_jti=session_row.session_jti,
        scopes=set(device.allowed_scopes or []),
        is_desktop=False,
        client_context="remote_web",
    )


def _extract_bearer(auth_header: Optional[str]) -> Optional[str]:
    if not auth_header:
        return None
    parts = auth_header.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
        return parts[1].strip()
    return None


def authenticate_request(request: Request, db: Session) -> AuthPrincipal:
    """Resolve authenticated desktop, paired web, or trusted dev loopback principal."""
    desktop_hdr = request.headers.get("X-DevStation-Desktop-Token")
    bearer = _extract_bearer(request.headers.get("Authorization"))
    origin = request.headers.get("Origin")
    client_host = request.client.host if request.client else None
    client_mode_hdr = (request.headers.get("X-DevStation-Client") or "").strip().lower()

    if not is_origin_allowed(origin):
        raise HTTPException(status_code=403, detail=f"Origin '{origin}' is not permitted by agent security policy.")

    # 1. Valid desktop internal token (Electron main process -> agent loopback)
    if desktop_hdr:
        if settings.desktop_token and constant_time_equals(desktop_hdr, settings.desktop_token) and is_loopback_client(client_host):
            return AuthPrincipal(
                kind="desktop",
                device_id="desktop-local",
                device_name="DevStation Desktop",
                session_jti=None,
                scopes={"*"},
                is_desktop=True,
                client_context="local_desktop",
            )
        raise HTTPException(status_code=401, detail="Invalid desktop authentication token.")

    # 2. Paired web session Bearer token
    if bearer:
        return verify_access_token(db, bearer)

    # 3. Unauthenticated request handling (Fail closed in strict/web/LAN modes)
    is_remote_client = not is_loopback_client(client_host)
    is_explicit_web_client = client_mode_hdr == "web"
    is_browser_origin = bool(origin and origin != "null")

    if settings.require_auth or is_remote_client or is_explicit_web_client:
        raise HTTPException(
            status_code=401,
            detail="Authentication required. Pair your browser with DevStation Desktop first.",
        )

    # Local development / isolated pytest fallback on loopback when require_auth is False
    if is_browser_origin and settings.env == "production":
        raise HTTPException(status_code=401, detail="Production browser access requires device pairing.")

    return AuthPrincipal(
        kind="local_dev",
        device_id="local-dev",
        device_name="Local Loopback Dev",
        session_jti=None,
        scopes={"*"},
        is_desktop=True,
        client_context="local_desktop",
    )


def sanitize_allowed_origins(origins: List[str]) -> List[str]:
    """Validate and normalize origin strings, rejecting wildcards and invalid schemes."""
    cleaned: List[str] = []
    for raw in origins:
        val = str(raw or "").strip().rstrip("/")
        if not val:
            continue
        if val == "*":
            raise HTTPException(status_code=422, detail="Wildcard '*' CORS origins are forbidden.")
        if val != "null":
            parsed = urlparse(val)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise HTTPException(status_code=422, detail=f"Invalid origin URL: '{raw}'.")
        if val not in cleaned:
            cleaned.append(val)
    return cleaned


def load_persisted_network_settings(db: Session) -> None:
    """Restore persisted Network & Auth Policy settings from SQLite AppSetting."""
    row = db.execute(
        select(AppSetting).where(AppSetting.key == NETWORK_POLICY_SETTING_KEY).limit(1)
    ).scalar_one_or_none()
    if row is None or not row.value:
        return
    try:
        data = json.loads(row.value)
    except ValueError:
        return
    if not isinstance(data, dict):
        return

    if isinstance(data.get("lan_enabled"), bool):
        settings.lan_enabled = data["lan_enabled"]

    # Packaged desktop or explicit production policy must never weaken require_auth downward
    env_require_auth = (os.environ.get("DEVSTATION_REQUIRE_AUTH") or "").strip().lower()
    if isinstance(data.get("require_auth"), bool):
        if env_require_auth == "true":
            settings.require_auth = True
        else:
            settings.require_auth = data["require_auth"]

    if isinstance(data.get("allowed_web_origins"), list):
        try:
            settings.allowed_web_origins = sanitize_allowed_origins(data["allowed_web_origins"])
        except HTTPException:
            pass


def save_persisted_network_settings(
    db: Session,
    *,
    lan_enabled: Optional[bool] = None,
    require_auth: Optional[bool] = None,
    allowed_web_origins: Optional[List[str]] = None,
) -> None:
    """Update live runtime network policy and persist it cleanly to SQLite."""
    if lan_enabled is not None:
        settings.lan_enabled = bool(lan_enabled)
    if require_auth is not None:
        settings.require_auth = bool(require_auth)
    if allowed_web_origins is not None:
        settings.allowed_web_origins = sanitize_allowed_origins(allowed_web_origins)

    payload = json.dumps(
        {
            "lan_enabled": settings.lan_enabled,
            "require_auth": settings.require_auth,
            "allowed_web_origins": settings.allowed_web_origins,
        }
    )
    row = db.execute(
        select(AppSetting).where(AppSetting.key == NETWORK_POLICY_SETTING_KEY).limit(1)
    ).scalar_one_or_none()
    if row is None:
        row = AppSetting(
            key=NETWORK_POLICY_SETTING_KEY,
            value=payload,
            category="security",
        )
        db.add(row)
    else:
        row.value = payload
    db.commit()


def enforce_http_policy(request: Request) -> Optional[AuthPrincipal]:
    """Enforce authentication, origin validation, desktop-only restrictions, and capability scopes."""
    allow_anon, required_scope, desktop_only = resolve_required_policy(request.method, request.url.path)

    # Even unauthenticated endpoints validate Origin header to reject untrusted cross-site probing
    origin = request.headers.get("Origin")
    if not is_origin_allowed(origin):
        raise HTTPException(status_code=403, detail=f"Origin '{origin}' rejected.")

    if allow_anon:
        # Optional resolution if credentials are supplied (e.g. /health or caller checks)
        if request.headers.get("Authorization") or request.headers.get("X-DevStation-Desktop-Token"):
            with get_session_factory()() as db:
                try:
                    return authenticate_request(request, db)
                except HTTPException:
                    return None
        return None

    with get_session_factory()() as db:
        principal = authenticate_request(request, db)

    if desktop_only and not principal.is_desktop:
        raise HTTPException(
            status_code=403,
            detail="This administrative operation is restricted to the local DevStation Desktop application.",
        )

    if required_scope and "*" not in principal.scopes and required_scope not in principal.scopes:
        raise HTTPException(
            status_code=403,
            detail=f"Permission denied: missing required scope '{required_scope}'.",
        )

    request.state.principal = principal
    return principal


def authenticate_websocket(websocket: WebSocket, initial_auth_token: Optional[str] = None) -> AuthPrincipal:
    """Validate Origin and authenticate WebSocket via desktop token, header, or auth frame (never URL query)."""
    origin = websocket.headers.get("origin")
    if not is_origin_allowed(origin):
        raise HTTPException(status_code=403, detail="WebSocket origin rejected.")

    # Reject legacy query-parameter token leaks explicitly
    if "token" in websocket.query_params or "access_token" in websocket.query_params:
        raise HTTPException(status_code=403, detail="Tokens in WebSocket URLs are forbidden.")

    client_host = websocket.client.host if websocket.client else None
    desktop_hdr = websocket.headers.get("x-devstation-desktop-token")
    if desktop_hdr and settings.desktop_token and constant_time_equals(desktop_hdr, settings.desktop_token) and is_loopback_client(client_host):
        return AuthPrincipal(
            kind="desktop",
            device_id="desktop-local",
            device_name="DevStation Desktop",
            session_jti=None,
            scopes={"*"},
            is_desktop=True,
            client_context="local_desktop",
        )

    token = initial_auth_token or _extract_bearer(websocket.headers.get("authorization"))
    if token:
        with get_session_factory()() as db:
            return verify_access_token(db, token)

    client_mode_hdr = (websocket.headers.get("x-devstation-client") or "").strip().lower()
    if settings.require_auth or not is_loopback_client(client_host) or client_mode_hdr == "web":
        raise HTTPException(status_code=401, detail="WebSocket authentication required.")

    return AuthPrincipal(
        kind="local_dev",
        device_id="local-dev",
        device_name="Local Loopback Dev",
        session_jti=None,
        scopes={"*"},
        is_desktop=True,
        client_context="local_desktop",
    )


def sanitize_allowed_origins(origins: List[str]) -> List[str]:
    """Validate and normalize origin strings, rejecting wildcards and invalid schemes."""
    cleaned: List[str] = []
    for raw in origins:
        val = str(raw or "").strip().rstrip("/")
        if not val:
            continue
        if val == "*":
            raise HTTPException(status_code=422, detail="Wildcard '*' CORS origins are forbidden.")
        if val != "null":
            parsed = urlparse(val)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise HTTPException(status_code=422, detail=f"Invalid origin URL: '{raw}'.")
        if val not in cleaned:
            cleaned.append(val)
    return cleaned


def load_persisted_network_settings(db: Session) -> None:
    """Restore persisted Network & Auth Policy settings from SQLite AppSetting."""
    row = db.execute(
        select(AppSetting).where(AppSetting.key == NETWORK_POLICY_SETTING_KEY).limit(1)
    ).scalar_one_or_none()
    if row is None or not row.value:
        return
    try:
        data = json.loads(row.value)
    except ValueError:
        return
    if not isinstance(data, dict):
        return

    if isinstance(data.get("lan_enabled"), bool):
        settings.lan_enabled = data["lan_enabled"]

    # Packaged desktop or explicit production policy must never weaken require_auth downward
    env_require_auth = (os.environ.get("DEVSTATION_REQUIRE_AUTH") or "").strip().lower()
    if isinstance(data.get("require_auth"), bool):
        if env_require_auth == "true":
            settings.require_auth = True
        else:
            settings.require_auth = data["require_auth"]

    if isinstance(data.get("allowed_web_origins"), list):
        try:
            settings.allowed_web_origins = sanitize_allowed_origins(data["allowed_web_origins"])
        except HTTPException:
            pass


def save_persisted_network_settings(
    db: Session,
    *,
    lan_enabled: Optional[bool] = None,
    require_auth: Optional[bool] = None,
    allowed_web_origins: Optional[List[str]] = None,
) -> None:
    """Update live runtime network policy and persist it cleanly to SQLite."""
    if lan_enabled is not None:
        settings.lan_enabled = bool(lan_enabled)
    if require_auth is not None:
        settings.require_auth = bool(require_auth)
    if allowed_web_origins is not None:
        settings.allowed_web_origins = sanitize_allowed_origins(allowed_web_origins)

    payload = json.dumps(
        {
            "lan_enabled": settings.lan_enabled,
            "require_auth": settings.require_auth,
            "allowed_web_origins": settings.allowed_web_origins,
        }
    )
    row = db.execute(
        select(AppSetting).where(AppSetting.key == NETWORK_POLICY_SETTING_KEY).limit(1)
    ).scalar_one_or_none()
    if row is None:
        row = AppSetting(
            key=NETWORK_POLICY_SETTING_KEY,
            value=payload,
            category="security",
        )
        db.add(row)
    else:
        row.value = payload
    db.commit()
