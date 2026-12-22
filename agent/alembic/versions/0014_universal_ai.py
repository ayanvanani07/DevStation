"""Upgrade AI Assistant schema to Universal AI (models, tasks, permissions, memory, browser, integrations, local index).

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-22
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0014"
down_revision: Union[str, None] = "0013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("ai_provider_configs") as batch_op:
        batch_op.add_column(sa.Column("is_free_tier", sa.Boolean(), server_default=sa.text("0"), nullable=False))
        batch_op.add_column(sa.Column("priority_order", sa.Integer(), server_default=sa.text("100"), nullable=False))
        batch_op.add_column(sa.Column("rate_limit_rpm", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("capabilities_json", sa.JSON(), server_default=sa.text("'{}'"), nullable=False))

    with op.batch_alter_table("ai_settings") as batch_op:
        batch_op.add_column(sa.Column("default_execution_mode", sa.String(length=24), server_default="assist", nullable=False))
        batch_op.add_column(sa.Column("explanation_level", sa.String(length=24), server_default="intermediate", nullable=False))
        batch_op.add_column(sa.Column("offline_mode", sa.Boolean(), server_default=sa.text("0"), nullable=False))
        batch_op.add_column(sa.Column("fallback_enabled", sa.Boolean(), server_default=sa.text("1"), nullable=False))

    op.create_table(
        "ai_models",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("provider_id", sa.Integer(), nullable=False),
        sa.Column("model_id", sa.String(length=200), nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column("is_local", sa.Boolean(), nullable=False),
        sa.Column("is_free", sa.Boolean(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=True),
        sa.Column("quantization", sa.String(length=48), nullable=True),
        sa.Column("context_length", sa.Integer(), nullable=True),
        sa.Column("supports_vision", sa.Boolean(), nullable=False),
        sa.Column("supports_tools", sa.Boolean(), nullable=False),
        sa.Column("supports_streaming", sa.Boolean(), nullable=False),
        sa.Column("estimated_ram_mb", sa.Integer(), nullable=True),
        sa.Column("estimated_vram_mb", sa.Integer(), nullable=True),
        sa.Column("is_loaded", sa.Boolean(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["provider_id"], ["ai_provider_configs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_models_provider_id", "ai_models", ["provider_id"], unique=False)
    op.create_index("ix_ai_models_model_id", "ai_models", ["model_id"], unique=False)

    op.create_table(
        "ai_tasks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("user_request", sa.Text(), nullable=False),
        sa.Column("task_category", sa.String(length=48), nullable=False),
        sa.Column("execution_mode", sa.String(length=24), nullable=False),
        sa.Column("explanation_level", sa.String(length=24), nullable=False),
        sa.Column("lifecycle_stage", sa.String(length=48), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("provider_id", sa.Integer(), nullable=True),
        sa.Column("model_name", sa.String(length=160), nullable=True),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("conversation_id", sa.Integer(), nullable=True),
        sa.Column("max_steps", sa.Integer(), nullable=False),
        sa.Column("current_step", sa.Integer(), nullable=False),
        sa.Column("plan_json", sa.JSON(), nullable=False),
        sa.Column("verification_json", sa.JSON(), nullable=True),
        sa.Column("final_report", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["conversation_id"], ["ai_conversations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["provider_id"], ["ai_provider_configs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_tasks_status", "ai_tasks", ["status"], unique=False)
    op.create_index("ix_ai_tasks_project_id", "ai_tasks", ["project_id"], unique=False)

    op.create_table(
        "ai_task_steps",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("task_id", sa.Integer(), nullable=False),
        sa.Column("step_index", sa.Integer(), nullable=False),
        sa.Column("stage", sa.String(length=48), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("tool_id", sa.String(length=96), nullable=True),
        sa.Column("risk_level", sa.Integer(), nullable=False),
        sa.Column("arguments_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("approval_id", sa.Integer(), nullable=True),
        sa.Column("result_json", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["approval_id"], ["ai_approval_requests.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["task_id"], ["ai_tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_task_steps_task_id", "ai_task_steps", ["task_id"], unique=False)

    op.create_table(
        "ai_tool_permissions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tool_id", sa.String(length=96), nullable=False),
        sa.Column("risk_level", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("trusted_auto_approve", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.String(length=300), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tool_id"),
    )
    op.create_index("ix_ai_tool_permissions_tool_id", "ai_tool_permissions", ["tool_id"], unique=True)

    op.create_table(
        "ai_tool_executions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tool_id", sa.String(length=96), nullable=False),
        sa.Column("category", sa.String(length=48), nullable=False),
        sa.Column("risk_level", sa.Integer(), nullable=False),
        sa.Column("task_id", sa.Integer(), nullable=True),
        sa.Column("conversation_id", sa.Integer(), nullable=True),
        sa.Column("approval_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("arguments_json", sa.JSON(), nullable=False),
        sa.Column("result_summary_json", sa.JSON(), nullable=True),
        sa.Column("duration_ms", sa.Float(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["approval_id"], ["ai_approval_requests.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["conversation_id"], ["ai_conversations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["task_id"], ["ai_tasks.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_tool_executions_tool_id", "ai_tool_executions", ["tool_id"], unique=False)
    op.create_index("ix_ai_tool_executions_task_id", "ai_tool_executions", ["task_id"], unique=False)
    op.create_index("ix_ai_tool_executions_executed_at", "ai_tool_executions", ["executed_at"], unique=False)

    op.create_table(
        "ai_memories",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("memory_type", sa.String(length=32), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("user_approved", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_memories_memory_type", "ai_memories", ["memory_type"], unique=False)
    op.create_index("ix_ai_memories_project_id", "ai_memories", ["project_id"], unique=False)

    op.create_table(
        "ai_browser_permissions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("domain_pattern", sa.String(length=255), nullable=False),
        sa.Column("allow_read", sa.Boolean(), nullable=False),
        sa.Column("allow_interact", sa.Boolean(), nullable=False),
        sa.Column("allow_screenshots", sa.Boolean(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.String(length=300), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("domain_pattern"),
    )
    op.create_index("ix_ai_browser_permissions_domain_pattern", "ai_browser_permissions", ["domain_pattern"], unique=True)

    op.create_table(
        "ai_integrations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("integration_type", sa.String(length=24), nullable=False),
        sa.Column("connector_kind", sa.String(length=48), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("endpoint_or_command", sa.String(length=512), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("health_status", sa.String(length=32), nullable=False),
        sa.Column("permissions_json", sa.JSON(), nullable=False),
        sa.Column("tools_json", sa.JSON(), nullable=False),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index("ix_ai_integrations_integration_type", "ai_integrations", ["integration_type"], unique=False)

    op.create_table(
        "ai_project_chunks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("relative_path", sa.String(length=512), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("symbols", sa.Text(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("line_start", sa.Integer(), nullable=False),
        sa.Column("line_end", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_project_chunks_project_id", "ai_project_chunks", ["project_id"], unique=False)
    op.create_index("ix_ai_project_chunks_relative_path", "ai_project_chunks", ["relative_path"], unique=False)


def downgrade() -> None:
    op.drop_table("ai_project_chunks")
    op.drop_table("ai_integrations")
    op.drop_table("ai_browser_permissions")
    op.drop_table("ai_memories")
    op.drop_table("ai_tool_executions")
    op.drop_table("ai_tool_permissions")
    op.drop_table("ai_task_steps")
    op.drop_table("ai_tasks")
    op.drop_table("ai_models")
    with op.batch_alter_table("ai_settings") as batch_op:
        batch_op.drop_column("fallback_enabled")
        batch_op.drop_column("offline_mode")
        batch_op.drop_column("explanation_level")
        batch_op.drop_column("default_execution_mode")
    with op.batch_alter_table("ai_provider_configs") as batch_op:
        batch_op.drop_column("capabilities_json")
        batch_op.drop_column("rate_limit_rpm")
        batch_op.drop_column("priority_order")
        batch_op.drop_column("is_free_tier")
