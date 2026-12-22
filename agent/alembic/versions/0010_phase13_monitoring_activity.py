"""Phase 13 tables: ActivityEvent, MonitoringAlert, MonitoringPreference, SystemMetricSnapshot.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-22 17:10:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0010"
down_revision: Union[str, Sequence[str], None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "monitoring_activity_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("source_module", sa.String(length=64), nullable=False),
        sa.Column("event_type", sa.String(length=96), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("workspace_id", sa.Integer(), nullable=True),
        sa.Column("entity_type", sa.String(length=64), nullable=True),
        sa.Column("entity_id", sa.String(length=128), nullable=True),
        sa.Column("status", sa.String(length=48), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_monitoring_activity_events_source_module", "monitoring_activity_events", ["source_module"])
    op.create_index("ix_monitoring_activity_events_event_type", "monitoring_activity_events", ["event_type"])
    op.create_index("ix_monitoring_activity_events_severity", "monitoring_activity_events", ["severity"])
    op.create_index("ix_monitoring_activity_events_project_id", "monitoring_activity_events", ["project_id"])
    op.create_index("ix_monitoring_activity_events_workspace_id", "monitoring_activity_events", ["workspace_id"])
    op.create_index("ix_monitoring_activity_events_entity_type", "monitoring_activity_events", ["entity_type"])
    op.create_index("ix_monitoring_activity_events_status", "monitoring_activity_events", ["status"])
    op.create_index("ix_monitoring_activity_events_created_at", "monitoring_activity_events", ["created_at"])

    op.create_table(
        "monitoring_alerts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("dedupe_key", sa.String(length=160), nullable=False),
        sa.Column("source_module", sa.String(length=64), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("entity_type", sa.String(length=64), nullable=True),
        sa.Column("entity_id", sa.String(length=128), nullable=True),
        sa.Column("is_read", sa.Boolean(), nullable=False),
        sa.Column("is_dismissed", sa.Boolean(), nullable=False),
        sa.Column("is_resolved", sa.Boolean(), nullable=False),
        sa.Column("occurrence_count", sa.Integer(), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_monitoring_alerts_dedupe_key", "monitoring_alerts", ["dedupe_key"])
    op.create_index("ix_monitoring_alerts_source_module", "monitoring_alerts", ["source_module"])
    op.create_index("ix_monitoring_alerts_category", "monitoring_alerts", ["category"])
    op.create_index("ix_monitoring_alerts_severity", "monitoring_alerts", ["severity"])
    op.create_index("ix_monitoring_alerts_project_id", "monitoring_alerts", ["project_id"])
    op.create_index("ix_monitoring_alerts_is_read", "monitoring_alerts", ["is_read"])
    op.create_index("ix_monitoring_alerts_is_dismissed", "monitoring_alerts", ["is_dismissed"])
    op.create_index("ix_monitoring_alerts_is_resolved", "monitoring_alerts", ["is_resolved"])
    op.create_index("ix_monitoring_alerts_last_seen_at", "monitoring_alerts", ["last_seen_at"])

    op.create_table(
        "monitoring_preferences",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("metrics_poll_interval_seconds", sa.Integer(), nullable=False),
        sa.Column("process_poll_interval_seconds", sa.Integer(), nullable=False),
        sa.Column("retention_days", sa.Integer(), nullable=False),
        sa.Column("max_snapshot_rows", sa.Integer(), nullable=False),
        sa.Column("max_activity_rows", sa.Integer(), nullable=False),
        sa.Column("cpu_warning_threshold", sa.Float(), nullable=False),
        sa.Column("cpu_critical_threshold", sa.Float(), nullable=False),
        sa.Column("memory_warning_threshold", sa.Float(), nullable=False),
        sa.Column("memory_critical_threshold", sa.Float(), nullable=False),
        sa.Column("disk_warning_threshold", sa.Float(), nullable=False),
        sa.Column("disk_critical_threshold", sa.Float(), nullable=False),
        sa.Column("enable_resource_alerts", sa.Boolean(), nullable=False),
        sa.Column("enable_docker_alerts", sa.Boolean(), nullable=False),
        sa.Column("enable_desktop_notifications", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "monitoring_system_snapshots",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("cpu_percent", sa.Float(), nullable=False),
        sa.Column("memory_percent", sa.Float(), nullable=False),
        sa.Column("memory_used_mb", sa.Float(), nullable=False),
        sa.Column("memory_total_mb", sa.Float(), nullable=False),
        sa.Column("disk_percent", sa.Float(), nullable=False),
        sa.Column("network_upload_bps", sa.Float(), nullable=False),
        sa.Column("network_download_bps", sa.Float(), nullable=False),
        sa.Column("active_processes", sa.Integer(), nullable=False),
        sa.Column("devstation_processes", sa.Integer(), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_monitoring_system_snapshots_captured_at", "monitoring_system_snapshots", ["captured_at"])


def downgrade() -> None:
    op.drop_index("ix_monitoring_system_snapshots_captured_at", table_name="monitoring_system_snapshots")
    op.drop_table("monitoring_system_snapshots")
    op.drop_table("monitoring_preferences")
    op.drop_index("ix_monitoring_alerts_last_seen_at", table_name="monitoring_alerts")
    op.drop_index("ix_monitoring_alerts_is_resolved", table_name="monitoring_alerts")
    op.drop_index("ix_monitoring_alerts_is_dismissed", table_name="monitoring_alerts")
    op.drop_index("ix_monitoring_alerts_is_read", table_name="monitoring_alerts")
    op.drop_index("ix_monitoring_alerts_project_id", table_name="monitoring_alerts")
    op.drop_index("ix_monitoring_alerts_severity", table_name="monitoring_alerts")
    op.drop_index("ix_monitoring_alerts_category", table_name="monitoring_alerts")
    op.drop_index("ix_monitoring_alerts_source_module", table_name="monitoring_alerts")
    op.drop_index("ix_monitoring_alerts_dedupe_key", table_name="monitoring_alerts")
    op.drop_table("monitoring_alerts")
    op.drop_index("ix_monitoring_activity_events_created_at", table_name="monitoring_activity_events")
    op.drop_index("ix_monitoring_activity_events_status", table_name="monitoring_activity_events")
    op.drop_index("ix_monitoring_activity_events_entity_type", table_name="monitoring_activity_events")
    op.drop_index("ix_monitoring_activity_events_workspace_id", table_name="monitoring_activity_events")
    op.drop_index("ix_monitoring_activity_events_project_id", table_name="monitoring_activity_events")
    op.drop_index("ix_monitoring_activity_events_severity", table_name="monitoring_activity_events")
    op.drop_index("ix_monitoring_activity_events_event_type", table_name="monitoring_activity_events")
    op.drop_index("ix_monitoring_activity_events_source_module", table_name="monitoring_activity_events")
    op.drop_table("monitoring_activity_events")
