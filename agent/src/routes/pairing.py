"""FastAPI routes for Phase 14 browser-to-agent pairing."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, Header, Request, Response
from sqlalchemy.orm import Session

from config import settings
from database.connection import get_db
from src.security import pairing_service
from src.security.auth_service import CSRF_COOKIE_NAME, REFRESH_COOKIE_NAME
from src.security.schemas import (
    PairingApproveRequest,
    PairingChallengeSummarySchema,
    PairingExchangeRequest,
    PairingInitiateRequest,
    PairingInitiateResponse,
    PairingRequestPayload,
    PairingRequestResponse,
    TokenSessionResponse,
)

router = APIRouter(prefix="/pairing", tags=["pairing"])


@router.post("/initiate", response_model=PairingInitiateResponse)
def initiate_pairing(
    payload: PairingInitiateRequest = PairingInitiateRequest(),
    db: Session = Depends(get_db),
) -> PairingInitiateResponse:
    return pairing_service.initiate_pairing(db, payload)


@router.post("/request", response_model=PairingRequestResponse)
def request_pairing(
    payload: PairingRequestPayload,
    request: Request,
    db: Session = Depends(get_db),
) -> PairingRequestResponse:
    client_host = request.client.host if request.client else "unknown"
    return pairing_service.request_pairing(
        db,
        payload,
        client_host=client_host,
        client_origin=request.headers.get("Origin"),
        user_agent=request.headers.get("User-Agent"),
    )


@router.get("/status/{challenge_id}", response_model=PairingChallengeSummarySchema)
def get_pairing_status(
    challenge_id: str,
    x_pairing_claim_secret: str = Header(default="", alias="X-Pairing-Claim-Secret"),
    db: Session = Depends(get_db),
) -> PairingChallengeSummarySchema:
    return pairing_service.get_pairing_status(db, challenge_id, x_pairing_claim_secret)


@router.get("/pending", response_model=List[PairingChallengeSummarySchema])
def list_pending_challenges(db: Session = Depends(get_db)) -> List[PairingChallengeSummarySchema]:
    return pairing_service.list_pending_challenges(db)


@router.post("/approve/{challenge_id}", response_model=PairingChallengeSummarySchema)
def approve_pairing(
    challenge_id: str,
    payload: PairingApproveRequest,
    db: Session = Depends(get_db),
) -> PairingChallengeSummarySchema:
    return pairing_service.approve_pairing(db, challenge_id, payload)


@router.post("/reject/{challenge_id}", response_model=PairingChallengeSummarySchema)
def reject_pairing(
    challenge_id: str,
    db: Session = Depends(get_db),
) -> PairingChallengeSummarySchema:
    return pairing_service.reject_pairing(db, challenge_id)


@router.post("/exchange", response_model=TokenSessionResponse)
def exchange_pairing(
    payload: PairingExchangeRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenSessionResponse:
    result = pairing_service.exchange_pairing_for_tokens(db, payload)
    is_https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
    samesite_mode = "none" if is_https else "lax"

    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=result["refresh_token"],
        httponly=True,
        secure=is_https,
        samesite=samesite_mode,
        max_age=settings.refresh_token_ttl_seconds,
        path="/api/v1/auth",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=result["csrf_token"],
        httponly=False,
        secure=is_https,
        samesite=samesite_mode,
        max_age=settings.refresh_token_ttl_seconds,
        path="/",
    )
    return result["token_data"]
