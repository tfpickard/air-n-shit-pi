"""
Pydantic models for shared data structures
Generated from JSON schemas v1.0.0
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Literal, Optional, Union
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


SCHEMA_VERSION = "1.0.0"


class SensorType(str, Enum):
    """Sensor type enumeration"""
    SCD40 = "scd40"
    SGP40 = "sgp40"
    PRESENCE = "presence"


class HealthStatus(str, Enum):
    """Sensor health status"""
    OK = "ok"
    DEGRADED = "degraded"
    FAILED = "failed"


class DeviceHealthStatus(str, Enum):
    """Device overall health status"""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    CRITICAL = "critical"
    OFFLINE = "offline"


class SCD40Values(BaseModel):
    """SCD40 CO₂ sensor values"""
    co2_ppm: float = Field(..., ge=0, le=40000, description="CO₂ concentration in ppm")
    temperature_c: Optional[float] = Field(None, ge=-40, le=125, description="Temperature in Celsius")
    humidity_percent: Optional[float] = Field(None, ge=0, le=100, description="Relative humidity %")


class SGP40Values(BaseModel):
    """SGP40 VOC sensor values"""
    voc_index: float = Field(..., ge=0, le=500, description="VOC index (100 = average)")
    raw_signal: Optional[int] = Field(None, description="Raw sensor signal")
    iaq_index: Optional[float] = Field(None, ge=0, le=500, description="Indoor Air Quality index")


class PresenceValues(BaseModel):
    """Human presence sensor values"""
    detected: bool = Field(..., description="Presence detected")
    confidence: Optional[float] = Field(None, ge=0, le=1, description="Detection confidence")
    distance_cm: Optional[float] = Field(None, ge=0, description="Distance in centimeters")


class ReadingMetadata(BaseModel):
    """Optional reading metadata"""
    read_duration_ms: Optional[float] = Field(None, description="Sensor read duration in ms")
    retry_count: Optional[int] = Field(None, description="Number of retries")
    sensor_health: Optional[HealthStatus] = Field(None, description="Sensor health at read time")


class Reading(BaseModel):
    """Sensor reading with traceability"""
    id: UUID = Field(..., description="Unique reading identifier")
    device_id: UUID = Field(..., description="Device identifier")
    ts: datetime = Field(..., description="ISO 8601 UTC timestamp")
    ts_epoch: int = Field(..., ge=0, description="Unix epoch timestamp")
    sensor_type: SensorType = Field(..., description="Sensor type")
    values: Union[SCD40Values, SGP40Values, PresenceValues] = Field(..., description="Sensor values")
    schema_version: Literal["1.0.0"] = Field(SCHEMA_VERSION, description="Schema version")
    metadata: Optional[ReadingMetadata] = Field(None, description="Optional metadata")

    @field_validator("ts_epoch")
    @classmethod
    def validate_epoch(cls, v: int, info) -> int:
        """Validate epoch matches datetime if both present"""
        # This is a basic validation; in production you'd want to check consistency
        if v < 0:
            raise ValueError("ts_epoch must be non-negative")
        return v


class GPSFix(BaseModel):
    """GPS location fix"""
    id: UUID = Field(..., description="Unique fix identifier")
    device_id: UUID = Field(..., description="Device identifier")
    ts: datetime = Field(..., description="ISO 8601 UTC timestamp")
    ts_epoch: int = Field(..., ge=0, description="Unix epoch timestamp")
    latitude: Optional[float] = Field(None, ge=-90, le=90, description="Latitude in decimal degrees")
    longitude: Optional[float] = Field(None, ge=-180, le=180, description="Longitude in decimal degrees")
    altitude: Optional[float] = Field(None, description="Altitude in meters")
    speed: Optional[float] = Field(None, ge=0, description="Speed in m/s")
    course: Optional[float] = Field(None, ge=0, le=360, description="Course in degrees")
    fix_quality: Optional[int] = Field(None, ge=0, le=9, description="Fix quality indicator")
    satellites: Optional[int] = Field(None, ge=0, description="Number of satellites")
    hdop: Optional[float] = Field(None, ge=0, description="Horizontal dilution of precision")
    schema_version: Literal["1.0.0"] = Field(SCHEMA_VERSION, description="Schema version")

    def has_valid_fix(self) -> bool:
        """Check if GPS fix is valid"""
        return (
            self.latitude is not None
            and self.longitude is not None
            and self.fix_quality is not None
            and self.fix_quality >= 1
        )


class DeviceLocation(BaseModel):
    """Device deployment location"""
    name: Optional[str] = Field(None, description="Location name")
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)


class Device(BaseModel):
    """IoT device metadata"""
    id: UUID = Field(..., description="Unique device identifier")
    name: Optional[str] = Field(None, min_length=1, max_length=100, description="Device name")
    device_type: Optional[str] = Field("raspberry-pi-4", description="Device hardware type")
    software_version: Optional[str] = Field(None, description="Software version")
    registered_at: Optional[datetime] = Field(None, description="Registration timestamp")
    last_seen_at: Optional[datetime] = Field(None, description="Last communication timestamp")
    health_status: Optional[DeviceHealthStatus] = Field(None, description="Health status")
    location: Optional[DeviceLocation] = Field(None, description="Device location")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")
    schema_version: Literal["1.0.0"] = Field(SCHEMA_VERSION, description="Schema version")


class IngestRequest(BaseModel):
    """Authenticated batch upload request"""
    device_id: UUID = Field(..., description="Device making request")
    timestamp: datetime = Field(..., description="Request timestamp")
    nonce: UUID = Field(..., description="Unique nonce for replay protection")
    body_hash: str = Field(..., pattern=r"^[a-f0-9]{64}$", description="SHA-256 of readings")
    signature: str = Field(..., pattern=r"^[a-f0-9]{128}$", description="Ed25519 signature")
    readings: List[Reading] = Field(..., min_length=1, max_length=1000, description="Batch of readings")
    gps_fixes: Optional[List[GPSFix]] = Field(None, max_length=1000, description="GPS fixes")
    schema_version: Literal["1.0.0"] = Field(SCHEMA_VERSION, description="Schema version")


class RejectedReading(BaseModel):
    """Rejected reading with reason"""
    id: UUID = Field(..., description="Reading ID")
    reason: str = Field(..., description="Rejection reason")
    error_code: Optional[str] = Field(None, description="Machine-readable error code")


class IngestResponse(BaseModel):
    """Cloud ingest response with acknowledgements"""
    status: Literal["success", "partial", "error"] = Field(..., description="Overall status")
    timestamp: datetime = Field(..., description="Server processing timestamp")
    ingested_count: int = Field(..., ge=0, description="Number of readings ingested")
    ingested_ids: Optional[List[UUID]] = Field(None, description="Successfully ingested IDs")
    rejected: Optional[List[RejectedReading]] = Field(None, description="Rejected readings")
    message: Optional[str] = Field(None, description="Human-readable message")
    schema_version: Literal["1.0.0"] = Field(SCHEMA_VERSION, description="Schema version")
