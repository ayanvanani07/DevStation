"""Phase 11 tables: DocumentationHistory, CodeSnippet, DocumentationTemplate, DocumentationIndex.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-22 16:40:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0008"
down_revision: Union[str, Sequence[str], None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "documentation_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("file_path", sa.String(length=512), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("accessed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_doc_history_project_id", "documentation_history", ["project_id"])
    op.create_index("ix_doc_history_action", "documentation_history", ["action"])
    op.create_index("ix_doc_history_accessed_at", "documentation_history", ["accessed_at"])

    op.create_table(
        "code_snippets",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("language", sa.String(length=48), nullable=False),
        sa.Column("code_content", sa.Text(), nullable=False),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("is_favorite", sa.Boolean(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_code_snippets_title", "code_snippets", ["title"])
    op.create_index("ix_code_snippets_language", "code_snippets", ["language"])
    op.create_index("ix_code_snippets_is_favorite", "code_snippets", ["is_favorite"])
    op.create_index("ix_code_snippets_project_id", "code_snippets", ["project_id"])

    op.create_table(
        "documentation_templates",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("template_type", sa.String(length=64), nullable=False),
        sa.Column("template_content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_doc_templates_name", "documentation_templates", ["name"], unique=True)
    op.create_index("ix_doc_templates_type", "documentation_templates", ["template_type"])

    op.create_table(
        "documentation_indexes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("file_path", sa.String(length=512), nullable=False),
        sa.Column("file_type", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column("headings", sa.JSON(), nullable=False),
        sa.Column("search_excerpt", sa.Text(), nullable=True),
        sa.Column("indexed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "file_path", name="uq_doc_index_project_path"),
    )
    op.create_index("ix_doc_indexes_project_id", "documentation_indexes", ["project_id"])
    op.create_index("ix_doc_indexes_file_type", "documentation_indexes", ["file_type"])
    op.create_index("ix_doc_indexes_indexed_at", "documentation_indexes", ["indexed_at"])


def downgrade() -> None:
    op.drop_table("documentation_indexes")
    op.drop_table("documentation_templates")
    op.drop_table("code_snippets")
    op.drop_table("documentation_history")
