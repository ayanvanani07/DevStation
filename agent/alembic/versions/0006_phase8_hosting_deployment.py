"""Phase 8 tables: Hosting connections, hosted projects, deployments, log references, env var refs.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-22 15:52:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006"
down_revision: Union[str, Sequence[str], None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "hosting_connections",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("provider", sa.String(length=48), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("account_id", sa.String(length=160), nullable=True),
        sa.Column("account_name", sa.String(length=160), nullable=True),
        sa.Column("account_metadata", sa.JSON(), nullable=False),
        sa.Column("credential_reference", sa.String(length=255), nullable=True),
        sa.Column("connection_status", sa.String(length=32), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("connected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_hosting_connections_provider", "hosting_connections", ["provider"])
    op.create_index("ix_hosting_connections_name", "hosting_connections", ["name"], unique=True)
    op.create_index("ix_hosting_connections_status", "hosting_connections", ["connection_status"])
    op.create_index("ix_hosting_connections_last_synced", "hosting_connections", ["last_synced_at"])

    op.create_table(
        "hosted_projects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("hosting_connection_id", sa.Integer(), nullable=False),
        sa.Column("local_project_id", sa.Integer(), nullable=True),
        sa.Column("provider_project_id", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("repository_url", sa.String(length=512), nullable=True),
        sa.Column("production_url", sa.String(length=512), nullable=True),
        sa.Column("framework", sa.String(length=80), nullable=True),
        sa.Column("production_branch", sa.String(length=120), nullable=True),
        sa.Column("configuration_metadata", sa.JSON(), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["hosting_connection_id"], ["hosting_connections.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["local_project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hosting_connection_id", "provider_project_id", name="uq_hosted_project_provider_id"),
    )
    op.create_index("ix_hosted_projects_conn_id", "hosted_projects", ["hosting_connection_id"])
    op.create_index("ix_hosted_projects_local_id", "hosted_projects", ["local_project_id"])
    op.create_index("ix_hosted_projects_provider_proj_id", "hosted_projects", ["provider_project_id"])
    op.create_index("ix_hosted_projects_name", "hosted_projects", ["name"])

    op.create_table(
        "deployments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("hosted_project_id", sa.Integer(), nullable=False),
        sa.Column("provider_deployment_id", sa.String(length=255), nullable=False),
        sa.Column("branch", sa.String(length=160), nullable=True),
        sa.Column("commit_reference", sa.String(length=120), nullable=True),
        sa.Column("environment", sa.String(length=48), nullable=False),
        sa.Column("deployment_status", sa.String(length=32), nullable=False),
        sa.Column("provider_status", sa.String(length=64), nullable=True),
        sa.Column("deployment_url", sa.String(length=512), nullable=True),
        sa.Column("trigger_type", sa.String(length=48), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["hosted_project_id"], ["hosted_projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hosted_project_id", "provider_deployment_id", name="uq_deployment_project_provider_id"),
    )
    op.create_index("ix_deployments_project_id", "deployments", ["hosted_project_id"])
    op.create_index("ix_deployments_provider_id", "deployments", ["provider_deployment_id"])
    op.create_index("ix_deployments_environment", "deployments", ["environment"])
    op.create_index("ix_deployments_status", "deployments", ["deployment_status"])
    op.create_index("ix_deployments_created_at", "deployments", ["created_at"])

    op.create_table(
        "deployment_log_references",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("deployment_id", sa.Integer(), nullable=False),
        sa.Column("provider_log_endpoint", sa.String(length=512), nullable=True),
        sa.Column("log_summary", sa.Text(), nullable=True),
        sa.Column("last_fetched_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["deployment_id"], ["deployments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_deployment_log_refs_deploy_id", "deployment_log_references", ["deployment_id"])

    op.create_table(
        "environment_variable_references",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("hosted_project_id", sa.Integer(), nullable=False),
        sa.Column("provider_variable_id", sa.String(length=255), nullable=True),
        sa.Column("variable_name", sa.String(length=160), nullable=False),
        sa.Column("environment", sa.String(length=48), nullable=False),
        sa.Column("is_secret", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["hosted_project_id"], ["hosted_projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hosted_project_id", "variable_name", "environment", name="uq_env_var_project_name_env"),
    )
    op.create_index("ix_env_var_refs_project_id", "environment_variable_references", ["hosted_project_id"])
    op.create_index("ix_env_var_refs_name", "environment_variable_references", ["variable_name"])


def downgrade() -> None:
    op.drop_index("ix_env_var_refs_name", table_name="environment_variable_references")
    op.drop_index("ix_env_var_refs_project_id", table_name="environment_variable_references")
    op.drop_table("environment_variable_references")

    op.drop_index("ix_deployment_log_refs_deploy_id", table_name="deployment_log_references")
    op.drop_table("deployment_log_references")

    op.drop_index("ix_deployments_created_at", table_name="deployments")
    op.drop_index("ix_deployments_status", table_name="deployments")
    op.drop_index("ix_deployments_environment", table_name="deployments")
    op.drop_index("ix_deployments_provider_id", table_name="deployments")
    op.drop_index("ix_deployments_project_id", table_name="deployments")
    op.drop_table("deployments")

    op.drop_index("ix_hosted_projects_name", table_name="hosted_projects")
    op.drop_index("ix_hosted_projects_provider_proj_id", table_name="hosted_projects")
    op.drop_index("ix_hosted_projects_local_id", table_name="hosted_projects")
    op.drop_index("ix_hosted_projects_conn_id", table_name="hosted_projects")
    op.drop_table("hosted_projects")

    op.drop_index("ix_hosting_connections_last_synced", table_name="hosting_connections")
    op.drop_index("ix_hosting_connections_status", table_name="hosting_connections")
    op.drop_index("ix_hosting_connections_name", table_name="hosting_connections")
    op.drop_index("ix_hosting_connections_provider", table_name="hosting_connections")
    op.drop_table("hosting_connections")
