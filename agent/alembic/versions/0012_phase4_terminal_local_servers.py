"""Phase 4 tables: Terminal profiles/sessions/history/presets & Local servers/groups/logs.

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-22 21:45:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0012"
down_revision: Union[str, Sequence[str], None] = "0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "terminal_profiles",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("shell_type", sa.String(length=48), nullable=False),
        sa.Column("starting_directory", sa.String(length=1024), nullable=True),
        sa.Column("env_vars", sa.JSON(), nullable=False),
        sa.Column("startup_command", sa.String(length=512), nullable=True),
        sa.Column("startup_approved", sa.Boolean(), nullable=False),
        sa.Column("font_size", sa.Integer(), nullable=False),
        sa.Column("font_family", sa.String(length=160), nullable=False),
        sa.Column("theme_mode", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_terminal_profiles_name", "terminal_profiles", ["name"], unique=True)

    op.create_table(
        "terminal_sessions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("session_uid", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("shell_type", sa.String(length=48), nullable=False),
        sa.Column("shell_path", sa.String(length=1024), nullable=True),
        sa.Column("working_directory", sa.String(length=1024), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("profile_id", sa.Integer(), nullable=True),
        sa.Column("pty_backend", sa.String(length=24), nullable=False),
        sa.Column("pid", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("exit_code", sa.Integer(), nullable=True),
        sa.Column("cols", sa.Integer(), nullable=False),
        sa.Column("rows", sa.Integer(), nullable=False),
        sa.Column("split_group", sa.String(length=64), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["profile_id"], ["terminal_profiles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_terminal_sessions_session_uid", "terminal_sessions", ["session_uid"], unique=True)
    op.create_index("ix_terminal_sessions_project_id", "terminal_sessions", ["project_id"])
    op.create_index("ix_terminal_sessions_status", "terminal_sessions", ["status"])

    op.create_table(
        "terminal_command_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("session_uid", sa.String(length=64), nullable=True),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("shell_type", sa.String(length=48), nullable=False),
        sa.Column("working_directory", sa.String(length=1024), nullable=False),
        sa.Column("command_redacted", sa.Text(), nullable=False),
        sa.Column("exit_code", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_terminal_command_history_session_uid", "terminal_command_history", ["session_uid"])
    op.create_index("ix_terminal_command_history_project_id", "terminal_command_history", ["project_id"])
    op.create_index("ix_terminal_command_history_executed_at", "terminal_command_history", ["executed_at"])

    op.create_table(
        "command_presets",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("technology", sa.String(length=64), nullable=False),
        sa.Column("command", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_builtin", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_command_presets_name", "command_presets", ["name"], unique=True)

    op.create_table(
        "local_servers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("workspace_id", sa.Integer(), nullable=True),
        sa.Column("server_type", sa.String(length=64), nullable=False),
        sa.Column("working_directory", sa.String(length=1024), nullable=False),
        sa.Column("startup_command", sa.Text(), nullable=False),
        sa.Column("stop_signal", sa.String(length=24), nullable=False),
        sa.Column("env_vars", sa.JSON(), nullable=False),
        sa.Column("expected_port", sa.Integer(), nullable=True),
        sa.Column("host", sa.String(length=64), nullable=False),
        sa.Column("health_check_url", sa.String(length=512), nullable=True),
        sa.Column("health_check_type", sa.String(length=16), nullable=False),
        sa.Column("expected_status_code", sa.Integer(), nullable=False),
        sa.Column("health_interval_seconds", sa.Integer(), nullable=False),
        sa.Column("health_timeout_seconds", sa.Float(), nullable=False),
        sa.Column("failure_threshold", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("pid", sa.Integer(), nullable=True),
        sa.Column("exit_code", sa.Integer(), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("health_status", sa.String(length=24), nullable=False),
        sa.Column("consecutive_failures", sa.Integer(), nullable=False),
        sa.Column("last_health_check_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_healthy_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_response_time_ms", sa.Float(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("stopped_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_local_servers_name", "local_servers", ["name"], unique=True)
    op.create_index("ix_local_servers_project_id", "local_servers", ["project_id"])
    op.create_index("ix_local_servers_workspace_id", "local_servers", ["workspace_id"])
    op.create_index("ix_local_servers_expected_port", "local_servers", ["expected_port"])
    op.create_index("ix_local_servers_status", "local_servers", ["status"])

    op.create_table(
        "server_groups",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("workspace_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_server_groups_name", "server_groups", ["name"], unique=True)
    op.create_index("ix_server_groups_project_id", "server_groups", ["project_id"])
    op.create_index("ix_server_groups_workspace_id", "server_groups", ["workspace_id"])

    op.create_table(
        "server_group_members",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("group_id", sa.Integer(), nullable=False),
        sa.Column("server_id", sa.Integer(), nullable=False),
        sa.Column("startup_order", sa.Integer(), nullable=False),
        sa.Column("depends_on_server_id", sa.Integer(), nullable=True),
        sa.Column("wait_for_ready", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["depends_on_server_id"], ["local_servers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["group_id"], ["server_groups.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["server_id"], ["local_servers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("group_id", "server_id", name="uq_server_group_member"),
    )
    op.create_index("ix_server_group_members_group_id", "server_group_members", ["group_id"])
    op.create_index("ix_server_group_members_server_id", "server_group_members", ["server_id"])

    op.create_table(
        "server_log_metadata",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("server_id", sa.Integer(), nullable=False),
        sa.Column("log_file_path", sa.String(length=1024), nullable=False),
        sa.Column("total_lines", sa.Integer(), nullable=False),
        sa.Column("last_write_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["server_id"], ["local_servers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("server_id"),
    )


def downgrade() -> None:
    op.drop_table("server_log_metadata")
    op.drop_index("ix_server_group_members_server_id", table_name="server_group_members")
    op.drop_index("ix_server_group_members_group_id", table_name="server_group_members")
    op.drop_table("server_group_members")
    op.drop_index("ix_server_groups_workspace_id", table_name="server_groups")
    op.drop_index("ix_server_groups_project_id", table_name="server_groups")
    op.drop_index("ix_server_groups_name", table_name="server_groups")
    op.drop_table("server_groups")
    op.drop_index("ix_local_servers_status", table_name="local_servers")
    op.drop_index("ix_local_servers_expected_port", table_name="local_servers")
    op.drop_index("ix_local_servers_workspace_id", table_name="local_servers")
    op.drop_index("ix_local_servers_project_id", table_name="local_servers")
    op.drop_index("ix_local_servers_name", table_name="local_servers")
    op.drop_table("local_servers")
    op.drop_index("ix_command_presets_name", table_name="command_presets")
    op.drop_table("command_presets")
    op.drop_index("ix_terminal_command_history_executed_at", table_name="terminal_command_history")
    op.drop_index("ix_terminal_command_history_project_id", table_name="terminal_command_history")
    op.drop_index("ix_terminal_command_history_session_uid", table_name="terminal_command_history")
    op.drop_table("terminal_command_history")
    op.drop_index("ix_terminal_sessions_status", table_name="terminal_sessions")
    op.drop_index("ix_terminal_sessions_project_id", table_name="terminal_sessions")
    op.drop_index("ix_terminal_sessions_session_uid", table_name="terminal_sessions")
    op.drop_table("terminal_sessions")
    op.drop_index("ix_terminal_profiles_name", table_name="terminal_profiles")
    op.drop_table("terminal_profiles")
