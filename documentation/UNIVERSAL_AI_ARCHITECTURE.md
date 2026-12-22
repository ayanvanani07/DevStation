# DevStation — Universal AI Architecture

DevStation Universal AI extends Phase 21 into a local-first, zero-mandatory-paid-API orchestration platform integrated directly with DevStation's verified Phases 1–15 services.

## Core Architecture Layers

```text
Frontend Unified Workspace (/assistant/*)
  ├─ AssistantWorkspacePage   (/assistant, /assistant/chat/:id)
  ├─ TasksPage                (/assistant/tasks)
  ├─ ProvidersPage            (/assistant/providers)
  ├─ ModelsHardwarePage       (/assistant/models)
  ├─ ToolsBrowserMCPPage      (/assistant/tools)
  ├─ PermissionsMemoryPage    (/assistant/permissions)
  ├─ HistoryUsagePage         (/assistant/history)
  └─ AssistantSettingsPage    (/assistant/settings)
          │
          ▼ HTTP /api/v1/ai/* + SSE + Scoped Auth (ai.read | ai.chat | ai.execute | ai.manage)
FastAPI Local Agent (agent/src/ai/)
  ├─ orchestrator_service.py  -> 10-Stage Lifecycle (AITask / AITaskStep)
  ├─ local_engine_manager.py  -> Ollama/LM Studio/llama.cpp probing + psutil/nvidia-smi hardware
  ├─ tools_service.py         -> Universal Tool Registry (Risk Levels 0–3) & Audit Trail
  ├─ browser_service.py       -> Headless Chrome/Edge CDP Controller + AIBrowserPermission
  ├─ integrations_service.py  -> Built-in Software Connectors + MCP Client (HTTP / Stdio)
  ├─ retrieval_service.py     -> Local SQLite Project Chunker/Retriever (no paid embeddings)
  ├─ memory_service.py        -> Scoped User-Controlled Memory (rejects embedded secrets)
  ├─ editing_service.py       -> Unified Diff Previews + .devstation/ai-backups/*.bak
  └─ providers/               -> ollama, lmstudio, llamacpp, openai_compatible, groq, openrouter, gemini, openai, anthropic
          │
          ▼ Direct Service Reuse (No Duplicate Engines)
Existing DevStation Services (Phases 2–13)
  project_service | terminal_service | server_lifecycle | port_service | git_service
  database_explorer/query_service | api_request_service | test_runner_service | automation_service
```

## Orchestrator Execution Lifecycle (10 Stages)

1. `understand` — Parse goal and bind project/workspace/conversation scope
2. `classify` — Assign task category (`projects`, `git`, `servers`, `testing`, `databases`, `browser`, `general`)
3. `gather_context` — Collect safe local context chunks and project structure
4. `plan` — Generate bounded structured JSON steps (`max_steps <= 12`) using either local/hosted LLM JSON action protocol or deterministic fallback planner
5. `validate_permissions` — Enforce tool existence, `enabled` status, `offline_mode`, and Risk Level 0–3 checks
6. `await_approval` — Halt cleanly and create pending `AIApprovalRequest` for Level 2/3 operations
7. `execute` — Run approved service adapters sequentially
8. `observe` — Persist real tool outputs & redacted summaries into `AITaskStep` & `AIToolExecution`
9. `verify` — Check step outcomes and ensure no unverified task is falsely marked `completed`
10. `report` — Summarize outcomes at configured `explanation_level` (`beginner`, `intermediate`, `advanced`) and emit Phase 13 activity events
