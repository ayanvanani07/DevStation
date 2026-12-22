"""Phase 14 tables: PairedDevice, PairedSession, PairingChallenge, SystemBackupRecord.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-22 20:30:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0011"
down_revision: Union[str, Sequence[str], None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "paired_devices",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("device_id", sa.String(length=128), nullable=False),
        sa.Column("device_name", sa.String(length=160), nullable=False),
        sa.Column("client_origin", sa.String(length=255), nullable=True),
        sa.Column("user_agent", sa.String(length=300), nullable=True),
        sa.Column("allowed_scopes", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("paired_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_active_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_paired_devices_device_id", "paired_devices", ["device_id"], unique=True)
    op.create_index("ix_paired_devices_status", "paired_devices", ["status"])

    op.create_table(
        "paired_sessions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("device_pk", sa.Integer(), nullable=False),
        sa.Column("session_jti", sa.String(length=96), nullable=False),
        sa.Column("refresh_token_hash", sa.String(length=128), nullable=True),
        sa.Column("csrf_token_hash", sa.String(length=128), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("refresh_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked", sa.Boolean(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["device_pk"], ["paired_devices.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_paired_sessions_device_pk", "paired_sessions", ["device_pk"])
    op.create_index("ix_paired_sessions_session_jti", "paired_sessions", ["session_jti"], unique=True)
    op.create_index("ix_paired_sessions_refresh_token_hash", "paired_sessions", ["refresh_token_hash"], unique=True)
    op.create_index("ix_paired_sessions_expires_at", "paired_sessions", ["expires_at"])
    op.create_index("ix_paired_sessions_revoked", "paired_sessions", ["revoked"])

    op.create_table(
        "pairing_challenges",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("challenge_id", sa.String(length=64), nullable=False),
        sa.Column("code_hash", sa.String(length=128), nullable=False),
        sa.Column("claim_secret_hash", sa.String(length=128), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("device_name", sa.String(length=160), nullable=True),
        sa.Column("device_id", sa.String(length=128), nullable=True),
        sa.Column("client_origin", sa.String(length=255), nullable=True),
        sa.Column("user_agent", sa.String(length=300), nullable=True),
        sa.Column("requested_scopes", sa.JSON(), nullable=False),
        sa.Column("approved_scopes", sa.JSON(), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pairing_challenges_challenge_id", "pairing_challenges", ["challenge_id"], unique=True)
    op.create_index("ix_pairing_challenges_code_hash", "pairing_challenges", ["code_hash"], unique=True)
    op.create_index("ix_pairing_challenges_status", "pairing_challenges", ["status"])
    op.create_index("ix_pairing_challenges_expires_at", "pairing_challenges", ["expires_at"])

    op.create_table(
        "system_backup_records",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("file_path", sa.String(length=1024), nullable=False),
        sa.Column("sha256", sa.String(length=128), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("schema_version", sa.String(length=32), nullable=False),
        sa.Column("app_version", sa.String(length=32), nullable=False),
        sa.Column("integrity_status", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_system_backup_records_filename", "system_backup_records", ["filename"], unique=True)
    op.create_index("ix_system_backup_records_created_at", "system_backup_records", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_system_backup_records_created_at", table_name="system_backup_records")
    op.drop_index("ix_system_backup_records_filename", table_name="system_backup_records")
    op.drop_table("system_backup_records")
    op.drop_index("ix_pairing_challenges_expires_at", table_name="pairing_challenges")
    op.drop_index("ix_pairing_challenges_status", table_name="pairing_challenges")
    op.drop_index("ix_pairing_challenges_code_hash", table_name="pairing_challenges")
    op.drop_index("ix_pairing_challenges_challenge_id", table_name="pairing_challenges")
    op.drop_table("pairing_challenges")
    op.drop_index("ix_paired_sessions_revoked", table_name="paired_sessions")
    op.drop_index("ix_paired_sessions_expires_at", table_name="paired_sessions")
    op.drop_index("ix_paired_sessions_refresh_token_hash", table_name="paired_sessions")
    op.drop_index("ix_paired_sessions_session_jti", table_name="paired_sessions")
    op.drop_index("ix_paired_sessions_device_pk", table_name="paired_sessions")
    op.drop_table("paired_sessions")
    op.drop_index("ix_paired_devices_status", table_name="paired_devices")
    op.drop_index("ix_paired_devices_device_id", table_name="paired_devices")
    op.drop_table("paired_devices")
