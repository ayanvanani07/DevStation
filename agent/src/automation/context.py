"""Execution context carried safely across steps within a single workflow run."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional


@dataclass
class StepOutputRecord:
    status: str
    exit_code: Optional[int] = None
    stdout: str = ""
    stderr: str = ""
    data: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ExecutionContext:
    workflow_id: int
    workflow_name: str
    execution_id: int
    trigger_source: str
    started_at: datetime
    project_id: Optional[int] = None
    project_name: Optional[str] = None
    project_path: Optional[str] = None
    workspace_id: Optional[int] = None
    workspace_name: Optional[str] = None
    variables: Dict[str, Any] = field(default_factory=dict)
    secret_values: List[str] = field(default_factory=list)
    step_outputs: Dict[str, StepOutputRecord] = field(default_factory=dict)
    cancel_event: threading.Event = field(default_factory=threading.Event)

    def to_step_slug(self, step_name: str, step_order: int) -> str:
        slug = "".join(c.lower() if c.isalnum() else "_" for c in step_name).strip("_")
        while "__" in slug:
            slug = slug.replace("__", "_")
        return slug or f"step_{step_order}"
