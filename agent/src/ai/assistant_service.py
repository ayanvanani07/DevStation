"""Core AI Assistant service: providers, settings, conversations, streaming, cancellation & usage."""

from __future__ import annotations

import asyncio
import csv
from datetime import datetime, timezone
import io
import json
import re
import threading
import time
from typing import Any, AsyncIterator, Dict, List, Optional, Tuple

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from database.connection import get_session_factory
from src.ai.context_service import build_context_preview
from src.ai.local_engine_manager import sync_provider_model_records
from src.ai.modes import ASSISTANT_MODES, build_system_prompt
from src.ai.providers.base import AIProviderAdapterError, ProviderChatMessage, ProviderChatRequest
from src.ai.providers.registry import get_ai_adapter
from src.ai.schemas import (
    AIConversationCreate,
    AIConversationDetailSchema,
    AIConversationSchema,
    AIConversationUpdate,
    AIMessageSchema,
    AIModelEntry,
    AIProviderCreate,
    AIProviderSchema,
    AIProviderTestResult,
    AIProviderUpdate,
    AISendMessageRequest,
    AISettingsSchema,
    AISettingsUpdate,
    AIUsageRecordSchema,
    AIUsageSummarySchema,
    ContextPreviewRequest,
    ContextPreviewResponse,
    ContextSelectionConfig,
    RegenerateRequest,
)
from src.models.ai_assistant import (
    AIConversation,
    AIMessage,
    AIModelRecord,
    AIProviderConfig,
    AISettings,
    AIUsageRecord,
)
from src.monitoring.event_registry import record_activity_event
from src.utils.secret_vault import delete_secret, resolve_secret, store_secret

_CANCEL_LOCK = threading.Lock()
_ACTIVE_CANCELS: Dict[int, asyncio.Event] = {}
_THINK_RE = re.compile(r"<think>([\s\S]*?)</think>", re.IGNORECASE)


def _split_reasoning(raw_text: str) -> Tuple[Optional[str], str]:
    """Extract optional <think>...</think> blocks cleanly into reasoning_content + visible content."""
    text = str(raw_text or "")
    thoughts = [m.strip() for m in _THINK_RE.findall(text) if m and m.strip()]
    if not thoughts:
        return None, text
    visible = _THINK_RE.sub("", text).strip()
    return "\n\n".join(thoughts), (visible or text)


def _compute_cost_usd(prov: AIProviderConfig, model_name: str, in_tok: int, out_tok: int) -> Optional[float]:
    if prov.is_local:
        return 0.0
    pricing = dict(getattr(prov, "pricing_json", {}) or {})
    if not pricing:
        return None
    per_model = (pricing.get("models") or {}).get(model_name) if isinstance(pricing.get("models"), dict) else None
    src = per_model if isinstance(per_model, dict) else pricing
    in_rate = src.get("input_per_1m")
    out_rate = src.get("output_per_1m")
    if in_rate is None and out_rate is None:
        return None
    cost = ((max(0, in_tok) / 1_000_000.0) * float(in_rate or 0.0)) + ((max(0, out_tok) / 1_000_000.0) * float(out_rate or 0.0))
    return round(cost, 6)


def get_or_create_ai_settings(db: Session) -> AISettings:
    row = db.get(AISettings, 1)
    if row is None:
        row = AISettings(id=1)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def _ensure_ai_enabled(db: Session) -> AISettings:
    row = get_or_create_ai_settings(db)
    if not row.enabled:
        raise HTTPException(
            status_code=503,
            detail="AI Assistant is currently disabled in AI Settings. Core DevStation features remain unaffected.",
        )
    return row


def get_ai_settings(db: Session) -> AISettingsSchema:
    row = get_or_create_ai_settings(db)
    return AISettingsSchema.model_validate(row, from_attributes=True)


