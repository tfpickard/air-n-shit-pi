"""Initial schema

Revision ID: 20251217_0001
Revises:
Create Date: 2025-12-17 10:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20251217_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create initial schema"""

    # Create readings table
    op.create_table(
        "readings",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ts_epoch", sa.BigInteger(), nullable=False),
        sa.Column("sensor_type", sa.String(length=50), nullable=False),
        sa.Column("values", sa.JSON(), nullable=False),
        sa.Column("schema_version", sa.String(length=20), nullable=False),
        sa.Column(
            "ingest_status",
            sa.Enum("PENDING", "SENT", "FAILED", name="ingeststatus"),
            nullable=False,
        ),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    # Create indexes for readings
    op.create_index("idx_device_ts_epoch", "readings", ["device_id", "ts_epoch"])
    op.create_index("idx_ingest_status_attempt", "readings", ["ingest_status", "attempt_count"])
    op.create_index("idx_sensor_type_ts", "readings", ["sensor_type", "ts_epoch"])
    op.create_index(op.f("ix_readings_device_id"), "readings", ["device_id"])
    op.create_index(op.f("ix_readings_ingest_status"), "readings", ["ingest_status"])
    op.create_index(op.f("ix_readings_sensor_type"), "readings", ["sensor_type"])
    op.create_index(op.f("ix_readings_ts"), "readings", ["ts"])
    op.create_index(op.f("ix_readings_ts_epoch"), "readings", ["ts_epoch"])

    # Create gps_fixes table
    op.create_table(
        "gps_fixes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ts_epoch", sa.BigInteger(), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("altitude", sa.Float(), nullable=True),
        sa.Column("speed", sa.Float(), nullable=True),
        sa.Column("course", sa.Float(), nullable=True),
        sa.Column("fix_quality", sa.Integer(), nullable=True),
        sa.Column("satellites", sa.Integer(), nullable=True),
        sa.Column("hdop", sa.Float(), nullable=True),
        sa.Column("schema_version", sa.String(length=20), nullable=False),
        sa.Column(
            "ingest_status",
            sa.Enum("PENDING", "SENT", "FAILED", name="ingeststatus"),
            nullable=False,
        ),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "latitude IS NULL OR (latitude >= -90 AND latitude <= 90)", name="ck_latitude"
        ),
        sa.CheckConstraint(
            "longitude IS NULL OR (longitude >= -180 AND longitude <= 180)", name="ck_longitude"
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    # Create indexes for gps_fixes
    op.create_index("idx_gps_coordinates", "gps_fixes", ["latitude", "longitude"])
    op.create_index("idx_gps_device_ts_epoch", "gps_fixes", ["device_id", "ts_epoch"])
    op.create_index(op.f("ix_gps_fixes_device_id"), "gps_fixes", ["device_id"])
    op.create_index(op.f("ix_gps_fixes_ingest_status"), "gps_fixes", ["ingest_status"])
    op.create_index(op.f("ix_gps_fixes_ts"), "gps_fixes", ["ts"])
    op.create_index(op.f("ix_gps_fixes_ts_epoch"), "gps_fixes", ["ts_epoch"])

    # Create device_state table (singleton)
    op.create_table(
        "device_state",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("last_boot_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("software_version", sa.String(length=100), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("health_status", sa.String(length=20), nullable=False),
        sa.Column("health_details", sa.JSON(), nullable=True),
        sa.Column("sensor_health", sa.JSON(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("id = 1", name="ck_singleton"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("device_id"),
    )

    # Create config_history table
    op.create_table(
        "config_history",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("applied_by", sa.String(length=100), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )

    # Create indexes for config_history
    op.create_index("idx_config_version", "config_history", ["version"])
    op.create_index(op.f("ix_config_history_version"), "config_history", ["version"])


def downgrade() -> None:
    """Drop all tables"""
    op.drop_table("config_history")
    op.drop_table("device_state")
    op.drop_table("gps_fixes")
    op.drop_table("readings")

    # Drop enum types (for PostgreSQL compatibility)
    sa.Enum(name="ingeststatus").drop(op.get_bind(), checkfirst=True)
