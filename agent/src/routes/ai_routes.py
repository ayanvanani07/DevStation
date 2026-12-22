"""FastAPI routes for Optional & Modular DevStation AI Assistant (/api/v1/ai)."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from database.connection import get_db
from src.ai import assistant_service, editing_service, tools_service
from src.ai.modes import list_assistant_modes
from src.ai.providers.registry import list_supported_provider_types
from src.ai.schemas import (
    AIApprovalSchema,
    AIConversationCreate,
    AIConversationDetailSchema,
    AIConversationSchema,
    AIConversationUpdate,
    AIModelEntry,
    AIProposedFileEditRequest,
    AIProviderCreate,
    AIProviderSchema,
    AIProviderTestResult,
    AIProviderUpdate,
    AISendMessageRequest,
    AISettingsSchema,
    AISettingsUpdate,
    AIToolDefinitionSchema,
    AIToolExecuteRequest,
    AIUsageRecordSchema,
    AIUsageSummarySchema,
    ContextPreviewRequest,
    ContextPreviewResponse,
)
from src.models.project import Project
from src.models.workspace import Workspace

router = APIRouter(prefix="/ai", tags=["ai-assistant"])


# --- Providers & Models ---

@router.get("/providers/types")
def get_provider_types() -> List[dict]:
    return list_supported_provider_types()


@router.get("/providers", response_model=List[AIProviderSchema])
def list_providers(db: Session = Depends(get_db)) -> List[AIProviderSchema]:
    return assistant_service.list_providers(db)


@router.post("/providers", response_model=AIProviderSchema, status_code=201)
def create_provider(
    payload: AIProviderCreate,
    db: Session = Depends(get_db),
) -> AIProviderSchema:
    return assistant_service.create_provider(db, payload)


@router.patch("/providers/{provider_id}", response_model=AIProviderSchema)
def update_provider(
    provider_id: int,
    payload: AIProviderUpdate,
    db: Session = Depends(get_db),
) -> AIProviderSchema:
    return assistant_service.update_provider(db, provider_id, payload)


@router.post("/providers/{provider_id}/test", response_model=AIProviderTestResult)
async def test_provider(
    provider_id: int,
    db: Session = Depends(get_db),
) -> AIProviderTestResult:
    return await assistant_service.test_provider_connection(db, provider_id)


@router.delete("/providers/{provider_id}")
def delete_provider(provider_id: int, db: Session = Depends(get_db)) -> dict:
    return assistant_service.delete_provider(db, provider_id)


@router.get("/models", response_model=List[AIModelEntry])
def list_models(db: Session = Depends(get_db)) -> List[AIModelEntry]:
    return assistant_service.list_available_models(db)


@router.get("/models/available", response_model=List[AIModelEntry])
def list_available_models(db: Session = Depends(get_db)) -> List[AIModelEntry]:
    return assistant_service.list_available_models(db)


@router.get("/modes")
def get_modes() -> List[dict]:
    return list_assistant_modes()


# --- Settings ---

@router.get("/settings", response_model=AISettingsSchema)
def get_settings(db: Session = Depends(get_db)) -> AISettingsSchema:
    return assistant_service.get_ai_settings(db)


@router.put("/settings", response_model=AISettingsSchema)
def update_settings(
    payload: AISettingsUpdate,
    db: Session = Depends(get_db),
) -> AISettingsSchema:
    return assistant_service.update_ai_settings(db, payload)


# --- Conversations & Messages ---

@router.get("/conversations", response_model=List[AIConversationSchema])
def list_conversations(
    search: Optional[str] = Query(default=None),
    project_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[AIConversationSchema]:
    return assistant_service.list_conversations(db, search=search, project_id=project_id)


@router.post("/conversations", response_model=AIConversationSchema, status_code=201)
def create_conversation(
    payload: AIConversationCreate,
    db: Session = Depends(get_db),
) -> AIConversationSchema:
    return assistant_service.create_conversation(db, payload)


@router.get("/conversations/{conversation_id}", response_model=AIConversationDetailSchema)
def get_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
) -> AIConversationDetailSchema:
    return assistant_service.get_conversation_detail(db, conversation_id)


@router.patch("/conversations/{conversation_id}", response_model=AIConversationSchema)
def update_conversation(
    conversation_id: int,
    payload: AIConversationUpdate,
    db: Session = Depends(get_db),
) -> AIConversationSchema:
    return assistant_service.update_conversation(db, conversation_id, payload)


@router.delete("/conversations/{conversation_id}")
def delete_conversation(conversation_id: int, db: Session = Depends(get_db)) -> dict:
    return assistant_service.delete_conversation(db, conversation_id)


@router.get("/conversations/{conversation_id}/export", response_class=PlainTextResponse)
def export_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
) -> PlainTextResponse:
    detail = assistant_service.get_conversation_detail(db, conversation_id)
    lines = [f"# {detail.title}", f"Mode: {detail.mode}", ""]
    for msg in detail.messages:
        lines.append(f"## {msg.role.upper()} ({msg.created_at.isoformat()})")
        lines.append(msg.content or (msg.error_message or ""))
        lines.append("")
    return PlainTextResponse(
        content="\n".join(lines),
        headers={"Content-Disposition": f'attachment; filename="ai_conversation_{conversation_id}.md"'},
    )


@router.post("/conversations/{conversation_id}/messages")
async def send_message(
    conversation_id: int,
    payload: AISendMessageRequest,
    db: Session = Depends(get_db),
) -> dict:
    return await assistant_service.send_chat_message(db, conversation_id, payload)


@router.post("/conversations/{conversation_id}/stream")
async def stream_message(
    conversation_id: int,
    payload: AISendMessageRequest,
) -> StreamingResponse:
    return StreamingResponse(
        assistant_service.stream_chat_events(conversation_id, payload),
        media_type="text/event-stream",
    )


@router.post("/conversations/{conversation_id}/cancel")
def cancel_stream(conversation_id: int) -> dict:
    return assistant_service.cancel_conversation_stream(conversation_id)


# --- Project Context ---

@router.get("/context/projects")
def list_context_projects(db: Session = Depends(get_db)) -> dict:
    projects = db.execute(select(Project).order_by(Project.name.asc())).scalars().all()
    workspaces = db.execute(select(Workspace).order_by(Workspace.name.asc())).scalars().all()
    return {
        "projects": [
            {"id": p.id, "name": p.name, "path": p.path, "primary_technology": p.primary_technology}
            for p in projects
        ],
        "workspaces": [
            {"id": w.id, "name": w.name, "description": w.description}
            for w in workspaces
        ],
    }


@router.post("/context/preview", response_model=ContextPreviewResponse)
def preview_context(
    payload: ContextPreviewRequest,
    db: Session = Depends(get_db),
) -> ContextPreviewResponse:
    return assistant_service.preview_context(db, payload)


# --- Tools, Assisted Edits & Approvals ---

@router.get("/tools", response_model=List[AIToolDefinitionSchema])
def list_tools() -> List[AIToolDefinitionSchema]:
    return tools_service.list_registered_tools()


@router.post("/tools/{tool_id}/execute")
def execute_tool(
    tool_id: str,
    payload: AIToolExecuteRequest,
    db: Session = Depends(get_db),
) -> dict:
    return tools_service.execute_tool_request(
        db, tool_id, payload.arguments, conversation_id=payload.conversation_id
    )


@router.post("/edits/propose", response_model=AIApprovalSchema, status_code=201)
def propose_edit(
    payload: AIProposedFileEditRequest,
    db: Session = Depends(get_db),
) -> AIApprovalSchema:
    return editing_service.propose_file_edit(db, payload)


@router.get("/approvals", response_model=List[AIApprovalSchema])
def list_approvals(
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[AIApprovalSchema]:
    return tools_service.list_approvals(db, status_filter=status)


@router.post("/approvals/{approval_id}/approve", response_model=AIApprovalSchema)
def approve_action(
    approval_id: int,
    db: Session = Depends(get_db),
) -> AIApprovalSchema:
    return tools_service.approve_request(db, approval_id)


@router.post("/approvals/{approval_id}/reject", response_model=AIApprovalSchema)
def reject_action(
    approval_id: int,
    db: Session = Depends(get_db),
) -> AIApprovalSchema:
    return tools_service.reject_request(db, approval_id)


# --- Usage & History ---

@router.get("/usage", response_model=AIUsageSummarySchema)
def get_usage(db: Session = Depends(get_db)) -> AIUsageSummarySchema:
    return assistant_service.get_usage_summary(db)


@router.get("/usage/history", response_model=List[AIUsageRecordSchema])
def get_usage_history(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> List[AIUsageRecordSchema]:
    return assistant_service.list_usage_history(db, limit=limit)
