"""SQLAlchemy models for Phase 12 Workflow Automation."""

from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base, TimestampMixin, utc_now


class AutomationWorkflow(TimestampMixin, Base):
    """Reusable developer automation workflow definition."""

    __tablename__ = "automation_workflows"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, unique=True, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    project_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    workspace_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("workspaces.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)

    steps: Mapped[List["AutomationStep"]] = relationship(
        "AutomationStep",
        back_populates="workflow",
        cascade="all, delete-orphan",
        order_by="AutomationStep.step_order",
        passive_deletes=True,
    )
    triggers: Mapped[List["AutomationTrigger"]] = relationship(
        "AutomationTrigger",
        back_populates="workflow",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    variables: Mapped[List["AutomationVariable"]] = relationship(
        "AutomationVariable",
        back_populates="workflow",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    executions: Mapped[List["AutomationExecution"]] = relationship(
        "AutomationExecution",
        back_populates="workflow",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class AutomationStep(Base):
    """Ordered step inside an AutomationWorkflow."""

    __tablename__ = "automation_steps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workflow_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("automation_workflows.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    action_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    configuration: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    step_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, index=True)
    timeout_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=120)
    retry_configuration: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    continue_on_failure: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    requires_approval: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    workflow: Mapped["AutomationWorkflow"] = relationship("AutomationWorkflow", back_populates="steps")


class AutomationTrigger(Base):
    """Manual, scheduled (interval/once/cron), or internal event trigger."""

    __tablename__ = "automation_triggers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workflow_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("automation_workflows.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    trigger_type: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True
    )  # manual | interval | once | cron | event
    configuration: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    next_run_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    last_triggered_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    workflow: Mapped["AutomationWorkflow"] = relationship("AutomationWorkflow", back_populates="triggers")


class AutomationVariable(Base):
    """Workflow variable supporting plaintext values or DPAPI secret vault references."""

    __tablename__ = "automation_variables"
    __table_args__ = (
        UniqueConstraint("workflow_id", "key", name="uq_automation_var_workflow_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workflow_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("automation_workflows.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    key: Mapped[str] = mapped_column(String(80), nullable=False)
    value_type: Mapped[str] = mapped_column(String(32), nullable=False, default="text")
    value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_sensitive: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    credential_reference: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    workflow: Mapped["AutomationWorkflow"] = relationship("AutomationWorkflow", back_populates="variables")


class AutomationExecution(Base):
    """Single run record of an AutomationWorkflow."""

    __tablename__ = "automation_executions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workflow_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("automation_workflows.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    workspace_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("workspaces.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    trigger_source: Mapped[str] = mapped_column(String(64), nullable=False, default="manual")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Pending", index=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    duration: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    workflow: Mapped["AutomationWorkflow"] = relationship("AutomationWorkflow", back_populates="executions")
    step_executions: Mapped[List["AutomationStepExecution"]] = relationship(
        "AutomationStepExecution",
        back_populates="execution",
        cascade="all, delete-orphan",
        order_by="AutomationStepExecution.step_order",
        passive_deletes=True,
    )
    approvals: Mapped[List["AutomationApproval"]] = relationship(
        "AutomationApproval",
        back_populates="execution",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class AutomationStepExecution(Base):
    """Per-step execution record with bounded redacted output excerpt."""

    __tablename__ = "automation_step_executions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    execution_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("automation_executions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    step_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("automation_steps.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    step_name: Mapped[str] = mapped_column(String(160), nullable=False)
    action_type: Mapped[str] = mapped_column(String(80), nullable=False)
    step_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Pending", index=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    exit_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    output_reference: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    output_data: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    execution: Mapped["AutomationExecution"] = relationship(
        "AutomationExecution", back_populates="step_executions"
    )


class AutomationApproval(Base):
    """Scoped approval request tied strictly to one execution step and exact parameters."""

    __tablename__ = "automation_approvals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    execution_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("automation_executions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    step_execution_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("automation_step_executions.id", ondelete="SET NULL"),
        nullable=True,
    )
    workflow_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("automation_workflows.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    step_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("automation_steps.id", ondelete="SET NULL"),
        nullable=True,
    )
    action_type: Mapped[str] = mapped_column(String(80), nullable=False)
    action_summary: Mapped[str] = mapped_column(Text, nullable=False)
    action_parameters: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Pending", index=True)
    decision_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    execution: Mapped["AutomationExecution"] = relationship(
        "AutomationExecution", back_populates="approvals"
    )