def update_ai_settings(db: Session, payload: AISettingsUpdate) -> AISettingsSchema:
    row = get_or_create_ai_settings(db)
    for field in (
        "enabled",
        "default_provider_id",
        "default_model",
        "temperature",
        "max_tokens",
        "timeout_seconds",
        "stream_enabled",
        "allow_external_providers",
        "allow_project_context",
        "redact_secrets",
        "max_context_chars",
        "retention_days",
        "monthly_token_limit",
        "default_execution_mode",
        "explanation_level",
        "offline_mode",
        "fallback_enabled",
        "role_routes_json",
        "fallback_order",
        "system_prompt_prefix",
        "redaction_patterns_json",
        "aiignore_enabled",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(row, field, val)
    if row.offline_mode and row.allow_external_providers:
        row.allow_external_providers = False
    db.commit()
    db.refresh(row)
    return AISettingsSchema.model_validate(row, from_attributes=True)


def _provider_to_schema(row: AIProviderConfig) -> AIProviderSchema:
    return AIProviderSchema(
        id=row.id,
        name=row.name,
        provider_type=row.provider_type,
        base_url=row.base_url,
        api_key_configured=bool(row.secret_ref),
        default_model=row.default_model,
        available_models=list(row.available_models or []),
        is_default=row.is_default,
        is_enabled=row.is_enabled,
        is_local=row.is_local,
        is_free_tier=row.is_free_tier,
        priority_order=row.priority_order,
        rate_limit_rpm=row.rate_limit_rpm,
        capabilities_json=dict(row.capabilities_json or {}),
        pricing_json=dict(getattr(row, "pricing_json", {}) or {}),
        role_tags=list(getattr(row, "role_tags", []) or []),
        status=row.status,
        last_tested_at=row.last_tested_at,
        last_error=row.last_error,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def list_providers(db: Session) -> List[AIProviderSchema]:
    rows = db.execute(select(AIProviderConfig).order_by(AIProviderConfig.is_default.desc(), AIProviderConfig.name.asc())).scalars().all()
    return [_provider_to_schema(r) for r in rows]


def create_provider(db: Session, payload: AIProviderCreate) -> AIProviderSchema:
    if db.execute(select(AIProviderConfig).where(AIProviderConfig.name == payload.name.strip())).scalar_one_or_none():
        raise HTTPException(status_code=409, detail="An AI provider with this name already exists.")
    try:
        adapter = get_ai_adapter(payload.provider_type)
    except AIProviderAdapterError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    base_url = (payload.base_url or adapter.default_base_url).strip().rstrip("/")
    is_local = (payload.provider_type in {"ollama", "lmstudio", "llamacpp"}) or (
        payload.provider_type == "openai_compatible"
        and ("127.0.0.1" in base_url or "localhost" in base_url)
    )
    secret_ref = store_secret(db, payload.api_key.strip()) if (payload.api_key and payload.api_key.strip()) else None

    if payload.is_default:
        for existing in db.execute(select(AIProviderConfig)).scalars().all():
            existing.is_default = False

    row = AIProviderConfig(
        name=payload.name.strip(),
        provider_type=payload.provider_type,
        base_url=base_url,
        secret_ref=secret_ref,
        default_model=payload.default_model.strip() if payload.default_model else None,
        available_models=[],
        is_default=payload.is_default,
        is_enabled=payload.is_enabled,
        is_local=is_local,
        is_free_tier=payload.is_free_tier or is_local,
        priority_order=payload.priority_order,
        rate_limit_rpm=payload.rate_limit_rpm,
        pricing_json=dict(payload.pricing_json or {}),
        role_tags=list(payload.role_tags or []),
        status="configured",
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    settings_row = get_or_create_ai_settings(db)
    if payload.is_default or (settings_row.default_provider_id is None and is_local):
        settings_row.default_provider_id = row.id
        if row.default_model:
            settings_row.default_model = row.default_model
        db.commit()

    return _provider_to_schema(row)


def update_provider(db: Session, provider_id: int, payload: AIProviderUpdate) -> AIProviderSchema:
    row = db.get(AIProviderConfig, provider_id)
    if row is None:
        raise HTTPException(status_code=404, detail="AI provider configuration not found.")
    if payload.name is not None:
        row.name = payload.name.strip()
    if payload.base_url is not None:
        row.base_url = payload.base_url.strip().rstrip("/")
        row.is_local = (row.provider_type in {"ollama", "lmstudio", "llamacpp"}) or (
            "127.0.0.1" in row.base_url or "localhost" in row.base_url
        )
    if payload.is_free_tier is not None:
        row.is_free_tier = payload.is_free_tier
    if payload.priority_order is not None:
        row.priority_order = payload.priority_order
    if payload.rate_limit_rpm is not None:
        row.rate_limit_rpm = payload.rate_limit_rpm
    if payload.pricing_json is not None:
        row.pricing_json = dict(payload.pricing_json)
    if payload.role_tags is not None:
        row.role_tags = list(payload.role_tags)
    if payload.api_key is not None:
        if payload.api_key.strip():
            row.secret_ref = store_secret(db, payload.api_key.strip(), existing_ref=row.secret_ref)
        else:
            if row.secret_ref:
                delete_secret(db, row.secret_ref)
            row.secret_ref = None
    if payload.default_model is not None:
        row.default_model = payload.default_model.strip() or None
    if payload.is_enabled is not None:
        row.is_enabled = payload.is_enabled
    if payload.is_default is True:
        for existing in db.execute(select(AIProviderConfig)).scalars().all():
            existing.is_default = existing.id == row.id
        get_or_create_ai_settings(db).default_provider_id = row.id
    elif payload.is_default is False:
        row.is_default = False

    db.commit()
    db.refresh(row)
    return _provider_to_schema(row)


def delete_provider(db: Session, provider_id: int) -> dict:
    row = db.get(AIProviderConfig, provider_id)
    if row is None:
        raise HTTPException(status_code=404, detail="AI provider configuration not found.")
    if row.secret_ref:
        delete_secret(db, row.secret_ref)
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": provider_id}


async def test_provider_connection(db: Session, provider_id: int) -> AIProviderTestResult:
    row = db.get(AIProviderConfig, provider_id)
    if row is None:
        raise HTTPException(status_code=404, detail="AI provider configuration not found.")
    adapter = get_ai_adapter(row.provider_type)
    api_key = resolve_secret(db, row.secret_ref)
    t0 = time.perf_counter()
    now_dt = datetime.now(timezone.utc)
    try:
        models = await adapter.test_connection(
            base_url=row.base_url,
            api_key=api_key,
            timeout_seconds=10.0,
        )
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        row.available_models = models
        row.status = "connected"
        row.last_tested_at = now_dt
        row.last_error = None
        if not row.default_model and models:
            row.default_model = models[0]
        db.commit()
        await sync_provider_model_records(db, row)
        return AIProviderTestResult(
            provider_id=row.id,
            name=row.name,
            provider_type=row.provider_type,
            connected=True,
            status="connected",
            models_discovered=models,
            latency_ms=latency_ms,
            message=f"Connected successfully ({len(models)} model(s) discovered).",
        )
    except AIProviderAdapterError as exc:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        row.status = "error"
        row.last_tested_at = now_dt
        row.last_error = exc.message
        db.commit()
        return AIProviderTestResult(
            provider_id=row.id,
            name=row.name,
            provider_type=row.provider_type,
            connected=False,
            status="error",
            models_discovered=[],
            latency_ms=latency_ms,
            message=exc.message,
        )


def list_available_models(db: Session) -> List[AIModelEntry]:
    providers = (
        db.execute(select(AIProviderConfig).where(AIProviderConfig.is_enabled.is_(True)))
        .scalars()
        .all()
    )
    entries: List[AIModelEntry] = []
    for p in providers:
        seen = set()
        for mid in list(p.available_models or []):
            if mid and mid not in seen:
                seen.add(mid)
                entries.append(
                    AIModelEntry(
                        provider_id=p.id,
                        provider_name=p.name,
                        provider_type=p.provider_type,
                        model_id=mid,
                        is_local=p.is_local,
                        is_default=(p.is_default and mid == p.default_model),
                    )
                )
        if p.default_model and p.default_model not in seen:
            entries.append(
                AIModelEntry(
                    provider_id=p.id,
                    provider_name=p.name,
                    provider_type=p.provider_type,
                    model_id=p.default_model,
                    is_local=p.is_local,
                    is_default=p.is_default,
                )
            )
    return entries


# --- Conversations ---

def _conv_to_schema(db: Session, row: AIConversation) -> AIConversationSchema:
    count = db.execute(
        select(func.count(AIMessage.id)).where(AIMessage.conversation_id == row.id)
    ).scalar_one()
    return AIConversationSchema(
        id=row.id,
        title=row.title,
        mode=row.mode,
        provider_id=row.provider_id,
        model_name=row.model_name,
        project_id=row.project_id,
        workspace_id=row.workspace_id,
        context_scope=row.context_scope,
        context_config=dict(row.context_config or {}),
        pinned=bool(getattr(row, "pinned", False)),
        branch_from_message_id=getattr(row, "branch_from_message_id", None),
        last_message_at=row.last_message_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
        message_count=int(count or 0),
    )


def list_conversations(db: Session, search: Optional[str] = None, project_id: Optional[int] = None) -> List[AIConversationSchema]:
    stmt = select(AIConversation)
    if project_id is not None:
        stmt = stmt.where(AIConversation.project_id == project_id)
    if search and search.strip():
        stmt = stmt.where(AIConversation.title.ilike(f"%{search.strip()}%"))
    stmt = stmt.order_by(AIConversation.pinned.desc(), AIConversation.updated_at.desc()).limit(100)
    rows = db.execute(stmt).scalars().all()
    return [_conv_to_schema(db, r) for r in rows]


def create_conversation(db: Session, payload: AIConversationCreate) -> AIConversationSchema:
    settings_row = get_or_create_ai_settings(db)
    provider_id = payload.provider_id or settings_row.default_provider_id
    model_name = payload.model_name or settings_row.default_model
    if provider_id and not model_name:
        prov = db.get(AIProviderConfig, provider_id)
        if prov:
            model_name = prov.default_model

    row = AIConversation(
        title=(payload.title or "").strip() or "New Conversation",
        mode=payload.mode,
        provider_id=provider_id,
        model_name=model_name,
        project_id=payload.project_id,
        workspace_id=payload.workspace_id,
        context_scope=payload.context_scope,
        context_config=payload.context_config.model_dump(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _conv_to_schema(db, row)


def get_conversation_detail(db: Session, conversation_id: int) -> AIConversationDetailSchema:
    row = db.get(AIConversation, conversation_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    base = _conv_to_schema(db, row)
    msgs = [AIMessageSchema.model_validate(m, from_attributes=True) for m in row.messages]
    return AIConversationDetailSchema(**base.model_dump(), messages=msgs)


def update_conversation(db: Session, conversation_id: int, payload: AIConversationUpdate) -> AIConversationSchema:
    row = db.get(AIConversation, conversation_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if payload.title is not None:
        row.title = payload.title.strip()
    if payload.mode is not None:
        row.mode = payload.mode
    if payload.provider_id is not None:
        row.provider_id = payload.provider_id
    if payload.model_name is not None:
        row.model_name = payload.model_name.strip() or None
    if payload.project_id is not None:
        row.project_id = payload.project_id
    if payload.workspace_id is not None:
        row.workspace_id = payload.workspace_id
    if payload.context_scope is not None:
        row.context_scope = payload.context_scope
    if payload.context_config is not None:
        row.context_config = payload.context_config.model_dump()
    if payload.pinned is not None:
        row.pinned = bool(payload.pinned)
    db.commit()
    db.refresh(row)
    return _conv_to_schema(db, row)


def branch_conversation(db: Session, conversation_id: int, message_id: int) -> AIConversationDetailSchema:
    src = db.get(AIConversation, conversation_id)
    if src is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    anchor = db.get(AIMessage, message_id)
    if anchor is None or anchor.conversation_id != conversation_id:
        raise HTTPException(status_code=404, detail="Branch anchor message not found.")

    branched = AIConversation(
        title=f"{src.title[:160]} (Branch)",
        mode=src.mode,
        provider_id=src.provider_id,
        model_name=src.model_name,
        project_id=src.project_id,
        workspace_id=src.workspace_id,
        context_scope=src.context_scope,
        context_config=dict(src.context_config or {}),
        pinned=False,
        branch_from_message_id=anchor.id,
        last_message_at=datetime.now(timezone.utc),
    )
    db.add(branched)
    db.commit()
    db.refresh(branched)

    for m in src.messages:
        if m.id > anchor.id:
            break
        db.add(
            AIMessage(
                conversation_id=branched.id,
                role=m.role,
                content=m.content,
                mode=m.mode,
                provider_name=m.provider_name,
                model_name=m.model_name,
                status=m.status,
                input_tokens=m.input_tokens,
                output_tokens=m.output_tokens,
                tokens_estimated=m.tokens_estimated,
                estimated_cost_usd=m.estimated_cost_usd,
                latency_ms=m.latency_ms,
                context_summary=list(m.context_summary or []),
                reasoning_content=getattr(m, "reasoning_content", None),
                tool_calls=list(m.tool_calls or []),
                proposed_edits=list(m.proposed_edits or []),
                error_message=m.error_message,
            )
        )
    db.commit()
    return get_conversation_detail(db, branched.id)


def delete_conversation(db: Session, conversation_id: int) -> dict:
    row = db.get(AIConversation, conversation_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": conversation_id}


def preview_context(db: Session, payload: ContextPreviewRequest) -> ContextPreviewResponse:
    settings_row = get_or_create_ai_settings(db)
    return build_context_preview(
        db,
        settings_row=settings_row,
        project_id=payload.project_id,
        workspace_id=payload.workspace_id,
        context_scope=payload.context_scope,
        config=payload.config,
        is_external_provider=not settings_row.allow_external_providers,
    )


def resolve_execution_provider_candidates(
    db: Session,
    *,
    explicit_provider_id: Optional[int],
    settings_row: AISettings,
    mode: Optional[str] = None,
) -> List[AIProviderConfig]:
    """Resolve candidate providers prioritizing local free engines before optional free-tier hosted ones (never silently upgrading to paid APIs)."""
    if explicit_provider_id:
        explicit = db.get(AIProviderConfig, explicit_provider_id)
        if explicit is None:
            raise HTTPException(status_code=404, detail="Selected AI provider not found.")
        return [explicit]

    all_enabled = (
        db.execute(
            select(AIProviderConfig)
            .where(AIProviderConfig.is_enabled.is_(True))
            .order_by(AIProviderConfig.is_default.desc(), AIProviderConfig.priority_order.asc(), AIProviderConfig.id.asc())
        )
        .scalars()
        .all()
    )
    route_prov_id = None
    routes = dict(getattr(settings_row, "role_routes_json", {}) or {})
    if mode and isinstance(routes.get(mode), dict) and routes[mode].get("provider_id"):
        try:
            route_prov_id = int(routes[mode]["provider_id"])
        except (TypeError, ValueError):
            route_prov_id = None
    fallback_order = list(getattr(settings_row, "fallback_order", []) or [])
    order_pos = {int(pid): idx for idx, pid in enumerate(fallback_order) if isinstance(pid, int)}

    local_rank = {"ollama": 0, "lmstudio": 1, "llamacpp": 2}
    ordered = sorted(
        all_enabled,
        key=lambda p: (
            0 if (route_prov_id and p.id == route_prov_id) else 1,
            0 if p.is_local else (1 if p.is_free_tier else 2),
            order_pos.get(p.id, 999),
            0 if (settings_row.default_provider_id and p.id == settings_row.default_provider_id) else 1,
            local_rank.get(p.provider_type, 5),
            p.priority_order,
            p.id,
        ),
    )
    eligible: List[AIProviderConfig] = []
    for p in ordered:
        if settings_row.offline_mode and not p.is_local:
            continue
        if not p.is_local and not settings_row.allow_external_providers:
            continue
        is_explicit_default = bool(settings_row.default_provider_id and p.id == settings_row.default_provider_id) or p.is_default or (route_prov_id == p.id)
        if not p.is_local and not p.is_free_tier and not is_explicit_default:
            continue
        eligible.append(p)
        if not settings_row.fallback_enabled:
            break
    return eligible


def _resolve_execution_candidates(
    db: Session,
    conv: AIConversation,
    payload: Any,
    settings_row: AISettings,
) -> tuple[List[AIProviderConfig], str, str]:
    mode = getattr(payload, "mode", None) or conv.mode or "general"
    pid = getattr(payload, "provider_id", None) or conv.provider_id
    if getattr(payload, "provider_id", None) is None and pid is not None and settings_row.fallback_enabled:
        conv_prov = db.get(AIProviderConfig, pid)
        if conv_prov and not conv_prov.is_local and (settings_row.offline_mode or not settings_row.allow_external_providers):
            pid = None
    candidates = resolve_execution_provider_candidates(
        db,
        explicit_provider_id=pid,
        settings_row=settings_row,
        mode=mode,
    )
    prov: Optional[AIProviderConfig] = candidates[0] if candidates else None
    if prov is None:
        raise HTTPException(
            status_code=400,
            detail="No enabled eligible AI provider is configured. Configure Ollama, LM Studio, or llama.cpp in AI Providers.",
        )
    if not prov.is_enabled:
        raise HTTPException(status_code=400, detail=f"Provider '{prov.name}' is currently disabled.")
    if settings_row.offline_mode and not prov.is_local:
        raise HTTPException(
            status_code=403,
            detail="Offline mode is enabled; only local AI providers (Ollama, LM Studio, llama.cpp) are permitted.",
        )
    if not prov.is_local and not settings_row.allow_external_providers:
        raise HTTPException(
            status_code=403,
            detail="External AI providers are disabled by your Privacy Settings (local-only mode enabled).",
        )

    routes = dict(getattr(settings_row, "role_routes_json", {}) or {})
    routed_model = str((routes.get(mode) or {}).get("model") or "").strip() if isinstance(routes.get(mode), dict) else ""
    model_name = (
        (getattr(payload, "model_name", None) or "").strip()
        or (conv.model_name or "").strip()
        or routed_model
        or (prov.default_model or "").strip()
        or (settings_row.default_model or "").strip()
        or (prov.available_models[0] if prov.available_models else "")
    )
    if not model_name:
        raise HTTPException(
            status_code=400,
            detail=f"No model selected or available for provider '{prov.name}'. Run Test & Discover Models first.",
        )
    return candidates, model_name, mode


def _build_sys_prompt(settings_row: AISettings, mode: str, rendered_context: str) -> str:
    prefix = (getattr(settings_row, "system_prompt_prefix", None) or "").strip()
    sys_prompt = build_system_prompt(mode, rendered_context)
    if prefix:
        sys_prompt = f"{prefix}\n\n{sys_prompt}"
    return sys_prompt


def _lookup_model_tuning(db: Session, provider_id: int, model_name: str) -> dict:
    rec = (
        db.execute(
            select(AIModelRecord).where(
                AIModelRecord.provider_id == provider_id,
                AIModelRecord.model_id == model_name,
            )
        )
        .scalars()
        .first()
    )
    return dict(getattr(rec, "tuning_json", {}) or {}) if rec else {}


def _build_history_messages(conv: AIConversation) -> List[ProviderChatMessage]:
    if conv.context_scope == "message":
        return []
    tail = [m for m in conv.messages if m.role in {"user", "assistant"} and m.status == "completed"][-14:]
    return [ProviderChatMessage(role=m.role, content=m.content) for m in tail]


def _record_usage(
    db: Session,
    *,
    prov: AIProviderConfig,
    model_name: str,
    conv_id: int,
    input_tokens: int,
    output_tokens: int,
    tokens_estimated: bool,
    cost_usd: Optional[float],
    latency_ms: float,
    success: bool,
    error_summary: Optional[str] = None,
) -> None:
    db.add(
        AIUsageRecord(
            provider_id=prov.id,
            provider_name=prov.name,
            provider_type=prov.provider_type,
            model_name=model_name,
            conversation_id=conv_id,
            input_tokens=max(0, int(input_tokens)),
            output_tokens=max(0, int(output_tokens)),
            tokens_estimated=tokens_estimated,
            estimated_cost_usd=cost_usd,
            latency_ms=round(latency_ms, 1),
            success=success,
            error_summary=error_summary[:500] if error_summary else None,
        )
    )


async def send_chat_message(
    db: Session,
    conversation_id: int,
    payload: AISendMessageRequest,
) -> Dict[str, Any]:
    settings_row = _ensure_ai_enabled(db)
    conv = db.get(AIConversation, conversation_id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    candidates, model_name, mode = _resolve_execution_candidates(db, conv, payload, settings_row)
    prov = candidates[0]
    cfg = payload.context_config or ContextSelectionConfig(**(conv.context_config or {}))
    ctx_preview = build_context_preview(
        db,
        settings_row=settings_row,
        project_id=conv.project_id,
        workspace_id=conv.workspace_id,
        context_scope=conv.context_scope,
        config=cfg,
        is_external_provider=not prov.is_local,
    )
    ctx_manifest = [
        {"source_type": item.source_type, "label": item.label, "path": item.path, "char_count": item.char_count}
        for item in ctx_preview.items
    ]

    if payload.regenerate_from_message_id:
        for m in list(conv.messages):
            if m.id >= payload.regenerate_from_message_id and m.role != "user":
                db.delete(m)
        db.commit()
        db.refresh(conv)
        user_msg = next((m for m in reversed(conv.messages) if m.role == "user"), None)
        if user_msg is None:
            raise HTTPException(status_code=404, detail="No user prompt found to regenerate from.")
    else:
        user_msg = AIMessage(
            conversation_id=conv.id,
            role="user",
            content=payload.content,
            mode=mode,
            status="completed",
            context_summary=ctx_manifest,
        )
        db.add(user_msg)
        if conv.title == "New Conversation" and payload.content.strip():
            conv.title = payload.content.strip().splitlines()[0][:80]
        conv.last_message_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(user_msg)

    history = _build_history_messages(conv)
    sys_prompt = _build_sys_prompt(settings_row, mode, ctx_preview.rendered_context)

    last_exc: Optional[AIProviderAdapterError] = None
    for idx, cand in enumerate(candidates):
        cand_model = (
            (payload.model_name or "").strip()
            if idx == 0
            else (cand.default_model or (cand.available_models[0] if cand.available_models else model_name))
        ) or model_name
        adapter = get_ai_adapter(cand.provider_type)
        api_key = resolve_secret(db, cand.secret_ref)
        tuning = _lookup_model_tuning(db, cand.id, cand_model) if cand.provider_type == "ollama" else None
        req = ProviderChatRequest(
            model=cand_model,
            messages=history,
            system_prompt=sys_prompt,
            temperature=settings_row.temperature,
            max_tokens=settings_row.max_tokens,
            timeout_seconds=settings_row.timeout_seconds,
        )
        t0 = time.perf_counter()
        try:
            if cand.provider_type == "ollama" and tuning:
                resp = await adapter.chat(req, base_url=cand.base_url, api_key=api_key, tuning=tuning)
            else:
                resp = await adapter.chat(req, base_url=cand.base_url, api_key=api_key)
            latency = round((time.perf_counter() - t0) * 1000.0, 1)
            in_tok = resp.input_tokens if resp.input_tokens is not None else max(1, (len(sys_prompt) + len(payload.content)) // 4)
            out_tok = resp.output_tokens if resp.output_tokens is not None else max(1, len(resp.content) // 4)
            tok_est = resp.tokens_estimated or (resp.input_tokens is None or resp.output_tokens is None)
            reasoning, clean_content = _split_reasoning(resp.content)
            cost_val = resp.estimated_cost_usd if resp.estimated_cost_usd is not None else _compute_cost_usd(cand, cand_model, in_tok, out_tok)

            asst_msg = AIMessage(
                conversation_id=conv.id,
                role="assistant",
                content=clean_content,
                reasoning_content=reasoning,
                mode=mode,
                provider_name=cand.name,
                model_name=resp.model or cand_model,
                status="completed",
                input_tokens=in_tok,
                output_tokens=out_tok,
                tokens_estimated=tok_est,
                estimated_cost_usd=cost_val,
                latency_ms=latency,
                context_summary=ctx_manifest,
            )
            db.add(asst_msg)
            _record_usage(
                db,
                prov=cand,
                model_name=resp.model or cand_model,
                conv_id=conv.id,
                input_tokens=in_tok,
                output_tokens=out_tok,
                tokens_estimated=tok_est,
                cost_usd=cost_val,
                latency_ms=latency,
                success=True,
            )
            conv.last_message_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(asst_msg)
            record_activity_event(
                db,
                source_module="ai",
                event_type="ai.chat.completed",
                title=f"AI response ({cand.name}/{cand_model})",
                message=f"Completed {mode} response in {latency} ms.",
                project_id=conv.project_id,
                entity_type="ai_conversation",
                entity_id=str(conv.id),
                status="completed",
            )
            return {
                "user_message": AIMessageSchema.model_validate(user_msg, from_attributes=True).model_dump(mode="json"),
                "assistant_message": AIMessageSchema.model_validate(asst_msg, from_attributes=True).model_dump(mode="json"),
            }
        except AIProviderAdapterError as exc:
            latency = round((time.perf_counter() - t0) * 1000.0, 1)
            last_exc = exc
            _record_usage(
                db,
                prov=cand,
                model_name=cand_model,
                conv_id=conv.id,
                input_tokens=0,
                output_tokens=0,
                tokens_estimated=True,
                cost_usd=None,
                latency_ms=latency,
                success=False,
                error_summary=exc.message,
            )
            db.commit()
            if idx + 1 < len(candidates) and settings_row.fallback_enabled:
                continue
            err_msg = AIMessage(
                conversation_id=conv.id,
                role="assistant",
                content="",
                mode=mode,
                provider_name=cand.name,
                model_name=cand_model,
                status="error",
                latency_ms=latency,
                error_message=exc.message,
                context_summary=ctx_manifest,
            )
            db.add(err_msg)
            db.commit()
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    raise HTTPException(
        status_code=last_exc.status_code if last_exc else 503,
        detail=last_exc.message if last_exc else "All eligible AI providers failed.",
    )


async def regenerate_message(
    db: Session,
    conversation_id: int,
    message_id: int,
    payload: Optional[RegenerateRequest] = None,
) -> Dict[str, Any]:
    conv = db.get(AIConversation, conversation_id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    target = db.get(AIMessage, message_id)
    if target is None or target.conversation_id != conversation_id:
        raise HTTPException(status_code=404, detail="Target message not found.")

    anchor_user: Optional[AIMessage] = None
    for m in conv.messages:
        if m.id <= target.id and m.role == "user":
            anchor_user = m
    if anchor_user is None:
        raise HTTPException(status_code=400, detail="No user message precedes this assistant turn.")

    for m in list(conv.messages):
        if m.id > anchor_user.id:
            db.delete(m)
    db.commit()

    req = AISendMessageRequest(
        content=anchor_user.content,
        mode=(payload.mode if payload and payload.mode else conv.mode),
        provider_id=(payload.provider_id if payload and payload.provider_id is not None else conv.provider_id),
        model_name=(payload.model_name if payload and payload.model_name else conv.model_name),
        regenerate_from_message_id=anchor_user.id,
    )
    return await send_chat_message(db, conversation_id, req)


async def stream_chat_events(
    conversation_id: int,
    payload: AISendMessageRequest,
) -> AsyncIterator[str]:
    """Stream SSE JSON frames from provider adapter and persist final message/usage safely."""
    SessionLocal = get_session_factory()
    cancel_evt = asyncio.Event()
    with _CANCEL_LOCK:
        _ACTIVE_CANCELS[conversation_id] = cancel_evt

    full_text_parts: List[str] = []
    in_tok: Optional[int] = None
    out_tok: Optional[int] = None
    tokens_estimated = True
    t0 = time.perf_counter()

    with SessionLocal() as db:
        settings_row = _ensure_ai_enabled(db)
        conv = db.get(AIConversation, conversation_id)
        if conv is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        candidates, model_name, mode = _resolve_execution_candidates(db, conv, payload, settings_row)
        prov = candidates[0]
        cfg = payload.context_config or ContextSelectionConfig(**(conv.context_config or {}))
        ctx_preview = build_context_preview(
            db,
            settings_row=settings_row,
            project_id=conv.project_id,
            workspace_id=conv.workspace_id,
            context_scope=conv.context_scope,
            config=cfg,
            is_external_provider=not prov.is_local,
        )
        ctx_manifest = [
            {"source_type": item.source_type, "label": item.label, "path": item.path, "char_count": item.char_count}
            for item in ctx_preview.items
        ]
        if payload.regenerate_from_message_id:
            for m in list(conv.messages):
                if m.id >= payload.regenerate_from_message_id and m.role != "user":
                    db.delete(m)
            db.commit()
            db.refresh(conv)
            user_msg = next((m for m in reversed(conv.messages) if m.role == "user"), None)
            if user_msg is None:
                raise HTTPException(status_code=404, detail="No user prompt found to regenerate from.")
        else:
            user_msg = AIMessage(
                conversation_id=conv.id,
                role="user",
                content=payload.content,
                mode=mode,
                status="completed",
                context_summary=ctx_manifest,
            )
            db.add(user_msg)
            if conv.title == "New Conversation" and payload.content.strip():
                conv.title = payload.content.strip().splitlines()[0][:80]
            db.commit()
            db.refresh(user_msg)

        history = _build_history_messages(conv)
        sys_prompt = _build_sys_prompt(settings_row, mode, ctx_preview.rendered_context)
        adapter = get_ai_adapter(prov.provider_type)
        api_key = resolve_secret(db, prov.secret_ref)
        tuning = _lookup_model_tuning(db, prov.id, model_name) if prov.provider_type == "ollama" else None
        prov_id, prov_name, prov_type, prov_url = prov.id, prov.name, prov.provider_type, prov.base_url
        req = ProviderChatRequest(
            model=model_name,
            messages=history,
            system_prompt=sys_prompt,
            temperature=settings_row.temperature,
            max_tokens=settings_row.max_tokens,
            timeout_seconds=settings_row.timeout_seconds,
        )
        user_msg_dict = AIMessageSchema.model_validate(user_msg, from_attributes=True).model_dump(mode="json")

    yield f"data: {json.dumps({'type': 'meta', 'user_message': user_msg_dict, 'context_summary': ctx_manifest, 'regenerated': bool(payload.regenerate_from_message_id)})}\n\n"

    final_status = "completed"
    err_detail: Optional[str] = None
    try:
        stream_iter = (
            adapter.stream_chat(req, base_url=prov_url, api_key=api_key, cancel_event=cancel_evt, tuning=tuning)
            if (prov_type == "ollama" and tuning)
            else adapter.stream_chat(req, base_url=prov_url, api_key=api_key, cancel_event=cancel_evt)
        )
        async for chunk in stream_iter:
            if chunk.delta:
                full_text_parts.append(chunk.delta)
                yield f"data: {json.dumps({'type': 'delta', 'delta': chunk.delta})}\n\n"
            if chunk.input_tokens is not None:
                in_tok = chunk.input_tokens
            if chunk.output_tokens is not None:
                out_tok = chunk.output_tokens
            if not chunk.tokens_estimated and chunk.output_tokens is not None:
                tokens_estimated = False
            if cancel_evt.is_set():
                final_status = "canceled"
                break
    except AIProviderAdapterError as exc:
        final_status = "error"
        err_detail = exc.message
        yield f"data: {json.dumps({'type': 'error', 'message': exc.message})}\n\n"
    finally:
        with _CANCEL_LOCK:
            _ACTIVE_CANCELS.pop(conversation_id, None)

        latency = round((time.perf_counter() - t0) * 1000.0, 1)
        raw_content = "".join(full_text_parts)
        reasoning, final_content = _split_reasoning(raw_content)
        est_in = in_tok if in_tok is not None else max(1, (len(sys_prompt) + len(payload.content)) // 4)
        est_out = out_tok if out_tok is not None else max(0, len(raw_content) // 4)

        with SessionLocal() as db:
            prov_row = db.get(AIProviderConfig, prov_id)
            cost_val = _compute_cost_usd(prov_row, model_name, est_in, est_out) if prov_row else (0.0 if prov_type == "ollama" else None)
            asst_msg = AIMessage(
                conversation_id=conversation_id,
                role="assistant",
                content=final_content,
                reasoning_content=reasoning,
                mode=mode,
                provider_name=prov_name,
                model_name=model_name,
                status=final_status,
                input_tokens=est_in,
                output_tokens=est_out,
                tokens_estimated=tokens_estimated or (out_tok is None),
                estimated_cost_usd=cost_val,
                latency_ms=latency,
                context_summary=ctx_manifest,
                error_message=err_detail,
            )
            db.add(asst_msg)
            db.add(
                AIUsageRecord(
                    provider_id=prov_id,
                    provider_name=prov_name,
                    provider_type=prov_type,
                    model_name=model_name,
                    conversation_id=conversation_id,
                    input_tokens=est_in,
                    output_tokens=est_out,
                    tokens_estimated=tokens_estimated or (out_tok is None),
                    estimated_cost_usd=cost_val,
                    latency_ms=latency,
                    success=(final_status != "error"),
                    error_summary=err_detail,
                )
            )
            conv_row = db.get(AIConversation, conversation_id)
            if conv_row:
                conv_row.last_message_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(asst_msg)
            asst_dict = AIMessageSchema.model_validate(asst_msg, from_attributes=True).model_dump(mode="json")

        yield f"data: {json.dumps({'type': 'done', 'status': final_status, 'assistant_message': asst_dict})}\n\n"


def cancel_conversation_stream(conversation_id: int) -> dict:
    with _CANCEL_LOCK:
        evt = _ACTIVE_CANCELS.get(conversation_id)
        if evt is not None:
            evt.set()
            return {"conversation_id": conversation_id, "canceled": True}
    return {"conversation_id": conversation_id, "canceled": False}


# --- Usage & History ---

def get_usage_summary(db: Session) -> AIUsageSummarySchema:
    settings_row = get_or_create_ai_settings(db)
    rows = db.execute(select(AIUsageRecord)).scalars().all()
    provs_local = {p.id: bool(p.is_local) for p in db.execute(select(AIProviderConfig)).scalars().all()}
    total_req = len(rows)
    ok_req = sum(1 for r in rows if r.success)
    in_tok = sum(r.input_tokens for r in rows)
    out_tok = sum(r.output_tokens for r in rows)
    total_tok = in_tok + out_tok
    costs = [r.estimated_cost_usd for r in rows if r.estimated_cost_usd is not None]
    total_cost = round(sum(costs), 6) if costs else None

    by_prov: Dict[str, Dict[str, object]] = {}
    by_model: Dict[str, Dict[str, object]] = {}
    by_day: Dict[str, Dict[str, object]] = {}
    local_requests = 0
    hosted_requests = 0

    for r in rows:
        is_loc = provs_local.get(r.provider_id, r.provider_type in {"ollama", "lmstudio", "llamacpp"})
        if is_loc:
            local_requests += 1
        else:
            hosted_requests += 1
        tok_sum = r.input_tokens + r.output_tokens

        entry = by_prov.setdefault(
            r.provider_name,
            {"provider_name": r.provider_name, "provider_type": r.provider_type, "requests": 0, "tokens": 0, "cost_usd": 0.0},
        )
        entry["requests"] = int(entry["requests"]) + 1
        entry["tokens"] = int(entry["tokens"]) + tok_sum
        if r.estimated_cost_usd is not None:
            entry["cost_usd"] = round(float(entry["cost_usd"]) + float(r.estimated_cost_usd), 6)

        mkey = r.model_name or "unknown"
        mentry = by_model.setdefault(
            mkey,
            {"model_name": mkey, "provider_name": r.provider_name, "requests": 0, "tokens": 0},
        )
        mentry["requests"] = int(mentry["requests"]) + 1
        mentry["tokens"] = int(mentry["tokens"]) + tok_sum

        dkey = r.recorded_at.strftime("%Y-%m-%d") if r.recorded_at else "unknown"
        dentry = by_day.setdefault(dkey, {"date": dkey, "requests": 0, "tokens": 0})
        dentry["requests"] = int(dentry["requests"]) + 1
        dentry["tokens"] = int(dentry["tokens"]) + tok_sum

    warning: Optional[str] = None
    if settings_row.monthly_token_limit and settings_row.monthly_token_limit > 0:
        if total_tok >= settings_row.monthly_token_limit:
            warning = f"Monthly token threshold reached ({total_tok} / {settings_row.monthly_token_limit})."
        elif total_tok >= int(settings_row.monthly_token_limit * 0.85):
            warning = f"Approaching configured token threshold ({total_tok} / {settings_row.monthly_token_limit})."

    return AIUsageSummarySchema(
        total_requests=total_req,
        successful_requests=ok_req,
        failed_requests=total_req - ok_req,
        total_input_tokens=in_tok,
        total_output_tokens=out_tok,
        total_tokens=total_tok,
        estimated_cost_usd=total_cost,
        monthly_token_limit=settings_row.monthly_token_limit,
        limit_warning=warning,
        by_provider=list(by_prov.values()),
        by_model=sorted(by_model.values(), key=lambda x: int(x["tokens"]), reverse=True)[:15],
        by_day=sorted(by_day.values(), key=lambda x: str(x["date"]))[-14:],
        local_requests=local_requests,
        hosted_requests=hosted_requests,
    )


def list_usage_history(db: Session, limit: int = 100) -> List[AIUsageRecordSchema]:
    rows = (
        db.execute(select(AIUsageRecord).order_by(AIUsageRecord.id.desc()).limit(min(max(limit, 1), 500)))
        .scalars()
        .all()
    )
    return [AIUsageRecordSchema.model_validate(r, from_attributes=True) for r in rows]


def export_usage_report(db: Session, *, fmt: str = "json") -> tuple[str, str]:
    summary = get_usage_summary(db)
    history = list_usage_history(db, limit=500)
    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["id", "recorded_at", "provider", "type", "model", "input_tokens", "output_tokens", "cost_usd", "latency_ms", "success"])
        for h in history:
            writer.writerow([
                h.id,
                h.recorded_at.isoformat() if h.recorded_at else "",
                h.provider_name,
                h.provider_type,
                h.model_name or "",
                h.input_tokens,
                h.output_tokens,
                h.estimated_cost_usd if h.estimated_cost_usd is not None else "",
                h.latency_ms if h.latency_ms is not None else "",
                h.success,
            ])
        return buf.getvalue(), "text/csv; charset=utf-8"
    payload = {
        "summary": summary.model_dump(mode="json"),
        "records": [h.model_dump(mode="json") for h in history],
    }
    return json.dumps(payload, indent=2), "application/json; charset=utf-8"


def prune_usage_and_history(db: Session, *, wipe_all: bool = False) -> dict:
    from datetime import timedelta
    if wipe_all:
        usage_del = db.execute(delete(AIUsageRecord)).rowcount or 0
        conv_del = db.execute(delete(AIConversation).where(AIConversation.pinned.is_(False))).rowcount or 0
        db.commit()
        return {"usage_deleted": int(usage_del), "conversations_deleted": int(conv_del)}

    settings_row = get_or_create_ai_settings(db)
    cutoff = datetime.now(timezone.utc) - timedelta(days=max(1, int(settings_row.retention_days or 30)))
    usage_del = db.execute(delete(AIUsageRecord).where(AIUsageRecord.recorded_at < cutoff)).rowcount or 0
    conv_del = db.execute(
        delete(AIConversation).where(AIConversation.pinned.is_(False), AIConversation.updated_at < cutoff)
    ).rowcount or 0
    db.commit()
    return {"usage_deleted": int(usage_del), "conversations_deleted": int(conv_del)}
