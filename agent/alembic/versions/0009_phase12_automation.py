"""Phase 12 tables: AutomationWorkflow, Step, Trigger, Variable, Execution, StepExecution, Approval.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-22 16:52:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0009"
down_revision: Union[str, Sequence[str], None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "automation_workflows",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("workspace_id", sa.Integer(), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_automation_workflows_name", "automation_workflows", ["name"], unique=True)
    op.create_index("ix_automation_workflows_project_id", "automation_workflows", ["project_id"])
    op.create_index("ix_automation_workflows_workspace_id", "automation_workflows", ["workspace_id"])
    op.create_index("ix_automation_workflows_enabled", "automation_workflows", ["enabled"])

    op.create_table(
        "automation_steps",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("workflow_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("action_type", sa.String(length=80), nullable=False),
        sa.Column("configuration", sa.JSON(), nullable=False),
        sa.Column("step_order", sa.Integer(), nullable=False),
        sa.Column("timeout_seconds", sa.Integer(), nullable=False),
        sa.Column("retry_configuration", sa.JSON(), nullable=False),
        sa.Column("continue_on_failure", sa.Boolean(), nullable=False),
        sa.Column("requires_approval", sa.Boolean(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["workflow_id"], ["automation_workflows.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_automation_steps_workflow_id", "automation_steps", ["workflow_id"])
    op.create_index("ix_automation_steps_action_type", "automation_steps", ["action_type"])
    op.create_index("ix_automation_steps_order", "automation_steps", ["step_order"])

    op.create_table(
        "automation_triggers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("workflow_id", sa.Integer(), nullable=False),
        sa.Column("trigger_type", sa.String(length=32), nullable=False),
        sa.Column("configuration", sa.JSON(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_triggered_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["workflow_id"], ["automation_workflows.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_automation_triggers_workflow_id", "automation_triggers", ["workflow_id"])
    op.create_index("ix_automation_triggers_type", "automation_triggers", ["trigger_type"])
    op.create_index("ix_automation_triggers_enabled", "automation_triggers", ["enabled"])
    op.create_index("ix_automation_triggers_next_run", "automation_triggers", ["next_run_at"])

    op.create_table(
        "automation_variables",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("workflow_id", sa.Integer(), nullable=False),
        sa.Column("key", sa.String(length=80), nullable=False),
        sa.Column("value_type", sa.String(length=32), nullable=False),
        sa.Column("value", sa.Text(), nullable=True),
        sa.Column("is_sensitive", sa.Boolean(), nullable=False),
        sa.Column("credential_reference", sa.String(length=255), nullable=True),
        sa.ForeignKeyConstraint(["workflow_id"], ["automation_workflows.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workflow_id", "key", name="uq_automation_var_workflow_key"),
    )
    op.create_index("ix_automation_variables_workflow_id", "automation_variables", ["workflow_id"])

    op.create_table(
        "automation_executions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("workflow_id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("workspace_id", sa.Integer(), nullable=True),
        sa.Column("trigger_source", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration", sa.Float(), nullable=True),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["workflow_id"], ["automation_workflows.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_automation_exec_workflow_id", "automation_executions", ["workflow_id"])
    op.create_index("ix_automation_exec_status", "automation_executions", ["status"])
    op.create_index("ix_automation_exec_started_at", "automation_executions", ["started_at"])

    op.create_table(
        "automation_step_executions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("execution_id", sa.Integer(), nullable=False),
        sa.Column("step_id", sa.Integer(), nullable=True),
        sa.Column("step_name", sa.String(length=160), nullable=False),
        sa.Column("action_type", sa.String(length=80), nullable=False),
        sa.Column("step_order", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("exit_code", sa.Integer(), nullable=True),
        sa.Column("output_reference", sa.Text(), nullable=True),
        sa.Column("output_data", sa.JSON(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["execution_id"], ["automation_executions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["step_id"], ["automation_steps.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_automation_step_exec_execution_id", "automation_step_executions", ["execution_id"])
    op.create_index("ix_automation_step_exec_status", "automation_step_executions", ["status"])

    op.create_table(
        "automation_approvals",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("execution_id", sa.Integer(), nullable=False),
        sa.Column("step_execution_id", sa.Integer(), nullable=True),
        sa.Column("workflow_id", sa.Integer(), nullable=False),
        sa.Column("step_id", sa.Integer(), nullable=True),
        sa.Column("action_type", sa.String(length=80), nullable=False),
        sa.Column("action_summary", sa.Text(), nullable=False),
        sa.Column("action_parameters", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("decision_note", sa.Text(), nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["execution_id"], ["automation_executions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["step_execution_id"], ["automation_step_executions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workflow_id"], ["automation_workflows.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["step_id"], ["automation_steps.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_automation_approvals_execution_id", "automation_approvals", ["execution_id"])
    op.create_index("ix_automation_approvals_workflow_id", "automation_approvals", ["workflow_id"])
    op.create_index("ix_automation_approvals_status", "automation_approvals", ["status"])
    op.create_index("ix_automation_approvals_requested_at", "automation_approvals", ["requested_at"])


def downgrade() -> None:
    op.drop_table("automation_approvals")
    op.drop_table("automation_step_executions")
    op.drop_table("automation_executions")
    op.drop_table("automation_variables")
    op.drop_table("automation_triggers")
    op.drop_table("automation_steps")
    op.drop_table("automation_workflows")
