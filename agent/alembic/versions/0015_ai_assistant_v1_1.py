"""DevStation AI Assistant v1.1 schema extensions (role routing, snapshots, pinned/branched chats, model tuning, scoped permissions).

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-23
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0015"
down_revision: Union[str, None] = "0014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("ai_provider_configs") as batch_op:
        batch_op.add_column(sa.Column("pricing_json", sa.JSON(), server_default=sa.text("'{}'"), nullable=False))
        batch_op.add_column(sa.Column("role_tags", sa.JSON(), server_default=sa.text("'[]'"), nullable=False))

    with op.batch_alter_table("ai_settings") as batch_op:
        batch_op.add_column(sa.Column("role_routes_json", sa.JSON(), server_default=sa.text("'{}'"), nullable=False))
        batch_op.add_column(sa.Column("fallback_order", sa.JSON(), server_default=sa.text("'[]'"), nullable=False))
        batch_op.add_column(sa.Column("system_prompt_prefix", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("redaction_patterns_json", sa.JSON(), server_default=sa.text("'[]'"), nullable=False))
        batch_op.add_column(sa.Column("aiignore_enabled", sa.Boolean(), server_default=sa.text("1"), nullable=False))

    with op.batch_alter_table("ai_conversations") as batch_op:
        batch_op.add_column(sa.Column("pinned", sa.Boolean(), server_default=sa.text("0"), nullable=False))
        batch_op.add_column(sa.Column("branch_from_message_id", sa.Integer(), nullable=True))

    with op.batch_alter_table("ai_messages") as batch_op:
        batch_op.add_column(sa.Column("reasoning_content", sa.Text(), nullable=True))

    with op.batch_alter_table("ai_models") as batch_op:
        batch_op.add_column(sa.Column("tuning_json", sa.JSON(), server_default=sa.text("'{}'"), nullable=False))
        batch_op.add_column(sa.Column("last_benchmark_json", sa.JSON(), nullable=True))

    with op.batch_alter_table("ai_task_steps") as batch_op:
        batch_op.add_column(sa.Column("user_edited", sa.Boolean(), server_default=sa.text("0"), nullable=False))
        batch_op.add_column(sa.Column("skipped_by_user", sa.Boolean(), server_default=sa.text("0"), nullable=False))

    with op.batch_alter_table("ai_tool_permissions") as batch_op:
        batch_op.add_column(sa.Column("project_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_ai_tool_permissions_project_id",
            "projects",
            ["project_id"],
            ["id"],
            ondelete="CASCADE",
        )
    op.drop_index("ix_ai_tool_permissions_tool_id", table_name="ai_tool_permissions")
    op.create_index("ix_ai_tool_permissions_tool_id", "ai_tool_permissions", ["tool_id"], unique=False)
    op.create_index("ix_ai_tool_permissions_project_id", "ai_tool_permissions", ["project_id"], unique=False)

    with op.batch_alter_table("ai_memories") as batch_op:
        batch_op.add_column(sa.Column("status", sa.String(length=24), server_default="approved", nullable=False))
    op.create_index("ix_ai_memories_status", "ai_memories", ["status"], unique=False)

    op.create_table(
        "ai_file_snapshots",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("approval_id", sa.Integer(), nullable=True),
        sa.Column("relative_path", sa.String(length=512), nullable=False),
        sa.Column("file_existed", sa.Boolean(), nullable=False),
        sa.Column("before_content", sa.Text(), nullable=True),
        sa.Column("after_content", sa.Text(), nullable=False),
        sa.Column("backup_path", sa.String(length=1024), nullable=True),
        sa.Column("reverted", sa.Boolean(), nullable=False),
        sa.Column("reverted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["approval_id"], ["ai_approval_requests.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_file_snapshots_project_id", "ai_file_snapshots", ["project_id"], unique=False)
    op.create_index("ix_ai_file_snapshots_approval_id", "ai_file_snapshots", ["approval_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_ai_file_snapshots_approval_id", table_name="ai_file_snapshots")
    op.drop_index("ix_ai_file_snapshots_project_id", table_name="ai_file_snapshots")
    op.drop_table("ai_file_snapshots")

    op.drop_index("ix_ai_memories_status", table_name="ai_memories")
    with op.batch_alter_table("ai_memories") as batch_op:
        batch_op.drop_column("status")

    op.drop_index("ix_ai_tool_permissions_project_id", table_name="ai_tool_permissions")
    op.drop_index("ix_ai_tool_permissions_tool_id", table_name="ai_tool_permissions")
    with op.batch_alter_table("ai_tool_permissions") as batch_op:
        batch_op.drop_constraint("fk_ai_tool_permissions_project_id", type_="foreignkey")
        batch_op.drop_column("project_id")
    op.create_index("ix_ai_tool_permissions_tool_id", "ai_tool_permissions", ["tool_id"], unique=True)

    with op.batch_alter_table("ai_task_steps") as batch_op:
        batch_op.drop_column("skipped_by_user")
        batch_op.drop_column("user_edited")

    with op.batch_alter_table("ai_models") as batch_op:
        batch_op.drop_column("last_benchmark_json")
        batch_op.drop_column("tuning_json")

    with op.batch_alter_table("ai_messages") as batch_op:
        batch_op.drop_column("reasoning_content")

    with op.batch_alter_table("ai_conversations") as batch_op:
        batch_op.drop_column("branch_from_message_id")
        batch_op.drop_column("pinned")

    with op.batch_alter_table("ai_settings") as batch_op:
        batch_op.drop_column("aiignore_enabled")
        batch_op.drop_column("redaction_patterns_json")
        batch_op.drop_column("system_prompt_prefix")
        batch_op.drop_column("fallback_order")
        batch_op.drop_column("role_routes_json")

    with op.batch_alter_table("ai_provider_configs") as batch_op:
        batch_op.drop_column("role_tags")
        batch_op.drop_column("pricing_json")
