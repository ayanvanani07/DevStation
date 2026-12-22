"""Phase 6 tables: API Workbench collections, folders, requests, environments, secrets, history.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-22 15:10:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004"
down_revision: Union[str, Sequence[str], None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "api_secrets",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("secret_key", sa.String(length=120), nullable=False),
        sa.Column("encrypted_blob", sa.Text(), nullable=False),
        sa.Column("encryption_scheme", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_api_secrets_secret_key", "api_secrets", ["secret_key"], unique=True)

    op.create_table(
        "api_collections",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("workspace_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_api_collections_name", "api_collections", ["name"], unique=False)
    op.create_index("ix_api_collections_workspace_id", "api_collections", ["workspace_id"], unique=False)

    op.create_table(
        "api_folders",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("collection_id", sa.Integer(), nullable=False),
        sa.Column("parent_folder_id", sa.Integer(), nullable=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["collection_id"], ["api_collections.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_folder_id"], ["api_folders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_api_folders_collection_id", "api_folders", ["collection_id"], unique=False)
    op.create_index("ix_api_folders_parent_folder_id", "api_folders", ["parent_folder_id"], unique=False)

    op.create_table(
        "api_saved_requests",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("collection_id", sa.Integer(), nullable=True),
        sa.Column("folder_id", sa.Integer(), nullable=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("method", sa.String(length=16), nullable=False),
        sa.Column("url", sa.String(length=2048), nullable=False),
        sa.Column("request_configuration", sa.JSON(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["collection_id"], ["api_collections.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["folder_id"], ["api_folders.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_api_saved_requests_collection_id", "api_saved_requests", ["collection_id"], unique=False)
    op.create_index("ix_api_saved_requests_folder_id", "api_saved_requests", ["folder_id"], unique=False)
    op.create_index("ix_api_saved_requests_name", "api_saved_requests", ["name"], unique=False)
    op.create_index("ix_api_saved_requests_method", "api_saved_requests", ["method"], unique=False)

    op.create_table(
        "api_environments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("scope", sa.String(length=32), nullable=False),
        sa.Column("collection_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["collection_id"], ["api_collections.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_api_environments_name", "api_environments", ["name"], unique=True)
    op.create_index("ix_api_environments_is_active", "api_environments", ["is_active"], unique=False)
    op.create_index("ix_api_environments_scope", "api_environments", ["scope"], unique=False)
    op.create_index("ix_api_environments_collection_id", "api_environments", ["collection_id"], unique=False)

    op.create_table(
        "api_environment_variables",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("environment_id", sa.Integer(), nullable=False),
        sa.Column("key", sa.String(length=120), nullable=False),
        sa.Column("plain_value", sa.Text(), nullable=True),
        sa.Column("value_reference", sa.String(length=160), nullable=True),
        sa.Column("is_sensitive", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["environment_id"], ["api_environments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("environment_id", "key", name="uq_api_env_var_key"),
    )
    op.create_index("ix_api_environment_variables_environment_id", "api_environment_variables", ["environment_id"], unique=False)
    op.create_index("ix_api_environment_variables_key", "api_environment_variables", ["key"], unique=False)

    op.create_table(
        "api_request_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("saved_request_id", sa.Integer(), nullable=True),
        sa.Column("collection_id", sa.Integer(), nullable=True),
        sa.Column("request_name", sa.String(length=200), nullable=False),
        sa.Column("method", sa.String(length=16), nullable=False),
        sa.Column("redacted_url", sa.String(length=2048), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=True),
        sa.Column("duration_ms", sa.Float(), nullable=True),
        sa.Column("response_size", sa.Integer(), nullable=False),
        sa.Column("response_content_type", sa.String(length=160), nullable=True),
        sa.Column("execution_status", sa.String(length=32), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("redacted_request_snapshot", sa.JSON(), nullable=False),
        sa.Column("assertions_summary", sa.JSON(), nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["collection_id"], ["api_collections.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["saved_request_id"], ["api_saved_requests.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_api_request_history_saved_request_id", "api_request_history", ["saved_request_id"], unique=False)
    op.create_index("ix_api_request_history_collection_id", "api_request_history", ["collection_id"], unique=False)
    op.create_index("ix_api_request_history_method", "api_request_history", ["method"], unique=False)
    op.create_index("ix_api_request_history_status_code", "api_request_history", ["status_code"], unique=False)
    op.create_index("ix_api_request_history_execution_status", "api_request_history", ["execution_status"], unique=False)
    op.create_index("ix_api_request_history_executed_at", "api_request_history", ["executed_at"], unique=False)


def downgrade() -> None:
    op.drop_table("api_request_history")
    op.drop_table("api_environment_variables")
    op.drop_table("api_environments")
    op.drop_table("api_saved_requests")
    op.drop_table("api_folders")
    op.drop_table("api_collections")
    op.drop_table("api_secrets")
