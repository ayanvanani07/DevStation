"""Cryptographic browser-to-agent pairing workflow and device lifecycle service."""

from __future__ import annotations

import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Deque, Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from config import settings
from src.core.ws_events import ws_event_hub
from src.models.monitoring import ActivityEvent
from src.models.security import PairedDevice, PairedSession, PairingChallenge
from src.security.auth_service import hash_secret, issue_paired_tokens
from src.security.schemas import (
    DeviceScopesUpdateRequest,
    PairedDeviceSchema,
    PairingApproveRequest,
    PairingChallengeSummarySchema,
    PairingExchangeRequest,
    PairingInitiateRequest,
    PairingInitiateResponse,
    PairingRequestPayload,
    PairingRequestResponse,
    TokenSessionResponse,
)
from src.security.scopes import DEFAULT_SAFE_WEB_SCOPES, validate_requested_scopes

_PAIRING_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_RATE_LOCK = threading.Lock()
_REQUEST_BUCKETS: Dict[str, Deque[float]] = defaultdict(deque)
_MAX_ATTEMPTS_PER_MINUTE = 8


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _check_rate_limit(client_key: str) -> None:
    now = time.monotonic()
    cutoff = now - 60.0
    with _RATE_LOCK:
        bucket = _REQUEST_BUCKETS[client_key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= _MAX_ATTEMPTS_PER_MINUTE:
            raise HTTPException(
                status_code=429,
                detail="Too many pairing attempts from this client. Please wait 60 seconds and generate a new code.",
            )
        bucket.append(now)


def reset_pairing_rate_limits() -> None:
    with _RATE_LOCK:
        _REQUEST_BUCKETS.clear()


def _normalize_pairing_code(raw: str) -> str:
    return "".join(ch for ch in raw.upper() if ch.isalnum())


def _generate_display_code() -> str:
    chars = "".join(secrets.choice(_PAIRING_ALPHABET) for _ in range(8))
    return f"{chars[:4]}-{chars[4:]}"


def device_to_schema(row: PairedDevice) -> PairedDeviceSchema:
    return PairedDeviceSchema(
        id=row.id,
        device_id=row.device_id,
        device_name=row.device_name,
        client_origin=row.client_origin,
        user_agent=row.user_agent,
        allowed_scopes=list(row.allowed_scopes or []),
        status=row.status,
        paired_at=row.paired_at,
        last_active_at=row.last_active_at,
        revoked_at=row.revoked_at,
    )


def _challenge_to_summary(row: PairingChallenge) -> PairingChallengeSummarySchema:
    return PairingChallengeSummarySchema(
        challenge_id=row.challenge_id,
        status=row.status,
        device_name=row.device_name,
        device_id=row.device_id,
        client_origin=row.client_origin,
        user_agent=row.user_agent,
        requested_scopes=list(row.requested_scopes or []),
        approved_scopes=list(row.approved_scopes) if row.approved_scopes is not None else None,
        expires_at=row.expires_at,
        created_at=row.created_at,
    )


def initiate_pairing(db: Session, payload: PairingInitiateRequest) -> PairingInitiateResponse:
    """Desktop creates a fresh single-use short-lived pairing code (only SHA-256 hash saved)."""
    now = datetime.now(timezone.utc)
    ttl = payload.expires_in_seconds or settings.pairing_code_ttl_seconds
    code = _generate_display_code()
    normalized = _normalize_pairing_code(code)
    challenge_id = secrets.token_urlsafe(12)
    expires_at = now + timedelta(seconds=ttl)

    row = PairingChallenge(
        challenge_id=challenge_id,
        code_hash=hash_secret(normalized),
        status="pending",
        requested_scopes=[],
        expires_at=expires_at,
        created_at=now,
    )
    db.add(row)
    db.commit()
    return PairingInitiateResponse(
        challenge_id=challenge_id,
        pairing_code=code,
        expires_at=expires_at,
        expires_in_seconds=ttl,
    )


def request_pairing(
    db: Session,
    payload: PairingRequestPayload,
    *,
    client_host: str,
    client_origin: Optional[str],
    user_agent: Optional[str],
) -> PairingRequestResponse:
    """Web client claims an active pairing code; requires desktop approval before token issuance."""
    _check_rate_limit(client_host or "unknown")
    now = datetime.now(timezone.utc)

    normalized_code = _normalize_pairing_code(payload.pairing_code)
    if len(normalized_code) < 6:
        raise HTTPException(status_code=400, detail="Invalid pairing code format.")

    requested = payload.requested_scopes or list(DEFAULT_SAFE_WEB_SCOPES)
    try:
        validated_scopes = validate_requested_scopes(requested)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    row = db.execute(
        select(PairingChallenge).where(PairingChallenge.code_hash == hash_secret(normalized_code)).limit(1)
    ).scalar_one_or_none()

    if row is None:
        # Track failed guesses against any open pending challenges to lock brute-forcing
        pending_rows = db.execute(
            select(PairingChallenge).where(PairingChallenge.status == "pending")
        ).scalars().all()
        for open_ch in pending_rows:
            open_ch.attempt_count += 1
            if open_ch.attempt_count >= 5:
                open_ch.status = "expired"
        db.commit()
        raise HTTPException(status_code=400, detail="Invalid or expired pairing code.")

    if _ensure_utc(row.expires_at) <= now:
        row.status = "expired"
        db.commit()
        raise HTTPException(status_code=410, detail="Pairing code has expired. Generate a new code on Desktop.")

    if row.status != "pending":
        raise HTTPException(status_code=409, detail="Pairing code has already been claimed or used.")

    claim_secret = secrets.token_urlsafe(24)
    row.claim_secret_hash = hash_secret(claim_secret)
    row.status = "awaiting_approval"
    row.device_name = payload.device_name.strip()
    row.device_id = payload.device_id.strip()
    row.client_origin = client_origin
    row.user_agent = (user_agent or "")[:280]
    row.requested_scopes = validated_scopes
    db.commit()
    db.refresh(row)

    ws_event_hub.publish(
        "pairing.requested",
        {"challenge": _challenge_to_summary(row).model_dump(mode="json")},
    )

    return PairingRequestResponse(
        challenge_id=row.challenge_id,
        claim_secret=claim_secret,
        status=row.status,
        expires_at=row.expires_at,
        requested_scopes=validated_scopes,
    )


def get_pairing_status(db: Session, challenge_id: str, claim_secret: str) -> PairingChallengeSummarySchema:
    if not claim_secret:
        raise HTTPException(status_code=401, detail="X-Pairing-Claim-Secret header is required.")
    row = db.execute(
        select(PairingChallenge).where(PairingChallenge.challenge_id == challenge_id).limit(1)
    ).scalar_one_or_none()
    if row is None or not row.claim_secret_hash or row.claim_secret_hash != hash_secret(claim_secret):
        raise HTTPException(status_code=404, detail="Pairing challenge not found or unauthorized.")

    now = datetime.now(timezone.utc)
    if row.status in {"pending", "awaiting_approval", "approved"} and _ensure_utc(row.expires_at) <= now:
        row.status = "expired"
        db.commit()
        db.refresh(row)

    return _challenge_to_summary(row)


def list_pending_challenges(db: Session) -> List[PairingChallengeSummarySchema]:
    now = datetime.now(timezone.utc)
    rows = db.execute(
        select(PairingChallenge)
        .where(PairingChallenge.status.in_(["pending", "awaiting_approval", "approved"]))
        .order_by(desc(PairingChallenge.created_at))
    ).scalars().all()

    active: List[PairingChallengeSummarySchema] = []
    dirty = False
    for r in rows:
        if _ensure_utc(r.expires_at) <= now:
            r.status = "expired"
            dirty = True
        else:
            active.append(_challenge_to_summary(r))
    if dirty:
        db.commit()
    return active


def approve_pairing(
    db: Session, challenge_id: str, payload: PairingApproveRequest
) -> PairingChallengeSummarySchema:
    now = datetime.now(timezone.utc)
    row = db.execute(
        select(PairingChallenge).where(PairingChallenge.challenge_id == challenge_id).limit(1)
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Pairing challenge not found.")
    if _ensure_utc(row.expires_at) <= now:
        row.status = "expired"
        db.commit()
        raise HTTPException(status_code=410, detail="Pairing challenge has expired.")
    if row.status != "awaiting_approval":
        raise HTTPException(status_code=409, detail=f"Challenge cannot be approved from state '{row.status}'.")

    scopes_to_grant = (
        payload.approved_scopes
        if payload.approved_scopes is not None
        else list(row.requested_scopes or [])
    )
    try:
        validated = validate_requested_scopes(scopes_to_grant)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    row.approved_scopes = validated
    row.status = "approved"
    row.approved_at = now
    db.commit()
    db.refresh(row)

    ws_event_hub.publish(
        "pairing.updated",
        {"challenge": _challenge_to_summary(row).model_dump(mode="json")},
    )
    return _challenge_to_summary(row)


def reject_pairing(db: Session, challenge_id: str) -> PairingChallengeSummarySchema:
    row = db.execute(
        select(PairingChallenge).where(PairingChallenge.challenge_id == challenge_id).limit(1)
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Pairing challenge not found.")
    if row.status == "completed":
        raise HTTPException(status_code=409, detail="Pairing challenge was already completed.")
    row.status = "rejected"
    db.commit()
    db.refresh(row)
    ws_event_hub.publish(
        "pairing.updated",
        {"challenge": _challenge_to_summary(row).model_dump(mode="json")},
    )
    return _challenge_to_summary(row)


def exchange_pairing_for_tokens(
    db: Session, payload: PairingExchangeRequest
) -> Dict[str, object]:
    """Single-use atomic token exchange once desktop explicitly approved the pairing challenge."""
    now = datetime.now(timezone.utc)
    row = db.execute(
        select(PairingChallenge).where(PairingChallenge.challenge_id == payload.challenge_id).limit(1)
    ).scalar_one_or_none()
    if row is None or not row.claim_secret_hash or row.claim_secret_hash != hash_secret(payload.claim_secret):
        raise HTTPException(status_code=401, detail="Invalid pairing claim credentials.")
    if _ensure_utc(row.expires_at) <= now:
        row.status = "expired"
        db.commit()
        raise HTTPException(status_code=410, detail="Pairing challenge expired before token exchange.")
    if row.status != "approved":
        raise HTTPException(
            status_code=409,
            detail=f"Desktop approval is required before token exchange (current status: {row.status}).",
        )

    # Single-use invalidation immediately upon exchange
    row.status = "completed"
    row.completed_at = now

    device = db.execute(
        select(PairedDevice).where(PairedDevice.device_id == str(row.device_id)).limit(1)
    ).scalar_one_or_none()
    granted = list(row.approved_scopes or [])
    if device is None:
        device = PairedDevice(
            device_id=str(row.device_id),
            device_name=str(row.device_name or "Paired Web Browser"),
            client_origin=row.client_origin,
            user_agent=row.user_agent,
            allowed_scopes=granted,
            status="active",
            paired_at=now,
            last_active_at=now,
        )
        db.add(device)
    else:
        device.device_name = str(row.device_name or device.device_name)
        device.client_origin = row.client_origin
        device.user_agent = row.user_agent
        device.allowed_scopes = granted
        device.status = "active"
        device.revoked_at = None
        device.last_active_at = now

    db.add(
        ActivityEvent(
            source_module="security",
            event_type="security.device.paired",
            severity="info",
            title=f"Paired device: {device.device_name}",
            message=f"Authorized web client ({device.client_origin or 'loopback'}) with {len(granted)} permission scope(s).",
            entity_type="paired_device",
            entity_id=device.device_id,
            status="active",
            details={"scopes": granted},
        )
    )
    db.commit()
    db.refresh(device)

    issued = issue_paired_tokens(db, device)
    return {
        "token_data": TokenSessionResponse(
            access_token=issued["access_token"],
            expires_in=issued["expires_in"],
            expires_at=issued["expires_at"],
            csrf_token=issued["csrf_token"],
            device=device_to_schema(device),
        ),
        "refresh_token": issued["refresh_token"],
        "csrf_token": issued["csrf_token"],
        "refresh_expires_at": issued["refresh_expires_at"],
    }


def list_paired_devices(db: Session) -> List[PairedDeviceSchema]:
    rows = db.execute(select(PairedDevice).order_by(desc(PairedDevice.paired_at))).scalars().all()
    return [device_to_schema(r) for r in rows]


def update_paired_device_scopes(
    db: Session, device_id: str, payload: DeviceScopesUpdateRequest
) -> PairedDeviceSchema:
    device = db.execute(
        select(PairedDevice).where(PairedDevice.device_id == device_id).limit(1)
    ).scalar_one_or_none()
    if device is None:
        raise HTTPException(status_code=404, detail="Paired device not found.")
    try:
        validated = validate_requested_scopes(payload.allowed_scopes)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    device.allowed_scopes = validated
    db.add(
        ActivityEvent(
            source_module="security",
            event_type="security.device.scopes_updated",
            severity="info",
            title=f"Updated permissions for {device.device_name}",
            message=f"Granted scopes updated ({len(validated)} active).",
            entity_type="paired_device",
            entity_id=device.device_id,
            status="updated",
            details={"scopes": validated},
        )
    )
    db.commit()
    db.refresh(device)
    return device_to_schema(device)


def revoke_paired_device(db: Session, device_id: str) -> PairedDeviceSchema:
    now = datetime.now(timezone.utc)
    device = db.execute(
        select(PairedDevice).where(PairedDevice.device_id == device_id).limit(1)
    ).scalar_one_or_none()
    if device is None:
        raise HTTPException(status_code=404, detail="Paired device not found.")

    device.status = "revoked"
    device.revoked_at = now

    sessions = db.execute(
        select(PairedSession).where(PairedSession.device_pk == device.id, PairedSession.revoked.is_(False))
    ).scalars().all()
    for sess in sessions:
        sess.revoked = True
        sess.revoked_at = now

    db.add(
        ActivityEvent(
            source_module="security",
            event_type="security.device.revoked",
            severity="warning",
            title=f"Revoked device: {device.device_name}",
            message="Invalidated paired device sessions and closed active WebSocket streams.",
            entity_type="paired_device",
            entity_id=device.device_id,
            status="revoked",
            details={"sessions_revoked": len(sessions)},
        )
    )
    db.commit()
    db.refresh(device)

    ws_event_hub.disconnect_device(device.device_id)
    ws_event_hub.publish("security.device_revoked", {"device_id": device.device_id})
    return device_to_schema(device)
