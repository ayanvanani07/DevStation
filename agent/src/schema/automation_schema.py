"""Pydantic schemas for Phase 12 Workflow Automation API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class AutomationStepInput(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    action_type: str = Field(min_length=1, max_length=80)
    configuration: Dict[str, Any] = Field(default_factory=dict)
    step_order: Optional[int] = None
    timeout_seconds: int = Field(default=120, ge=5, le=900)
    retry_configuration: Dict[str, Any] = Field(default_factory=dict)
    continue_on_failure: bool = False
    requires_approval: bool = False
    enabled: bool = True


class AutomationStepSchema(BaseModel):
    id: int
    workflow_id: int
    name: str
    action_type: str
    configuration: Dict[str, Any] = Field(default_factory=dict)
    step_order: int
    timeout_seconds: int
    retry_configuration: Dict[str, Any] = Field(default_factory=dict)
    continue_on_failure: bool
    requires_approval: bool
    enabled: bool

    model_config = {"from_attributes": True}


class AutomationVariableInput(BaseModel):
    key: str = Field(min_length=1, max_length=80)
    value_type: str = Field(default="text", max_length=32)
    value: Optional[str] = None
    is_sensitive: bool = False


class AutomationVariableSchema(BaseModel):
    id: int
    workflow_id: int
    key: str
    value_type: str
    value: Optional[str] = None  # Masked/omitted cleanly when is_sensitive=True
    is_sensitive: bool
    has_secret: bool = False


class AutomationTriggerInput(BaseModel):
    trigger_type: str = Field(min_length=1, max_length=32)
    configuration: Dict[str, Any] = Field(default_factory=dict)
    enabled: bool = False


class AutomationTriggerSchema(BaseModel):
    id: int
    workflow_id: int
    workflow_name: Optional[str] = None
    trigger_type: str
    configuration: Dict[str, Any] = Field(default_factory=dict)
    enabled: bool
    next_run_at: Optional[datetime] = None
    last_triggered_at: Optional[datetime] = None


class AutomationWorkflowPayload(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: Optional[str] = Field(default=None, max_length=2000)
    project_id: Optional[int] = None
    workspace_id: Optional[int] = None
    enabled: bool = True
    steps: List[AutomationStepInput] = Field(default_factory=list)
    variables: List[AutomationVariableInput] = Field(default_factory=list)
    triggers: List[AutomationTriggerInput] = Field(default_factory=list)


class AutomationWorkflowSchema(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    project_id: Optional[int] = None
    project_name: Optional[str] = None
    workspace_id: Optional[int] = None
    workspace_name: Optional[str] = None
    enabled: bool
    created_at: datetime
    updated_at: datetime
    steps: List[AutomationStepSchema] = Field(default_factory=list)
    variables: List[AutomationVariableSchema] = Field(default_factory=list)
    triggers: List[AutomationTriggerSchema] = Field(default_factory=list)
    last_execution_status: Optional[str] = None


class AutomationStepExecutionSchema(BaseModel):
    id: int
    execution_id: int
    step_id: Optional[int] = None
    step_name: str
    action_type: str
    step_order: int
    status: str
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    exit_code: Optional[int] = None
    output_reference: Optional[str] = None
    output_data: Dict[str, Any] = Field(default_factory=dict)
    error_message: Optional[str] = None

    model_config = {"from_attributes": True}


class AutomationApprovalSchema(BaseModel):
    id: int
    execution_id: int
    step_execution_id: Optional[int] = None
    workflow_id: int
    workflow_name: Optional[str] = None
    step_id: Optional[int] = None
    action_type: str
    action_summary: str
    action_parameters: Dict[str, Any] = Field(default_factory=dict)
    status: str
    decision_note: Optional[str] = None
    requested_at: datetime
    decided_at: Optional[datetime] = None


class AutomationExecutionSchema(BaseModel):
    id: int
    workflow_id: int
    workflow_name: Optional[str] = None
    project_id: Optional[int] = None
    project_name: Optional[str] = None
    workspace_id: Optional[int] = None
    trigger_source: str
    status: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    duration: Optional[float] = None
    error_summary: Optional[str] = None
    step_executions: List[AutomationStepExecutionSchema] = Field(default_factory=list)
    approvals: List[AutomationApprovalSchema] = Field(default_factory=list)


class ExecuteWorkflowRequest(BaseModel):
    trigger_source: str = "manual"
    async_run: bool = False


class ApprovalDecisionRequest(BaseModel):
    note: Optional[str] = Field(default=None, max_length=500)
    async_run: bool = False


class TemplateInstallRequest(BaseModel):
    project_id: Optional[int] = None
    name: Optional[str] = Field(default=None, max_length=160)


class EmitEventRequest(BaseModel):
    event_name: str
    project_id: Optional[int] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
