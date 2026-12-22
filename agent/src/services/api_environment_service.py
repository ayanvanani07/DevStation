"""Service layer for API Workbench environments and encrypted variable scoping."""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from fastapi import HTTPException
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session, selectinload

from src.integrations.http.variable_resolver import VariableMap, merge_variable_scopes
from src.models.api_workbench import ApiCollection, ApiEnvironment, ApiEnvironmentVariable
from src.schema.api_environment_schema import (
    ApiEnvironmentCreateRequest,
    ApiEnvironmentSchema,
    ApiEnvironmentUpdateRequest,
    EnvVariableInputSchema,
    EnvVariableOutputSchema,
)
from src.utils.secret_vault import delete_secret, resolve_secret, store_secret

_MASK = "••••••••"


def _to_env_schema(env: ApiEnvironment) -> ApiEnvironmentSchema:
    vars_out: List[EnvVariableOutputSchema] = []
    for var in env.variables:
        if var.is_sensitive:
            vars_out.append(
                EnvVariableOutputSchema(
                    id=var.id,
                    key=var.key,
                    value=None,
                    masked_value=_MASK if var.value_reference else "",
                    is_sensitive=True,
                    has_secret=bool(var.value_reference),
                )
            )
        else:
            vars_out.append(
                EnvVariableOutputSchema(
                    id=var.id,
                    key=var.key,
                    value=var.plain_value or "",
                    masked_value=None,
                    is_sensitive=False,
                    has_secret=False,
                )
            )

    return ApiEnvironmentSchema(
        id=env.id,
        name=env.name,
        description=env.description,
        is_active=env.is_active,
        scope=env.scope,
        collection_id=env.collection_id,
        variables=vars_out,
        created_at=env.created_at,
        updated_at=env.updated_at,
    )


def _get_env_or_404(db: Session, environment_id: int) -> ApiEnvironment:
    env = (
        db.query(ApiEnvironment)
        .options(selectinload(ApiEnvironment.variables))
        .filter(ApiEnvironment.id == environment_id)
        .first()
    )
    if env is None:
        raise HTTPException(status_code=404, detail=f"Environment {environment_id} not found.")
    return env


def _sync_variables(
    db: Session,
    env: ApiEnvironment,
    incoming: List[EnvVariableInputSchema],
) -> None:
    existing_by_key = {v.key: v for v in env.variables}
    seen_keys = set()

    for item in incoming:
        key = item.key.strip()
        if not key or key in seen_keys:
            continue
        seen_keys.add(key)

        existing = existing_by_key.get(key)
        if item.is_sensitive:
            raw_val = item.value
            if (raw_val is None or raw_val == "") and item.preserve_existing_secret and existing:
                secret_ref = existing.value_reference
            elif raw_val is not None and raw_val != "":
                secret_ref = store_secret(
                    db, raw_val, existing_ref=(existing.value_reference if existing else None)
                )
            else:
                secret_ref = existing.value_reference if existing else None

            if existing is not None:
                existing.is_sensitive = True
                existing.plain_value = None
                existing.value_reference = secret_ref
            else:
                env.variables.append(
                    ApiEnvironmentVariable(
                        key=key,
                        plain_value=None,
                        value_reference=secret_ref,
                        is_sensitive=True,
                    )
                )
        else:
            if existing is not None:
                if existing.value_reference:
                    delete_secret(db, existing.value_reference)
                existing.is_sensitive = False
                existing.value_reference = None
                existing.plain_value = item.value or ""
            else:
                env.variables.append(
                    ApiEnvironmentVariable(
                        key=key,
                        plain_value=item.value or "",
                        value_reference=None,
                        is_sensitive=False,
                    )
                )

    for old_key, old_var in list(existing_by_key.items()):
        if old_key not in seen_keys:
            if old_var.value_reference:
                delete_secret(db, old_var.value_reference)
            env.variables.remove(old_var)


def list_environments(db: Session) -> List[ApiEnvironmentSchema]:
    rows = (
        db.query(ApiEnvironment)
        .options(selectinload(ApiEnvironment.variables))
        .order_by(desc(ApiEnvironment.is_active), asc(ApiEnvironment.name))
        .all()
    )
    return [_to_env_schema(e) for e in rows]


def get_environment(db: Session, environment_id: int) -> ApiEnvironmentSchema:
    return _to_env_schema(_get_env_or_404(db, environment_id))


