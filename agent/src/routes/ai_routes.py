"""FastAPI routes for Optional & Modular DevStation AI Assistant (/api/v1/ai)."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Body, Depends, Query
from fastapi.responses import PlainTextResponse, Response, StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from database.connection import get_db
from src.ai import (
    assistant_service,
    browser_service,
    context_service,
    editing_service,
    integrations_service,
    local_engine_manager,
    memory_service,
    orchestrator_service,
    retrieval_service,
    tools_service,
)
from src.ai.modes import list_assistant_modes
from src.ai.providers.registry import list_supported_provider_types
from src.ai.schemas import (
    AIApprovalSchema,
    AIBrowserPermissionCreate,
    AIBrowserPermissionSchema,
    AIConversationCreate,
    AIConversationDetailSchema,
    AIConversationSchema,
    AIConversationUpdate,
    AIFileSnapshotSchema,
    AIIntegrationCreate,
    AIIntegrationSchema,
    AIMemoryCreate,
    AIMemorySchema,
    AIMemoryUpdate,
    AIModelEntry,
    AIModelRecordSchema,
    AIProposedFileEditRequest,
    AIProviderCreate,
    AIProviderSchema,
    AIProviderTestResult,
    AIProviderUpdate,
    AISendMessageRequest,
    AISettingsSchema,
    AISettingsUpdate,
    AITaskCreate,
    AITaskSchema,
    AITaskStepUpdate,
    AIToolDefinitionSchema,
    AIToolExecuteRequest,
    AIToolExecutionSchema,
    AIToolPermissionSchema,
    AIToolPermissionUpdate,
    AIUsageRecordSchema,
    AIUsageSummarySchema,
    ApprovalApproveRequest,
    BrowserActionRequest,
    ContextPreviewRequest,
    ContextPreviewResponse,
    HardwareProfileSchema,
    LocalEngineStatusSchema,
    MemorySyncRulesRequest,
    ModelBenchmarkRequest,
    ModelRecommendationSchema,
    ModelTuneRequest,
    OllamaPullRequest,
    RedactionTestRequest,
    RegenerateRequest,
    UsagePruneRequest,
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


@router.post("/conversations/{conversation_id}/messages/{message_id}/regenerate")
async def regenerate_message(
    conversation_id: int,
    message_id: int,
    payload: Optional[RegenerateRequest] = Body(default=None),
    db: Session = Depends(get_db),
) -> dict:
    return await assistant_service.regenerate_message(db, conversation_id, message_id, payload)


@router.post("/conversations/{conversation_id}/messages/{message_id}/branch", response_model=AIConversationDetailSchema, status_code=201)
def branch_conversation(
    conversation_id: int,
    message_id: int,
    db: Session = Depends(get_db),
) -> AIConversationDetailSchema:
    return assistant_service.branch_conversation(db, conversation_id, message_id)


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


@router.get("/context/files/{project_id}")
def list_context_files(
    project_id: int,
    q: str = Query(default=""),
    limit: int = Query(default=40, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[str]:
    return context_service.list_project_mention_files(db, project_id, query=q, limit=limit)


@router.post("/context/redaction-test")
def test_redaction(payload: RedactionTestRequest, db: Session = Depends(get_db)) -> dict:
    return context_service.test_redaction_rules(
        db,
        sample_text=payload.sample_text,
        extra_patterns=payload.custom_patterns,
    )


# --- Tools, Assisted Edits & Approvals ---

@router.get("/tools", response_model=List[AIToolDefinitionSchema])
def list_tools(db: Session = Depends(get_db)) -> List[AIToolDefinitionSchema]:
    return tools_service.list_registered_tools(db)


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


@router.get("/edits/snapshots", response_model=List[AIFileSnapshotSchema])
def list_file_snapshots(
    project_id: Optional[int] = Query(default=None),
    limit: int = Query(default=40, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[AIFileSnapshotSchema]:
    return editing_service.list_snapshots(db, project_id=project_id, limit=limit)


@router.post("/edits/snapshots/{snapshot_id}/undo", response_model=AIFileSnapshotSchema)
def undo_file_snapshot(snapshot_id: int, db: Session = Depends(get_db)) -> AIFileSnapshotSchema:
    return editing_service.undo_snapshot(db, snapshot_id)


@router.get("/approvals", response_model=List[AIApprovalSchema])
def list_approvals(
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[AIApprovalSchema]:
    return tools_service.list_approvals(db, status_filter=status)


@router.post("/approvals/{approval_id}/approve", response_model=AIApprovalSchema)
def approve_action(
    approval_id: int,
    payload: Optional[ApprovalApproveRequest] = Body(default=None),
    db: Session = Depends(get_db),
) -> AIApprovalSchema:
    return tools_service.approve_request(
        db,
        approval_id,
        approved_hunks=(payload.approved_hunks if payload else None),
    )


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


@router.get("/usage/export")
def export_usage(
    format: str = Query(default="json", pattern="^(json|csv)$"),
    db: Session = Depends(get_db),
) -> Response:
    content, media_type = assistant_service.export_usage_report(db, fmt=format)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="devstation_ai_usage.{format}"'},
    )


@router.post("/usage/prune")
def prune_usage(payload: UsagePruneRequest, db: Session = Depends(get_db)) -> dict:
    return assistant_service.prune_usage_and_history(db, wipe_all=payload.wipe_all)


# --- Universal AI: Local Engines, Hardware & Models ---

@router.get("/engines", response_model=List[LocalEngineStatusSchema])
async def get_local_engines() -> List[LocalEngineStatusSchema]:
    return await local_engine_manager.detect_local_engines()


@router.get("/hardware", response_model=HardwareProfileSchema)
def get_hardware_profile() -> HardwareProfileSchema:
    return local_engine_manager.detect_hardware_profile()


@router.get("/models/recommendations", response_model=List[ModelRecommendationSchema])
def get_model_recommendations() -> List[ModelRecommendationSchema]:
    return local_engine_manager.recommend_models_for_hardware()


@router.get("/models/records", response_model=List[AIModelRecordSchema])
def list_model_records(db: Session = Depends(get_db)) -> List[AIModelRecordSchema]:
    return local_engine_manager.list_model_records(db)


@router.post("/models/memory-state")
async def set_ollama_model_state(
    payload: dict,
    db: Session = Depends(get_db),
) -> dict:
    return await local_engine_manager.toggle_ollama_model_memory(
        db,
        provider_id=int(payload["provider_id"]),
        model_id=str(payload["model_id"]),
        load=bool(payload.get("load", True)),
        num_gpu=payload.get("num_gpu"),
    )


@router.post("/models/ollama/pull")
async def pull_ollama_model(payload: OllamaPullRequest, db: Session = Depends(get_db)) -> StreamingResponse:
    base_url, api_key = local_engine_manager.validate_ollama_pull_target(db, payload.provider_id)
    return StreamingResponse(
        local_engine_manager.stream_ollama_pull(
            payload.provider_id,
            payload.model_id,
            base_url=base_url,
            api_key=api_key,
        ),
        media_type="text/event-stream",
    )


@router.delete("/models/{model_record_id}")
async def delete_model_record(model_record_id: int, db: Session = Depends(get_db)) -> dict:
    return await local_engine_manager.delete_model_record(db, model_record_id)


@router.post("/models/benchmark")
async def benchmark_ai_model(payload: ModelBenchmarkRequest, db: Session = Depends(get_db)) -> dict:
    return await local_engine_manager.benchmark_model(db, payload)


@router.post("/models/tune", response_model=AIModelRecordSchema)
def tune_ai_model(payload: ModelTuneRequest, db: Session = Depends(get_db)) -> AIModelRecordSchema:
    return local_engine_manager.tune_model(db, payload)


# --- Universal AI: 10-Stage Autonomous Tasks ---

@router.get("/tasks", response_model=List[AITaskSchema])
def list_ai_tasks(limit: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db)) -> List[AITaskSchema]:
    return orchestrator_service.list_tasks(db, limit=limit)


@router.post("/tasks", response_model=AITaskSchema, status_code=201)
async def create_and_plan_task(payload: AITaskCreate, db: Session = Depends(get_db)) -> AITaskSchema:
    return await orchestrator_service.create_and_plan_task(db, payload)


@router.get("/tasks/{task_id}", response_model=AITaskSchema)
def get_ai_task(task_id: int, db: Session = Depends(get_db)) -> AITaskSchema:
    return orchestrator_service.get_task(db, task_id)


@router.post("/tasks/{task_id}/execute", response_model=AITaskSchema)
async def execute_ai_task(task_id: int, db: Session = Depends(get_db)) -> AITaskSchema:
    return await orchestrator_service.execute_task(db, task_id)


@router.post("/tasks/{task_id}/cancel", response_model=AITaskSchema)
def cancel_ai_task(task_id: int, db: Session = Depends(get_db)) -> AITaskSchema:
    return orchestrator_service.cancel_task(db, task_id)


@router.patch("/tasks/{task_id}/steps/{step_id}", response_model=AITaskSchema)
def update_ai_task_step(
    task_id: int,
    step_id: int,
    payload: AITaskStepUpdate,
    db: Session = Depends(get_db),
) -> AITaskSchema:
    return orchestrator_service.update_task_step(db, task_id, step_id, payload)


@router.post("/tasks/{task_id}/retry", response_model=AITaskSchema)
async def retry_ai_task(task_id: int, db: Session = Depends(get_db)) -> AITaskSchema:
    return await orchestrator_service.retry_task_from_failed(db, task_id)


@router.post("/tasks/{task_id}/execute-stream")
async def execute_ai_task_stream(task_id: int) -> StreamingResponse:
    return StreamingResponse(
        orchestrator_service.stream_task_execution(task_id),
        media_type="text/event-stream",
    )


@router.post("/tasks/{task_id}/export-workflow")
def export_ai_task_workflow(task_id: int, db: Session = Depends(get_db)) -> dict:
    return orchestrator_service.export_task_to_automation_workflow(db, task_id)


# --- Universal AI: Permissions & Tool Execution Audit ---

@router.get("/permissions", response_model=List[AIToolPermissionSchema])
def list_permissions(
    project_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[AIToolPermissionSchema]:
    return tools_service.list_tool_permissions(db, project_id=project_id)


@router.post("/permissions/revoke-auto-approve")
def revoke_auto_approve(db: Session = Depends(get_db)) -> dict:
    return tools_service.revoke_all_auto_approve(db)


@router.put("/permissions/{tool_id}", response_model=AIToolPermissionSchema)
def update_permission(
    tool_id: str,
    payload: AIToolPermissionUpdate,
    db: Session = Depends(get_db),
) -> AIToolPermissionSchema:
    return tools_service.update_tool_permission(db, tool_id, payload)


@router.get("/executions", response_model=List[AIToolExecutionSchema])
def list_tool_executions(limit: int = Query(default=100, ge=1, le=500), db: Session = Depends(get_db)) -> List[AIToolExecutionSchema]:
    return tools_service.list_tool_executions(db, limit=limit)


# --- Universal AI: Local Project Indexing & Retrieval ---

@router.post("/context/index/{project_id}")
def index_project_context(project_id: int, db: Session = Depends(get_db)) -> dict:
    return retrieval_service.index_project_chunks(db, project_id)


@router.get("/context/search/{project_id}")
def search_project_context(
    project_id: int,
    q: str = Query(..., min_length=1),
    limit: int = Query(default=6, ge=1, le=20),
    db: Session = Depends(get_db),
) -> List[dict]:
    return retrieval_service.retrieve_relevant_chunks(db, project_id, q, limit=limit)


@router.get("/context/index/{project_id}/stats")
def get_project_index_stats(project_id: int, db: Session = Depends(get_db)) -> dict:
    return retrieval_service.get_project_index_stats(db, project_id)


@router.delete("/context/index/{project_id}")
def clear_project_index(project_id: int, db: Session = Depends(get_db)) -> dict:
    return retrieval_service.clear_project_index(db, project_id)


# --- Universal AI: User-Controlled Memory ---

@router.get("/memory", response_model=List[AIMemorySchema])
def list_ai_memories(
    memory_type: Optional[str] = Query(default=None),
    project_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[AIMemorySchema]:
    return memory_service.list_memories(db, memory_type=memory_type, project_id=project_id, status_filter=status)


@router.post("/memory", response_model=AIMemorySchema, status_code=201)
def create_ai_memory(payload: AIMemoryCreate, db: Session = Depends(get_db)) -> AIMemorySchema:
    return memory_service.create_memory(db, payload)


@router.post("/memory/{memory_id}/approve", response_model=AIMemorySchema)
def approve_proposed_memory(memory_id: int, db: Session = Depends(get_db)) -> AIMemorySchema:
    return memory_service.decide_proposed_memory(db, memory_id, approved=True)


@router.post("/memory/{memory_id}/reject", response_model=AIMemorySchema)
def reject_proposed_memory(memory_id: int, db: Session = Depends(get_db)) -> AIMemorySchema:
    return memory_service.decide_proposed_memory(db, memory_id, approved=False)


@router.get("/memory/rules-file")
def read_project_rules(project_id: int = Query(...), db: Session = Depends(get_db)) -> dict:
    return memory_service.read_project_rules_file(db, project_id)


@router.post("/memory/sync-rules")
def sync_memory_rules(payload: MemorySyncRulesRequest, db: Session = Depends(get_db)) -> dict:
    return memory_service.sync_memory_to_rules_file(
        db,
        project_id=payload.project_id,
        target_file=payload.target_file,
    )


@router.patch("/memory/{memory_id}", response_model=AIMemorySchema)
def update_ai_memory(memory_id: int, payload: AIMemoryUpdate, db: Session = Depends(get_db)) -> AIMemorySchema:
    return memory_service.update_memory(db, memory_id, payload)


@router.delete("/memory/{memory_id}")
def delete_ai_memory(memory_id: int, db: Session = Depends(get_db)) -> dict:
    return memory_service.delete_memory(db, memory_id)


# --- Universal AI: Authorized Website & Browser Control ---

@router.get("/browser/status")
def browser_status() -> dict:
    exe = browser_service.detect_browser_executable()
    return {"browser_available": bool(exe), "executable": exe}


@router.get("/browser/permissions", response_model=List[AIBrowserPermissionSchema])
def list_browser_permissions(db: Session = Depends(get_db)) -> List[AIBrowserPermissionSchema]:
    return browser_service.list_browser_permissions(db)


@router.post("/browser/permissions", response_model=AIBrowserPermissionSchema, status_code=201)
def upsert_browser_permission(
    payload: AIBrowserPermissionCreate,
    db: Session = Depends(get_db),
) -> AIBrowserPermissionSchema:
    return browser_service.upsert_browser_permission(db, payload)


@router.delete("/browser/permissions/{perm_id}")
def delete_browser_permission(perm_id: int, db: Session = Depends(get_db)) -> dict:
    return browser_service.delete_browser_permission(db, perm_id)


@router.post("/browser/action")
async def run_browser_action(payload: BrowserActionRequest, db: Session = Depends(get_db)) -> dict:
    return await browser_service.execute_browser_action(db, payload)


# --- Universal AI: Software Integrations & MCP Ecosystem ---

@router.get("/integrations/software")
def list_builtin_software(db: Session = Depends(get_db)) -> List[dict]:
    return integrations_service.probe_builtin_software_connectors(db)


@router.get("/integrations", response_model=List[AIIntegrationSchema])
def list_ai_integrations(db: Session = Depends(get_db)) -> List[AIIntegrationSchema]:
    return integrations_service.list_integrations(db)


@router.post("/integrations", response_model=AIIntegrationSchema, status_code=201)
def register_ai_integration(
    payload: AIIntegrationCreate,
    db: Session = Depends(get_db),
) -> AIIntegrationSchema:
    return integrations_service.register_integration(db, payload)


@router.post("/integrations/{integration_id}/test", response_model=AIIntegrationSchema)
async def test_ai_integration(integration_id: int, db: Session = Depends(get_db)) -> AIIntegrationSchema:
    return await integrations_service.test_and_discover_integration(db, integration_id)


@router.patch("/integrations/{integration_id}", response_model=AIIntegrationSchema)
def toggle_ai_integration(
    integration_id: int,
    payload: dict,
    db: Session = Depends(get_db),
) -> AIIntegrationSchema:
    return integrations_service.toggle_integration(db, integration_id, bool(payload.get("enabled", True)))


@router.delete("/integrations/{integration_id}")
def delete_ai_integration(integration_id: int, db: Session = Depends(get_db)) -> dict:
    return integrations_service.delete_integration(db, integration_id)
