# DevStation — Universal AI Memory & Privacy Controls

## Scoped Memory Separation (`agent/src/ai/memory_service.py`)

DevStation keeps distinct storage tables so private files and secrets never leak into persistent AI memory:

1. **Conversation History (`ai_messages`):** Per-chat thread transcripts with configurable retention days (`ai_settings.retention_days`).
2. **Task Execution Records (`ai_tasks`, `ai_task_steps`):** Step-by-step plans, real outputs, and verification status.
3. **Local Retrieval Index (`ai_project_chunks`):** Keyword/symbol index built strictly from project source/doc files respecting `.gitignore`, `.env`, binary, and dependency exclusions — zero cloud embedding APIs used.
4. **User-Controlled Explicit Memory (`ai_memories`):** Scoped entries (`preference`, `project`, `long_term`, `task`) created, toggled, edited, or deleted only by explicit user action under `/assistant/permissions`.

## Secret Rejection Invariant

`create_memory` and `update_memory` run `_ensure_no_secrets()` using both `redact_ai_secrets()` and explicit `password=`, `api_key=`, `secret=`, `private_key=`, and `token=` detectors. Any memory submission containing credential material is rejected with HTTP `400`.
