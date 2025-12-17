"""
SQLAlchemy database models for edge system
"""

import enum
from datetime import datetime
from typing import Any, Dict
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Enum,
    Float,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class IngestStatus(enum.Enum):
    """Status of reading upload to cloud"""

    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"


class Reading(Base):
    """Sensor readings time series table"""

    __tablename__ = "readings"

    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))

    # Foreign keys and identifiers
    device_id = Column(String(36), nullable=False, index=True)

    # Timestamps
    ts = Column(DateTime(timezone=True), nullable=False, index=True)
    ts_epoch = Column(BigInteger, nullable=False, index=True)

    # Sensor data
    sensor_type = Column(String(50), nullable=False, index=True)
    values = Column(JSON, nullable=False)
    schema_version = Column(String(20), nullable=False, default="1.0.0")

    # Upload tracking
    ingest_status = Column(
        Enum(IngestStatus), nullable=False, default=IngestStatus.PENDING, index=True
    )
    attempt_count = Column(Integer, nullable=False, default=0)
    last_attempt_at = Column(DateTime(timezone=True), nullable=True)

    # Metadata
    metadata = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_device_ts_epoch", "device_id", "ts_epoch"),
        Index("idx_ingest_status_attempt", "ingest_status", "attempt_count"),
        Index("idx_sensor_type_ts", "sensor_type", "ts_epoch"),
    )

    def __repr__(self) -> str:
        return f"<Reading(id={self.id}, device_id={self.device_id}, sensor_type={self.sensor_type}, ts={self.ts})>"


class GPSFix(Base):
    """GPS location fixes table"""

    __tablename__ = "gps_fixes"

    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))

    # Foreign keys
    device_id = Column(String(36), nullable=False, index=True)

    # Timestamps
    ts = Column(DateTime(timezone=True), nullable=False, index=True)
    ts_epoch = Column(BigInteger, nullable=False, index=True)

    # GPS data
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    altitude = Column(Float, nullable=True)
    speed = Column(Float, nullable=True)
    course = Column(Float, nullable=True)

    # Quality metrics
    fix_quality = Column(Integer, nullable=True)
    satellites = Column(Integer, nullable=True)
    hdop = Column(Float, nullable=True)

    # Schema versioning
    schema_version = Column(String(20), nullable=False, default="1.0.0")

    # Upload tracking
    ingest_status = Column(
        Enum(IngestStatus), nullable=False, default=IngestStatus.PENDING, index=True
    )
    attempt_count = Column(Integer, nullable=False, default=0)
    last_attempt_at = Column(DateTime(timezone=True), nullable=True)

    # Metadata
    created_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_gps_device_ts_epoch", "device_id", "ts_epoch"),
        Index("idx_gps_coordinates", "latitude", "longitude"),
        CheckConstraint("latitude IS NULL OR (latitude >= -90 AND latitude <= 90)", name="ck_latitude"),
        CheckConstraint(
            "longitude IS NULL OR (longitude >= -180 AND longitude <= 180)", name="ck_longitude"
        ),
    )

    def __repr__(self) -> str:
        return f"<GPSFix(id={self.id}, device_id={self.device_id}, lat={self.latitude}, lon={self.longitude})>"


class DeviceState(Base):
    """Device state singleton table (one row per device)"""

    __tablename__ = "device_state"

    # Singleton pattern - only one row allowed
    id = Column(Integer, primary_key=True, default=1)

    # Device identification
    device_id = Column(String(36), nullable=False, unique=True)

    # Boot and version info
    last_boot_at = Column(DateTime(timezone=True), nullable=False)
    software_version = Column(String(100), nullable=False)

    # Health tracking
    last_seen_at = Column(DateTime(timezone=True), nullable=False)
    health_status = Column(String(20), nullable=False, default="healthy")
    health_details = Column(JSON, nullable=True)

    # Sensor health breakdown
    sensor_health = Column(JSON, nullable=True)

    # Metadata
    updated_at = Column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    __table_args__ = (CheckConstraint("id = 1", name="ck_singleton"),)

    def __repr__(self) -> str:
        return f"<DeviceState(device_id={self.device_id}, health={self.health_status})>"


class ConfigHistory(Base):
    """Configuration change audit trail"""

    __tablename__ = "config_history"

    # Primary key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))

    # Version tracking
    version = Column(Integer, nullable=False, autoincrement=True, index=True)

    # Configuration data
    config = Column(JSON, nullable=False)

    # Audit info
    applied_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    applied_by = Column(String(100), nullable=True)  # 'system', 'api', 'manual'

    # Optional change description
    description = Column(Text, nullable=True)

    __table_args__ = (Index("idx_config_version", "version"),)

    def __repr__(self) -> str:
        return f"<ConfigHistory(id={self.id}, version={self.version}, applied_at={self.applied_at})>"