def create_environment(
    db: Session, payload: ApiEnvironmentCreateRequest
) -> ApiEnvironmentSchema:
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Environment name cannot be empty.")

    if db.query(ApiEnvironment).filter(ApiEnvironment.name == name).first() is not None:
        raise HTTPException(status_code=409, detail=f"Environment '{name}' already exists.")

    scope = (payload.scope or "environment").strip().lower()
    if scope not in {"global", "environment", "collection"}:
        raise HTTPException(status_code=400, detail="Scope must be global, environment, or collection.")

    if payload.collection_id is not None:
        if db.query(ApiCollection).filter(ApiCollection.id == payload.collection_id).first() is None:
            raise HTTPException(status_code=404, detail=f"Collection {payload.collection_id} not found.")

    if payload.is_active and scope == "environment":
        db.query(ApiEnvironment).filter(ApiEnvironment.scope == "environment").update(
            {ApiEnvironment.is_active: False}
        )

    env = ApiEnvironment(
        name=name,
        description=(payload.description or "").strip() or None,
        is_active=payload.is_active,
        scope=scope,
        collection_id=payload.collection_id,
    )
    db.add(env)
    db.flush()
    _sync_variables(db, env, payload.variables)
    db.commit()
    return _to_env_schema(_get_env_or_404(db, env.id))


def update_environment(
    db: Session, environment_id: int, payload: ApiEnvironmentUpdateRequest
) -> ApiEnvironmentSchema:
    env = _get_env_or_404(db, environment_id)

    if payload.name is not None:
        cleaned = payload.name.strip()
        if not cleaned:
            raise HTTPException(status_code=400, detail="Environment name cannot be empty.")
        dup = (
            db.query(ApiEnvironment)
            .filter(ApiEnvironment.name == cleaned, ApiEnvironment.id != environment_id)
            .first()
        )
        if dup is not None:
            raise HTTPException(status_code=409, detail=f"Environment '{cleaned}' already exists.")
        env.name = cleaned

    if payload.description is not None:
        env.description = payload.description.strip() or None

    if payload.scope is not None:
        scope = payload.scope.strip().lower()
        if scope not in {"global", "environment", "collection"}:
            raise HTTPException(status_code=400, detail="Invalid environment scope.")
        env.scope = scope

    if payload.collection_id is not None:
        env.collection_id = payload.collection_id

    if payload.variables is not None:
        _sync_variables(db, env, payload.variables)

    db.commit()
    return _to_env_schema(_get_env_or_404(db, env.id))


def activate_environment(db: Session, environment_id: int) -> ApiEnvironmentSchema:
    env = _get_env_or_404(db, environment_id)
    db.query(ApiEnvironment).filter(ApiEnvironment.scope == "environment").update(
        {ApiEnvironment.is_active: False}
    )
    env.is_active = True
    db.commit()
    return _to_env_schema(_get_env_or_404(db, env.id))


def delete_environment(db: Session, environment_id: int) -> dict:
    env = _get_env_or_404(db, environment_id)
    for var in env.variables:
        if var.value_reference:
            delete_secret(db, var.value_reference)
    name = env.name
    db.delete(env)
    db.commit()
    return {"deleted": True, "environment_id": environment_id, "message": f"Deleted '{name}'."}


def _extract_vars(db: Session, envs: List[ApiEnvironment]) -> Dict[str, Tuple[str, bool]]:
    result: Dict[str, Tuple[str, bool]] = {}
    for env in envs:
        for var in env.variables:
            if var.is_sensitive:
                decrypted = resolve_secret(db, var.value_reference)
                if decrypted is not None:
                    result[var.key] = (decrypted, True)
            else:
                result[var.key] = (var.plain_value or "", False)
    return result


def build_variable_map(
    db: Session,
    environment_id: Optional[int] = None,
    collection_id: Optional[int] = None,
) -> VariableMap:
    """Resolve active global, environment, and collection variable scopes in memory."""
    global_envs = (
        db.query(ApiEnvironment)
        .options(selectinload(ApiEnvironment.variables))
        .filter(ApiEnvironment.scope == "global")
        .all()
    )

    selected_envs: List[ApiEnvironment] = []
    if environment_id is not None:
        env = (
            db.query(ApiEnvironment)
            .options(selectinload(ApiEnvironment.variables))
            .filter(ApiEnvironment.id == environment_id)
            .first()
        )
        if env is not None:
            selected_envs.append(env)
    else:
        active = (
            db.query(ApiEnvironment)
            .options(selectinload(ApiEnvironment.variables))
            .filter(ApiEnvironment.scope == "environment", ApiEnvironment.is_active.is_(True))
            .first()
        )
        if active is not None:
            selected_envs.append(active)

    collection_envs: List[ApiEnvironment] = []
    if collection_id is not None:
        collection_envs = (
            db.query(ApiEnvironment)
            .options(selectinload(ApiEnvironment.variables))
            .filter(
                ApiEnvironment.scope == "collection",
                ApiEnvironment.collection_id == collection_id,
            )
            .all()
        )

    return merge_variable_scopes(
        _extract_vars(db, global_envs),
        _extract_vars(db, selected_envs),
        _extract_vars(db, collection_envs),
    )
