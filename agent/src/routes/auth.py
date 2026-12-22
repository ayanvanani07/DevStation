"""FastAPI routes for Phase 14 paired authentication, token refresh, CSRF validation, and logout."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from config import settings
from database.connection import get_db
from src.models.security import PairedDevice, PairedSession
from src.security.auth_service import (
    CSRF_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    authenticate_request,
    constant_time_equals,
    hash_secret,
    issue_paired_tokens,
)
from src.security.pairing_service import device_to_schema
from src.security.schemas import AuthSessionInfoResponse, TokenSessionResponse

router = APIRouter(prefix="/auth", tags=["auth"])


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


@router.get("/session", response_model=AuthSessionInfoResponse)
def get_current_session(
    request: Request,
    db: Session = Depends(get_db),
) -> AuthSessionInfoResponse:
    principal = getattr(request.state, "principal", None) or authenticate_request(request, db)
    return AuthSessionInfoResponse(
        authenticated=True,
        kind=principal.kind,
        device_id=principal.device_id,
        device_name=principal.device_name,
        is_desktop=principal.is_desktop,
        client_context=principal.client_context,
        scopes=sorted(principal.scopes),
    )


@router.post("/refresh", response_model=TokenSessionResponse)
def refresh_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenSessionResponse:
    refresh_cookie = request.cookies.get(REFRESH_COOKIE_NAME)
    csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME)
    csrf_header = request.headers.get("X-CSRF-Token")

    if not refresh_cookie:
        raise HTTPException(status_code=401, detail="Missing HTTP-only refresh session cookie.")

    # Double-submit CSRF verification whenever CSRF cookie is present (standard browser cookie security)
    if not csrf_cookie or not csrf_header or not constant_time_equals(csrf_cookie, csrf_header):
        raise HTTPException(status_code=403, detail="CSRF verification failed for session refresh.")

    session_row = db.execute(
        select(PairedSession)
        .where(PairedSession.refresh_token_hash == hash_secret(refresh_cookie))
        .limit(1)
    ).scalar_one_or_none()
    if session_row is None or session_row.revoked:
        raise HTTPException(status_code=401, detail="Refresh session invalidated or unknown.")

    now = datetime.now(timezone.utc)
    if _ensure_utc(session_row.refresh_expires_at) <= now:
        raise HTTPException(status_code=401, detail="Refresh session expired. Please re-pair device.")

    device = db.get(PairedDevice, session_row.device_pk)
    if device is None or device.status != "active":
        raise HTTPException(status_code=401, detail="Paired device access has been revoked.")

    issued = issue_paired_tokens(db, device, previous_session=session_row)
    is_https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
    samesite_mode = "none" if is_https else "lax"

    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=issued["refresh_token"],
        httponly=True,
        secure=is_https,
        samesite=samesite_mode,
        max_age=settings.refresh_token_ttl_seconds,
        path="/api/v1/auth",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=issued["csrf_token"],
        httponly=False,
        secure=is_https,
        samesite=samesite_mode,
        max_age=settings.refresh_token_ttl_seconds,
        path="/",
    )
    return TokenSessionResponse(
        access_token=issued["access_token"],
        expires_in=issued["expires_in"],
        expires_at=issued["expires_at"],
        csrf_token=issued["csrf_token"],
        device=device_to_schema(device),
    )


@router.post("/logout")
def logout_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict:
    refresh_cookie = request.cookies.get(REFRESH_COOKIE_NAME)
    if refresh_cookie:
        sess = db.execute(
            select(PairedSession).where(PairedSession.refresh_token_hash == hash_secret(refresh_cookie)).limit(1)
        ).scalar_one_or_none()
        if sess is not None and not sess.revoked:
            sess.revoked = True
            sess.revoked_at = datetime.now(timezone.utc)
            db.commit()

    response.delete_cookie(REFRESH_COOKIE_NAME, path="/api/v1/auth")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/")
    return {"logged_out": True}
