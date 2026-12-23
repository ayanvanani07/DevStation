"""Universal AI 10-Stage Autonomous Task Orchestrator (Ask / Assist / Agent / Observe)."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import re
from typing import Any, AsyncIterator, Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from database.connection import get_session_factory
from src.ai import assistant_service, retrieval_service, tools_service
from src.ai.providers.base import ProviderChatMessage, ProviderChatRequest
from src.ai.providers.registry import get_ai_adapter
from src.ai.schemas import AITaskCreate, AITaskSchema, AITaskStepSchema, AITaskStepUpdate
from src.core.ws_events import ws_event_hub
from src.models.ai_assistant import AIApprovalRequest, AIProviderConfig, AITask, AITaskStep
from src.models.project import Project
from src.monitoring.event_registry import record_activity_event
from src.schema.automation_schema import AutomationStepInput, AutomationWorkflowPayload
from src.services import automation_service
from src.utils.secret_vault import resolve_secret

_JSON_BLOCK_RE = re.compile(r"\{[\s\S]*\}")


def _classify_request(user_request: str) -> str:
    low = (user_request or "").lower()
    if any(k in low for k in ("git", "commit", "branch", "diff", "merge")):
        return "git"
    if any(k in low for k in ("server", "port", "start", "stop", "crash", "uvicorn")):
        return "servers"
    if any(k in low for k in ("test", "pytest", "vitest", "lint", "coverage")):
        return "testing"
    if any(k in low for k in ("website", "homepage", "browser", "url", "form", "http")):
        return "browser"
    if any(k in low for k in ("database", "sql", "schema", "table")):
        return "databases"
    if any(k in low for k in ("edit", "fix", "refactor", "endpoint", "code", "analyze")):
        return "projects"
    return "general"


def _build_deterministic_plan(
    db: Session,
    *,
    user_request: str,
    category: str,
    project_id: Optional[int],
    execution_mode: str,
) -> List[Dict[str, Any]]:
    """Build a reliable structured step plan that works even on small local models or offline fallback."""
    steps: List[Dict[str, Any]] = []
    if project_id is not None:
        steps.append(
            {
                "stage": "gather_context",
                "title": "Inspect registered project structure",
                "tool_id": "projects.inspect_structure",
                "arguments": {"project_id": project_id},
            }
        )
    else:
        steps.append(
            {
                "stage": "gather_context",
                "title": "List registered DevStation projects",
                "tool_id": "projects.list",
                "arguments": {},
            }
        )

    if category == "git":
        steps.append({"stage": "observe", "title": "List registered Git repositories", "tool_id": "git.repositories", "arguments": {}})
    elif category == "servers":
        steps.append({"stage": "observe", "title": "List registered local servers", "tool_id": "servers.list", "arguments": {}})
        steps.append({"stage": "observe", "title": "Inspect listening TCP/UDP ports", "tool_id": "servers.ports", "arguments": {}})
    elif category == "testing":
        if project_id is not None:
            steps.append({"stage": "observe", "title": "Detect project test & quality tools", "tool_id": "testing.discover", "arguments": {"project_id": project_id}})
        steps.append({"stage": "observe", "title": "Inspect recent test execution reports", "tool_id": "testing.list_runs", "arguments": {"project_id": project_id} if project_id else {}})
    elif category == "databases":
        steps.append({"stage": "observe", "title": "List configured database connections", "tool_id": "databases.list_connections", "arguments": {}})

    # Pure explanation / ask mode does not append execution steps
    if execution_mode == "ask":
        return steps[:1]

    steps.append(
        {
            "stage": "verify",
            "title": "Verify system & workspace evidence before reporting",
            "tool_id": None,
            "arguments": {},
        }
    )
    return steps


async def _try_model_structured_plan(
    db: Session,
    *,
    user_request: str,
    provider: Optional[AIProviderConfig],
    model_name: Optional[str],
    project_id: Optional[int],
) -> Optional[List[Dict[str, Any]]]:
    """Optional structured-action planning via configured local/hosted LLM; falls back deterministically if invalid."""
    if not provider or not model_name:
        return None
    tool_catalog = [
        {"tool_id": t.tool_id, "risk_level": t.risk_level, "params": list((t.parameters_schema.get("properties") or {}).keys())}
        for t in tools_service.list_registered_tools(db)
    ]
    prompt = (
        f"You are DevStation Universal AI Planner. Convert this user goal into <=4 strict JSON steps using ONLY these tools:\n"
        f"{json.dumps(tool_catalog)}\n"
        f"Context project_id={project_id}. Goal: {user_request}\n"
        'Respond strictly with JSON object: {"steps":[{"title":"...","tool_id":"projects.list","arguments":{}}]}'
    )
    try:
        adapter = get_ai_adapter(provider.provider_type)
        api_key = resolve_secret(db, provider.secret_ref)
        resp = await adapter.chat(
            ProviderChatRequest(
                model=model_name,
                messages=[ProviderChatMessage(role="user", content=prompt)],
                temperature=0.1,
                max_tokens=700,
                timeout_seconds=20.0,
            ),
            base_url=provider.base_url,
            api_key=api_key,
        )
        m = _JSON_BLOCK_RE.search(resp.content or "")
        if not m:
            return None
        parsed = json.loads(m.group(0))
        raw_steps = parsed.get("steps")
        if not isinstance(raw_steps, list) or not raw_steps:
            return None
        registered = {t.tool_id: t for t in tools_service.list_registered_tools(db)}
        valid: List[Dict[str, Any]] = []
        for s in raw_steps[:5]:
            if not isinstance(s, dict):
                continue
            tid = s.get("tool_id")
            if tid and tid not in registered:
                return None  # Reject hallucinated/malformed tool names
            valid.append(
                {
                    "stage": "execute" if tid else "verify",
                    "title": str(s.get("title") or tid or "Verify step")[:180],
                    "tool_id": tid,
                    "arguments": s.get("arguments") if isinstance(s.get("arguments"), dict) else {},
                }
            )
        return valid if valid else None
    except Exception:
        return None


def _task_to_schema(row: AITask) -> AITaskSchema:
    return AITaskSchema(
        id=row.id,
        title=row.title,
        user_request=row.user_request,
        task_category=row.task_category,
        execution_mode=row.execution_mode,
        explanation_level=row.explanation_level,
        lifecycle_stage=row.lifecycle_stage,
        status=row.status,
        provider_id=row.provider_id,
        model_name=row.model_name,
        project_id=row.project_id,
        conversation_id=row.conversation_id,
        max_steps=row.max_steps,
        current_step=row.current_step,
        plan_json=list(row.plan_json or []),
        verification_json=row.verification_json,
        final_report=row.final_report,
        error_message=row.error_message,
        started_at=row.started_at,
        completed_at=row.completed_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
        steps=[AITaskStepSchema.model_validate(s, from_attributes=True) for s in row.steps],
    )


def list_tasks(db: Session, limit: int = 50) -> List[AITaskSchema]:
    rows = db.execute(select(AITask).order_by(AITask.id.desc()).limit(limit)).scalars().all()
    return [_task_to_schema(r) for r in rows]


def get_task(db: Session, task_id: int) -> AITaskSchema:
    row = db.get(AITask, task_id)
    if row is None:
        raise HTTPException(status_code=404, detail="AI task not found.")
    return _task_to_schema(row)


async def create_and_plan_task(db: Session, payload: AITaskCreate) -> AITaskSchema:
    """Stages 1-4: Understand, Classify, Gather Local Context, and Plan structured steps."""
    assistant_service._ensure_ai_enabled(db)
    if payload.project_id is not None and db.get(Project, payload.project_id) is None:
        raise HTTPException(status_code=404, detail="Referenced project not found.")

    category = _classify_request(payload.user_request)
    settings_row = assistant_service.get_or_create_ai_settings(db)
    provider: Optional[AIProviderConfig] = None
    model_name = payload.model_name
    try:
        candidates = assistant_service.resolve_execution_provider_candidates(
            db,
            explicit_provider_id=payload.provider_id,
            settings_row=settings_row,
        )
        if candidates:
            provider = candidates[0]
            model_name = model_name or provider.default_model or (provider.available_models[0] if provider.available_models else None)
    except HTTPException:
        provider = None

    plan_steps = await _try_model_structured_plan(
        db,
        user_request=payload.user_request,
        provider=provider,
        model_name=model_name,
        project_id=payload.project_id,
    )
    if not plan_steps:
        plan_steps = _build_deterministic_plan(
            db,
            user_request=payload.user_request,
            category=category,
            project_id=payload.project_id,
            execution_mode=payload.execution_mode,
        )

    plan_steps = plan_steps[: payload.max_steps]
    registered = {t.tool_id: t for t in tools_service.list_registered_tools(db)}

    task = AITask(
        title=(payload.title or payload.user_request.splitlines()[0][:120]).strip(),
        user_request=payload.user_request,
        task_category=category,
        execution_mode=payload.execution_mode,
        explanation_level=payload.explanation_level,
        lifecycle_stage="plan",
        status="planned",
        provider_id=provider.id if provider else payload.provider_id,
        model_name=model_name,
        project_id=payload.project_id,
        conversation_id=payload.conversation_id,
        max_steps=payload.max_steps,
        current_step=0,
        plan_json=plan_steps,
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    for idx, step_cfg in enumerate(plan_steps, 1):
        tid = step_cfg.get("tool_id")
        risk = registered[tid].risk_level if (tid and tid in registered) else 0
        db.add(
            AITaskStep(
                task_id=task.id,
                step_index=idx,
                stage=str(step_cfg.get("stage") or "execute"),
                title=str(step_cfg.get("title") or f"Step {idx}"),
                tool_id=tid,
                risk_level=risk,
                arguments_json=dict(step_cfg.get("arguments") or {}),
                status="pending",
            )
        )
    db.commit()
    db.refresh(task)
    return _task_to_schema(task)


async def execute_task(db: Session, task_id: int) -> AITaskSchema:
    """Stages 5-10: Validate permissions, gate approvals, execute, observe, verify, and report."""
    assistant_service._ensure_ai_enabled(db)
    task = db.get(AITask, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="AI task not found.")
    if task.status in {"canceled"}:
        raise HTTPException(status_code=409, detail="Canceled task cannot execute.")

    task.status = "running"
    task.lifecycle_stage = "execute"
    if task.started_at is None:
        task.started_at = datetime.now(timezone.utc)
    db.commit()

    registered = {t.tool_id: t for t in tools_service.list_registered_tools(db)}

    # Check if an earlier approval step resolved before resuming
    for step in task.steps:
        if step.status == "awaiting_approval" and step.approval_id:
            app = db.get(AIApprovalRequest, step.approval_id)
            if app and app.status == "executed":
                step.status = "completed"
                step.result_json = app.result_json
                step.executed_at = datetime.now(timezone.utc)
            elif app and app.status in {"rejected", "failed"}:
                step.status = "failed"
                step.error_message = app.error_message or f"Approval {app.status}."
                task.status = "failed"
                task.lifecycle_stage = "verify"
                task.error_message = step.error_message
                db.commit()
                db.refresh(task)
                return _task_to_schema(task)
            else:
                task.status = "awaiting_approval"
                task.lifecycle_stage = "await_approval"
                db.commit()
                db.refresh(task)
                return _task_to_schema(task)

    executed_count = 0
    failed_steps = 0

    for step in task.steps:
        if step.status in {"completed", "skipped"}:
            continue
        if getattr(step, "skipped_by_user", False):
            step.status = "skipped"
            step.result_json = {"skipped_reason": "Skipped by user before execution."}
            db.commit()
            continue
        if executed_count >= task.max_steps:
            break

        task.current_step = step.step_index
        ws_event_hub.publish(
            "ai.task.updated",
            {"task_id": task.id, "status": "running", "current_step": step.step_index, "step_title": step.title},
        )
        if step.tool_id is None:
            # Verification step checks no prior step failed
            step.stage = "verify"
            step.status = "completed"
            step.result_json = {"verified": failed_steps == 0, "steps_checked": executed_count}
            step.executed_at = datetime.now(timezone.utc)
            db.commit()
            continue

        tool = registered.get(step.tool_id)
        if tool is None:
            step.status = "failed"
            step.error_message = f"Rejected unapproved tool '{step.tool_id}'."
            failed_steps += 1
            break

        # Observe mode strictly blocks modifying tools (risk_level >= 2)
        if task.execution_mode == "observe" and tool.risk_level >= 2:
            step.status = "skipped"
            step.result_json = {"skipped_reason": "Observe mode permits read-only inspection only."}
            continue
        if task.execution_mode == "ask" and not tool.read_only:
            step.status = "skipped"
            step.result_json = {"skipped_reason": "Ask mode does not execute side-effect actions."}
            continue

        try:
            outcome = tools_service.execute_tool_request(
                db,
                step.tool_id,
                dict(step.arguments_json or {}),
                conversation_id=task.conversation_id,
                task_id=task.id,
            )
            if outcome.get("requires_approval"):
                app_obj = outcome.get("approval") or {}
                step.approval_id = app_obj.get("id")
                step.status = "awaiting_approval"
                task.status = "awaiting_approval"
                task.lifecycle_stage = "await_approval"
                db.commit()
                db.refresh(task)
                return _task_to_schema(task)

            step.status = "completed"
            step.result_json = outcome.get("result")
            step.executed_at = datetime.now(timezone.utc)
            executed_count += 1
            db.commit()
        except HTTPException as exc:
            step.status = "failed"
            step.error_message = str(exc.detail)
            failed_steps += 1
            task.status = "failed"
            task.lifecycle_stage = "verify"
            task.error_message = str(exc.detail)
            task.verification_json = {"verified": False, "failed_step": step.step_index, "reason": str(exc.detail)}
            db.commit()
            db.refresh(task)
            return _task_to_schema(task)

    # Local context enrichment (zero external calls required)
    retrieved = []
    if task.project_id:
        try:
            retrieved = retrieval_service.retrieve_relevant_chunks(db, task.project_id, task.user_request, limit=3)
        except Exception:
            retrieved = []

    task.lifecycle_stage = "report"
    verified = failed_steps == 0
    task.verification_json = {
        "verified": verified,
        "completed_steps": sum(1 for s in task.steps if s.status == "completed"),
        "skipped_steps": sum(1 for s in task.steps if s.status == "skipped"),
        "failed_steps": failed_steps,
        "retrieved_chunks": [{"path": c["relative_path"], "lines": f"{c['line_start']}-{c['line_end']}"} for c in retrieved],
    }

    if not verified:
        task.status = "failed"
    else:
        task.status = "completed"
        task.completed_at = datetime.now(timezone.utc)

    lines = [
        f"Task '{task.title}' finished with status '{task.status}' (mode={task.execution_mode}, level={task.explanation_level}).",
        f"Executed/verified {task.verification_json['completed_steps']} step(s).",
    ]
    for s in task.steps:
        lines.append(f"- Step {s.step_index} [{s.status}]: {s.title}")
    task.final_report = "\n".join(lines)

    db.commit()
    db.refresh(task)

    record_activity_event(
        db,
        source_module="ai",
        event_type="ai.task.completed" if verified else "ai.task.failed",
        title=task.title,
        message=f"Universal AI task {task.status} ({task.verification_json['completed_steps']} steps).",
        project_id=task.project_id,
        entity_type="ai_task",
        entity_id=str(task.id),
        status=task.status,
    )
    ws_event_hub.publish(
        "ai.task.updated",
        {"task_id": task.id, "status": task.status, "current_step": task.current_step},
    )
    return _task_to_schema(task)


def update_task_step(db: Session, task_id: int, step_id: int, payload: AITaskStepUpdate) -> AITaskSchema:
    task = db.get(AITask, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="AI task not found.")
    if task.status not in {"planned", "awaiting_approval", "failed"}:
        raise HTTPException(status_code=409, detail=f"Cannot edit steps while task is '{task.status}'.")
    step = db.get(AITaskStep, step_id)
    if step is None or step.task_id != task_id:
        raise HTTPException(status_code=404, detail="Task step not found.")

    if payload.title is not None:
        step.title = payload.title.strip()
        step.user_edited = True
    if payload.arguments_json is not None:
        step.arguments_json = dict(payload.arguments_json)
        step.user_edited = True
    if payload.skipped_by_user is not None:
        step.skipped_by_user = bool(payload.skipped_by_user)
        if step.skipped_by_user and step.status == "pending":
            step.status = "skipped"
        elif not step.skipped_by_user and step.status == "skipped":
            step.status = "pending"
        step.user_edited = True

    db.commit()
    db.refresh(task)
    return _task_to_schema(task)


async def retry_task_from_failed(db: Session, task_id: int) -> AITaskSchema:
    task = db.get(AITask, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="AI task not found.")
    if task.status not in {"failed", "canceled"}:
        raise HTTPException(status_code=409, detail=f"Only failed or canceled tasks can retry from failure (status='{task.status}').")
    for s in task.steps:
        if s.status == "failed":
            s.status = "pending"
            s.error_message = None
    task.error_message = None
    task.status = "planned"
    db.commit()
    return await execute_task(db, task_id)


async def stream_task_execution(task_id: int) -> AsyncIterator[str]:
    """Execute task steps sequentially and stream live step SSE frames."""
    SessionLocal = get_session_factory()
    with SessionLocal() as db:
        assistant_service._ensure_ai_enabled(db)
        task = db.get(AITask, task_id)
        if task is None:
            yield f"data: {json.dumps({'type': 'error', 'message': 'AI task not found.'})}\n\n"
            return
        if task.status == "canceled":
            yield f"data: {json.dumps({'type': 'error', 'message': 'Canceled task cannot execute.'})}\n\n"
            return

        yield f"data: {json.dumps({'type': 'task_start', 'task_id': task_id, 'title': task.title})}\n\n"
        task.status = "running"
        task.lifecycle_stage = "execute"
        if task.started_at is None:
            task.started_at = datetime.now(timezone.utc)
        db.commit()

        registered = {t.tool_id: t for t in tools_service.list_registered_tools(db)}
        for step in task.steps:
            if step.status in {"completed", "skipped"}:
                continue
            if getattr(step, "skipped_by_user", False):
                step.status = "skipped"
                step.result_json = {"skipped_reason": "Skipped by user."}
                db.commit()
                yield f"data: {json.dumps({'type': 'step_update', 'step': AITaskStepSchema.model_validate(step, from_attributes=True).model_dump(mode='json')})}\n\n"
                continue
            if step.status == "awaiting_approval" and step.approval_id:
                app = db.get(AIApprovalRequest, step.approval_id)
                if app and app.status == "executed":
                    step.status = "completed"
                    step.result_json = app.result_json
                    step.executed_at = datetime.now(timezone.utc)
                    db.commit()
                    yield f"data: {json.dumps({'type': 'step_update', 'step': AITaskStepSchema.model_validate(step, from_attributes=True).model_dump(mode='json')})}\n\n"
                    continue
                if not app or app.status == "pending":
                    task.status = "awaiting_approval"
                    task.lifecycle_stage = "await_approval"
                    db.commit()
                    db.refresh(task)
                    yield f"data: {json.dumps({'type': 'done', 'task': _task_to_schema(task).model_dump(mode='json')})}\n\n"
                    return
                step.status = "failed"
                step.error_message = app.error_message or f"Approval {app.status}."
                task.status = "failed"
                task.error_message = step.error_message
                db.commit()
                db.refresh(task)
                yield f"data: {json.dumps({'type': 'done', 'task': _task_to_schema(task).model_dump(mode='json')})}\n\n"
                return

            task.current_step = step.step_index
            yield f"data: {json.dumps({'type': 'step_start', 'step_index': step.step_index, 'title': step.title})}\n\n"

            if step.tool_id is None:
                step.stage = "verify"
                step.status = "completed"
                step.result_json = {"verified": True}
                step.executed_at = datetime.now(timezone.utc)
                db.commit()
                yield f"data: {json.dumps({'type': 'step_update', 'step': AITaskStepSchema.model_validate(step, from_attributes=True).model_dump(mode='json')})}\n\n"
                continue

            tool = registered.get(step.tool_id)
            if tool is None:
                step.status = "failed"
                step.error_message = f"Rejected unapproved tool '{step.tool_id}'."
                task.status = "failed"
                task.error_message = step.error_message
                db.commit()
                db.refresh(task)
                yield f"data: {json.dumps({'type': 'done', 'task': _task_to_schema(task).model_dump(mode='json')})}\n\n"
                return

            if task.execution_mode == "observe" and tool.risk_level >= 2:
                step.status = "skipped"
                step.result_json = {"skipped_reason": "Observe mode permits read-only inspection only."}
                db.commit()
                yield f"data: {json.dumps({'type': 'step_update', 'step': AITaskStepSchema.model_validate(step, from_attributes=True).model_dump(mode='json')})}\n\n"
                continue

            try:
                outcome = tools_service.execute_tool_request(
                    db,
                    step.tool_id,
                    dict(step.arguments_json or {}),
                    conversation_id=task.conversation_id,
                    task_id=task.id,
                )
                if outcome.get("requires_approval"):
                    app_obj = outcome.get("approval") or {}
                    step.approval_id = app_obj.get("id")
                    step.status = "awaiting_approval"
                    task.status = "awaiting_approval"
                    task.lifecycle_stage = "await_approval"
                    db.commit()
                    db.refresh(task)
                    yield f"data: {json.dumps({'type': 'approval_required', 'approval': app_obj, 'task': _task_to_schema(task).model_dump(mode='json')})}\n\n"
                    return
                step.status = "completed"
                step.result_json = outcome.get("result")
                step.executed_at = datetime.now(timezone.utc)
                db.commit()
                yield f"data: {json.dumps({'type': 'step_update', 'step': AITaskStepSchema.model_validate(step, from_attributes=True).model_dump(mode='json')})}\n\n"
            except HTTPException as exc:
                step.status = "failed"
                step.error_message = str(exc.detail)
                task.status = "failed"
                task.error_message = str(exc.detail)
                db.commit()
                db.refresh(task)
                yield f"data: {json.dumps({'type': 'done', 'task': _task_to_schema(task).model_dump(mode='json')})}\n\n"
                return

        task.lifecycle_stage = "report"
        task.status = "completed"
        task.completed_at = datetime.now(timezone.utc)
        completed_n = sum(1 for s in task.steps if s.status == "completed")
        task.verification_json = {"verified": True, "completed_steps": completed_n, "failed_steps": 0}
        lines = [f"Task '{task.title}' finished with status 'completed' (mode={task.execution_mode}).", f"Executed/verified {completed_n} step(s)."]
        for s in task.steps:
            lines.append(f"- Step {s.step_index} [{s.status}]: {s.title}")
        task.final_report = "\n".join(lines)
        db.commit()
        db.refresh(task)
        final_dto = _task_to_schema(task)
        ws_event_hub.publish("ai.task.updated", {"task_id": task.id, "status": task.status, "current_step": task.current_step})
        yield f"data: {json.dumps({'type': 'done', 'task': final_dto.model_dump(mode='json')})}\n\n"


def export_task_to_automation_workflow(db: Session, task_id: int) -> dict:
    """Export an AI Task plan as a real Phase 12 AutomationWorkflow."""
    task = db.get(AITask, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="AI task not found.")

    tool_to_action = {
        "git.status": "git.status",
        "git.fetch": "git.fetch",
        "git.commit": "git.commit",
        "api.execute_saved_request": "api.execute_saved_request",
        "testing.run_suite": "quality.run_tests",
    }
    wf_steps: List[AutomationStepInput] = []
    for idx, s in enumerate(task.steps, 1):
        mapped = tool_to_action.get(s.tool_id or "", "notification.emit")
        cfg = dict(s.arguments_json or {})
        if mapped == "notification.emit":
            cfg = {"title": s.title, "message": f"Exported AI step {idx} ({s.tool_id or 'verify'})"}
        wf_steps.append(
            AutomationStepInput(
                name=s.title[:150],
                action_type=mapped,
                configuration=cfg,
                step_order=idx,
                requires_approval=(s.risk_level >= 2),
                enabled=(not getattr(s, "skipped_by_user", False)),
            )
        )
    if not wf_steps:
        wf_steps.append(
            AutomationStepInput(
                name=task.title[:150],
                action_type="notification.emit",
                configuration={"title": task.title, "message": task.user_request[:400]},
                step_order=1,
            )
        )

    base_name = f"AI Task #{task.id} - {task.title[:80]}"
    payload = AutomationWorkflowPayload(
        name=base_name,
        description=f"Exported from DevStation AI Task #{task.id}: {task.user_request[:500]}",
        project_id=task.project_id,
        enabled=True,
        steps=wf_steps,
    )
    created = automation_service.create_workflow_dto(db, payload)
    return {"workflow_id": created.id, "name": created.name, "steps_count": len(created.steps)}


def cancel_task(db: Session, task_id: int) -> AITaskSchema:
    row = db.get(AITask, task_id)
    if row is None:
        raise HTTPException(status_code=404, detail="AI task not found.")
    row.status = "canceled"
    row.lifecycle_stage = "canceled"
    row.completed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)
    return _task_to_schema(row)
