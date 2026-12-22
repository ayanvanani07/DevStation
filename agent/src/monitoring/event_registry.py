"""Structured event sanitization and ActivityEvent persistence helpers."""

from __future__ import annotations

import re
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from src.core.ws_events import ws_event_hub
from src.models.monitoring import ActivityEvent

_SENSITIVE_VALUE_PATTERNS = [
    re.compile(r"(Bearer\s+)[^\s]+", re.IGNORECASE),
    re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://[^:/@\s]+:)([^@\s]+)(@)"),
    re.compile(r"((?:token|password|passwd|secret|api_key|apikey)\s*[=:]\s*)([^\s,;]+)", re.IGNORECASE),
]


def redact_text(value: str) -> str:
    text = str(value or "")
    text = _SENSITIVE_VALUE_PATTERNS[0].sub(r"\1[REDACTED]", text)
    text = _SENSITIVE_VALUE_PATTERNS[1].sub(r"\1[REDACTED]\3", text)
    text = _SENSITIVE_VALUE_PATTERNS[2].sub(r"\1[REDACTED]", text)
    return text


def sanitize_details(payload: Optional[Dict[str, Any]], depth: int = 0) -> Dict[str, Any]:
    """Recursively strip/redact secret keys and credential patterns from JSON event metadata."""
    if not payload or depth > 4:
        return {}
    cleaned: Dict[str, Any] = {}
    for key, val in payload.items():
        str_key = str(key)
        if any(
            tok in str_key.lower()
            for tok in (
                "password",
                "passwd",
                "secret",
                "token",
                "auth",
                "cookie",
                "credential",
                "apikey",
                "api_key",
                "private_key",
                "passphrase",
            )
        ):
            cleaned[str_key] = "[REDACTED]"
            continue
        if isinstance(val, dict):
            cleaned[str_key] = sanitize_details(val, depth + 1)
        elif isinstance(val, list):
            cleaned[str_key] = [
                sanitize_details(item, depth + 1)
                if isinstance(item, dict)
                else (redact_text(item) if isinstance(item, str) else item)
                for item in val[:25]
            ]
        elif isinstance(val, str):
            cleaned[str_key] = redact_text(val)[:500]
        else:
            cleaned[str_key] = val
    return cleaned


def record_activity_event(
    db: Session,
    *,
    source_module: str,
    event_type: str,
    title: str,
    message: str,
    severity: str = "info",
    status: str = "recorded",
    project_id: Optional[int] = None,
    workspace_id: Optional[int] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    publish_ws: bool = True,
) -> ActivityEvent:
    """Persist a sanitized ActivityEvent and optionally broadcast to /ws/v1/events."""
    row = ActivityEvent(
        source_module=source_module[:64],
        event_type=event_type[:96],
        severity=severity if severity in {"info", "warning", "error", "critical"} else "info",
        title=redact_text(title)[:200],
        message=redact_text(message)[:2000],
        project_id=project_id,
        workspace_id=workspace_id,
        entity_type=entity_type[:64] if entity_type else None,
        entity_id=str(entity_id)[:128] if entity_id is not None else None,
        status=status[:48],
        details=sanitize_details(details),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    if publish_ws:
        ws_event_hub.publish(
            "monitoring.activity",
            {
                "id": row.id,
                "source_module": row.source_module,
                "event_type": row.event_type,
                "severity": row.severity,
                "title": row.title,
                "status": row.status,
                "created_at": row.created_at.isoformat(),
            },
        )
    return row
