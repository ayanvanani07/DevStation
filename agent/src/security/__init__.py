"""Phase 14 security, pairing, auth, and scope enforcement subsystem."""

from src.security.auth_service import (
    AuthPrincipal,
    authenticate_websocket,
    enforce_http_policy,
)
from src.security.scopes import IMPLEMENTED_SCOPES

__all__ = [
    "AuthPrincipal",
    "IMPLEMENTED_SCOPES",
    "authenticate_websocket",
    "enforce_http_policy",
]
