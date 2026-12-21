"""Phase 5 tables: repositories.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-22 02:15:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003"
down_revision: Union[str, Sequence[str], None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "repositories",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("repository_path", sa.String(length=1024), nullable=False),
        sa.Column("normalized_path", sa.String(length=1024), nullable=False),
        sa.Column("repository_name", sa.String(length=160), nullable=False),
        sa.Column("current_branch", sa.String(length=128), nullable=True),
        sa.Column("default_branch", sa.String(length=128), nullable=True),
        sa.Column("latest_commit_hash", sa.String(length=64), nullable=True),
        sa.Column("latest_commit_message", sa.String(length=512), nullable=True),
        sa.Column("last_scanned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_repositories_project_id", "repositories", ["project_id"], unique=False)
    op.create_index("ix_repositories_repository_path", "repositories", ["repository_path"], unique=True)
    op.create_index("ix_repositories_normalized_path", "repositories", ["normalized_path"], unique=True)
    op.create_index("ix_repositories_repository_name", "repositories", ["repository_name"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_repositories_repository_name", table_name="repositories")
    op.drop_index("ix_repositories_normalized_path", table_name="repositories")
    op.drop_index("ix_repositories_repository_path", table_name="repositories")
    op.drop_index("ix_repositories_project_id", table_name="repositories")
    op.drop_table("repositories")
