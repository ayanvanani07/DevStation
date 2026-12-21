"""Phase 2 tables: projects, project_technologies, workspaces, workspace_projects, activities.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-22 01:35:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002"
down_revision: Union[str, Sequence[str], None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "projects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("path", sa.String(length=1024), nullable=False),
        sa.Column("normalized_path", sa.String(length=1024), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("primary_technology", sa.String(length=80), nullable=False),
        sa.Column("detected_technologies", sa.JSON(), nullable=False),
        sa.Column("detected_frameworks", sa.JSON(), nullable=False),
        sa.Column("package_manager", sa.String(length=80), nullable=True),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("has_git", sa.Boolean(), nullable=False),
        sa.Column("git_branch", sa.String(length=128), nullable=True),
        sa.Column("git_remote_url", sa.String(length=512), nullable=True),
        sa.Column("is_favorite", sa.Boolean(), nullable=False),
        sa.Column("last_opened_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_projects_name", "projects", ["name"], unique=False)
    op.create_index("ix_projects_path", "projects", ["path"], unique=True)
    op.create_index("ix_projects_normalized_path", "projects", ["normalized_path"], unique=True)
    op.create_index("ix_projects_category", "projects", ["category"], unique=False)
    op.create_index("ix_projects_primary_technology", "projects", ["primary_technology"], unique=False)
    op.create_index("ix_projects_is_favorite", "projects", ["is_favorite"], unique=False)
    op.create_index("ix_projects_last_opened_at", "projects", ["last_opened_at"], unique=False)

    op.create_table(
        "project_technologies",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=True),
        sa.Column("detection_source", sa.String(length=255), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "project_id",
            "name",
            "category",
            "detection_source",
            name="uq_project_tech_source",
        ),
    )
    op.create_index("ix_project_technologies_project_id", "project_technologies", ["project_id"], unique=False)
    op.create_index("ix_project_technologies_name", "project_technologies", ["name"], unique=False)
    op.create_index("ix_project_technologies_category", "project_technologies", ["category"], unique=False)

    op.create_table(
        "workspaces",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_default", sa.Boolean(), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_workspaces_name", "workspaces", ["name"], unique=True)
    op.create_index("ix_workspaces_is_default", "workspaces", ["is_default"], unique=False)
    op.create_index("ix_workspaces_last_used_at", "workspaces", ["last_used_at"], unique=False)

    op.create_table(
        "workspace_projects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workspace_id", "project_id", name="uq_workspace_project"),
    )
    op.create_index("ix_workspace_projects_workspace_id", "workspace_projects", ["workspace_id"], unique=False)
    op.create_index("ix_workspace_projects_project_id", "workspace_projects", ["project_id"], unique=False)

    op.create_table(
        "activities",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("entity_type", sa.String(length=48), nullable=False),
        sa.Column("entity_id", sa.Integer(), nullable=True),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_activities_entity_type", "activities", ["entity_type"], unique=False)
    op.create_index("ix_activities_entity_id", "activities", ["entity_id"], unique=False)
    op.create_index("ix_activities_project_id", "activities", ["project_id"], unique=False)
    op.create_index("ix_activities_action", "activities", ["action"], unique=False)
    op.create_index("ix_activities_created_at", "activities", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_activities_created_at", table_name="activities")
    op.drop_index("ix_activities_action", table_name="activities")
    op.drop_index("ix_activities_project_id", table_name="activities")
    op.drop_index("ix_activities_entity_id", table_name="activities")
    op.drop_index("ix_activities_entity_type", table_name="activities")
    op.drop_table("activities")

    op.drop_index("ix_workspace_projects_project_id", table_name="workspace_projects")
    op.drop_index("ix_workspace_projects_workspace_id", table_name="workspace_projects")
    op.drop_table("workspace_projects")

    op.drop_index("ix_workspaces_last_used_at", table_name="workspaces")
    op.drop_index("ix_workspaces_is_default", table_name="workspaces")
    op.drop_index("ix_workspaces_name", table_name="workspaces")
    op.drop_table("workspaces")

    op.drop_index("ix_project_technologies_category", table_name="project_technologies")
    op.drop_index("ix_project_technologies_name", table_name="project_technologies")
    op.drop_index("ix_project_technologies_project_id", table_name="project_technologies")
    op.drop_table("project_technologies")

    op.drop_index("ix_projects_last_opened_at", table_name="projects")
    op.drop_index("ix_projects_is_favorite", table_name="projects")
    op.drop_index("ix_projects_primary_technology", table_name="projects")
    op.drop_index("ix_projects_category", table_name="projects")
    op.drop_index("ix_projects_normalized_path", table_name="projects")
    op.drop_index("ix_projects_path", table_name="projects")
    op.drop_index("ix_projects_name", table_name="projects")
    op.drop_table("projects")
