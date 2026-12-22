"""Base abstractions for registered workflow step actions."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from src.automation.context import ExecutionContext


@dataclass(frozen=True)
class ActionMetadata:
    action_type: str
    category: str
    display_name: str
    description: str
    sensitive: bool = False
    retryable: bool = True
    required_integrations: List[str] = field(default_factory=list)
    config_schema: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ActionExecutionResult:
    success: bool
    exit_code: Optional[int] = 0
    output_text: str = ""
    output_data: Dict[str, Any] = field(default_factory=dict)
    error_message: Optional[str] = None


class WorkflowAction(ABC):
    """Contract enforced for every registered DevStation automation action."""

    metadata: ActionMetadata

    def requires_approval(self, config: Dict[str, Any]) -> bool:
        return self.metadata.sensitive

    def describe_dry_run(self, config: Dict[str, Any], ctx: ExecutionContext) -> Dict[str, Any]:
        return {
            "action_type": self.metadata.action_type,
            "category": self.metadata.category,
            "operation": self.metadata.display_name,
            "project": ctx.project_name or ctx.project_path,
            "parameters": config,
            "required_integrations": list(self.metadata.required_integrations),
            "requires_approval": self.requires_approval(config),
            "destructive": self.metadata.sensitive,
        }

    @abstractmethod
    def execute(
        self,
        db: Session,
        config: Dict[str, Any],
        ctx: ExecutionContext,
        approved: bool = False,
    ) -> ActionExecutionResult:
        """Execute the real underlying DevStation service cleanly."""
