"""Phase 7 tables: Database Management connections, query history, and saved queries.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-22 15:35:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005"
down_revision: Union[str, Sequence[str], None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "database_connections",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("database_type", sa.String(length=32), nullable=False),
        sa.Column("host", sa.String(length=255), nullable=True),
        sa.Column("port", sa.Integer(), nullable=True),
        sa.Column("database_name", sa.String(length=160), nullable=True),
        sa.Column("username", sa.String(length=160), nullable=True),
        sa.Column("sqlite_file_path", sa.String(length=1024), nullable=True),
        sa.Column("credential_reference", sa.String(length=255), nullable=True),
        sa.Column("ssl_configuration", sa.JSON(), nullable=False),
        sa.Column("is_read_only", sa.Boolean(), nullable=False),
        sa.Column("last_connected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_database_connections_name", "database_connections", ["name"], unique=True)
    op.create_index("ix_database_connections_database_type", "database_connections", ["database_type"])
    op.create_index("ix_database_connections_last_connected_at", "database_connections", ["last_connected_at"])

    op.create_table(
        "database_query_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("connection_id", sa.Integer(), nullable=False),
        sa.Column("query_text", sa.Text(), nullable=False),
        sa.Column("execution_status", sa.String(length=32), nullable=False),
        sa.Column("execution_duration", sa.Float(), nullable=False),
        sa.Column("returned_row_count", sa.Integer(), nullable=False),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["connection_id"], ["database_connections.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_database_query_history_connection_id", "database_query_history", ["connection_id"])
    op.create_index("ix_database_query_history_execution_status", "database_query_history", ["execution_status"])
    op.create_index("ix_database_query_history_executed_at", "database_query_history", ["executed_at"])

    op.create_table(
        "saved_queries",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("query_text", sa.Text(), nullable=False),
        sa.Column("connection_id", sa.Integer(), nullable=True),
        sa.Column("folder_name", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["connection_id"], ["database_connections.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_saved_queries_name", "saved_queries", ["name"])
    op.create_index("ix_saved_queries_connection_id", "saved_queries", ["connection_id"])
    op.create_index("ix_saved_queries_folder_name", "saved_queries", ["folder_name"])


def downgrade() -> None:
    op.drop_index("ix_saved_queries_folder_name", table_name="saved_queries")
    op.drop_index("ix_saved_queries_connection_id", table_name="saved_queries")
    op.drop_index("ix_saved_queries_name", table_name="saved_queries")
    op.drop_table("saved_queries")

    op.drop_index("ix_database_query_history_executed_at", table_name="database_query_history")
    op.drop_index("ix_database_query_history_execution_status", table_name="database_query_history")
    op.drop_index("ix_database_query_history_connection_id", table_name="database_query_history")
    op.drop_table("database_query_history")

    op.drop_index("ix_database_connections_last_connected_at", table_name="database_connections")
    op.drop_index("ix_database_connections_database_type", table_name="database_connections")
    op.drop_index("ix_database_connections_name", table_name="database_connections")
    op.drop_table("database_connections")
