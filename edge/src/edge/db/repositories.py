"""
Repository pattern for data access

Provides clean abstraction over SQLAlchemy queries
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import and_, desc, func, or_
from sqlalchemy.orm import Session

from .models import ConfigHistory, DeviceState, GPSFix, IngestStatus, Reading


class ReadingRepository:
    """Repository for sensor readings"""

    def __init__(self, db: Session):
        self.db = db

    def create(self, reading: Reading) -> Reading:
        """Create a new reading"""
        self.db.add(reading)
        self.db.flush()
        return reading

    def create_many(self, readings: List[Reading]) -> List[Reading]:
        """Bulk create readings"""
        self.db.add_all(readings)
        self.db.flush()
        return readings

    def get_by_id(self, reading_id: str) -> Optional[Reading]:
        """Get reading by ID"""
        return self.db.query(Reading).filter(Reading.id == reading_id).first()

    def get_latest(
        self,
        device_id: str,
        sensor_type: Optional[str] = None,
        limit: int = 100,
    ) -> List[Reading]:
        """
        Get latest readings

        Args:
            device_id: Device identifier
            sensor_type: Optional sensor type filter
            limit: Maximum number of results

        Returns:
            List of readings ordered by timestamp descending
        """
        query = self.db.query(Reading).filter(Reading.device_id == device_id)

        if sensor_type:
            query = query.filter(Reading.sensor_type == sensor_type)

        return query.order_by(desc(Reading.ts_epoch)).limit(limit).all()

    def get_by_time_range(
        self,
        device_id: str,
        start_ts: datetime,
        end_ts: datetime,
        sensor_type: Optional[str] = None,
    ) -> List[Reading]:
        """
        Get readings within time range

        Args:
            device_id: Device identifier
            start_ts: Start timestamp (inclusive)
            end_ts: End timestamp (inclusive)
            sensor_type: Optional sensor type filter

        Returns:
            List of readings ordered by timestamp
        """
        query = self.db.query(Reading).filter(
            and_(
                Reading.device_id == device_id,
                Reading.ts >= start_ts,
                Reading.ts <= end_ts,
            )
        )

        if sensor_type:
            query = query.filter(Reading.sensor_type == sensor_type)

        return query.order_by(Reading.ts_epoch).all()

    def get_pending_upload(self, limit: int = 100) -> List[Reading]:
        """
        Get readings pending upload to cloud

        Args:
            limit: Maximum number of readings

        Returns:
            List of pending readings
        """
        return (
            self.db.query(Reading)
            .filter(Reading.ingest_status == IngestStatus.PENDING)
            .order_by(Reading.ts_epoch)
            .limit(limit)
            .all()
        )

    def get_failed_upload(
        self,
        max_attempts: int = 10,
        backoff_seconds: int = 300,
        limit: int = 100,
    ) -> List[Reading]:
        """
        Get readings with failed uploads that are eligible for retry

        Args:
            max_attempts: Maximum retry attempts
            backoff_seconds: Minimum seconds since last attempt
            limit: Maximum number of readings

        Returns:
            List of failed readings eligible for retry
        """
        backoff_time = datetime.utcnow() - timedelta(seconds=backoff_seconds)

        return (
            self.db.query(Reading)
            .filter(
                and_(
                    Reading.ingest_status == IngestStatus.FAILED,
                    Reading.attempt_count < max_attempts,
                    or_(
                        Reading.last_attempt_at.is_(None),
                        Reading.last_attempt_at <= backoff_time,
                    ),
                )
            )
            .order_by(Reading.ts_epoch)
            .limit(limit)
            .all()
        )

    def mark_as_sent(self, reading_ids: List[str]) -> int:
        """
        Mark readings as successfully sent

        Args:
            reading_ids: List of reading IDs

        Returns:
            Number of readings updated
        """
        count = (
            self.db.query(Reading)
            .filter(Reading.id.in_(reading_ids))
            .update(
                {
                    Reading.ingest_status: IngestStatus.SENT,
                },
                synchronize_session=False,
            )
        )
        self.db.flush()
        return count

    def increment_attempt(self, reading_ids: List[str]) -> int:
        """
        Increment upload attempt counter

        Args:
            reading_ids: List of reading IDs

        Returns:
            Number of readings updated
        """
        # SQLAlchemy doesn't support increment in bulk update, so we do it per reading
        count = 0
        for reading_id in reading_ids:
            reading = self.get_by_id(reading_id)
            if reading:
                reading.attempt_count += 1
                reading.last_attempt_at = datetime.utcnow()
                reading.ingest_status = IngestStatus.FAILED
                count += 1
        self.db.flush()
        return count

    def get_stats(self, device_id: str) -> Dict[str, Any]:
        """
        Get reading statistics

        Args:
            device_id: Device identifier

        Returns:
            Dictionary with statistics
        """
        total = self.db.query(func.count(Reading.id)).filter(Reading.device_id == device_id).scalar()

        pending = (
            self.db.query(func.count(Reading.id))
            .filter(
                and_(
                    Reading.device_id == device_id,
                    Reading.ingest_status == IngestStatus.PENDING,
                )
            )
            .scalar()
        )

        sent = (
            self.db.query(func.count(Reading.id))
            .filter(
                and_(
                    Reading.device_id == device_id,
                    Reading.ingest_status == IngestStatus.SENT,
                )
            )
            .scalar()
        )

        failed = (
            self.db.query(func.count(Reading.id))
            .filter(
                and_(
                    Reading.device_id == device_id,
                    Reading.ingest_status == IngestStatus.FAILED,
                )
            )
            .scalar()
        )

        return {
            "total": total or 0,
            "pending": pending or 0,
            "sent": sent or 0,
            "failed": failed or 0,
        }


class GPSRepository:
    """Repository for GPS fixes"""

    def __init__(self, db: Session):
        self.db = db

    def create(self, fix: GPSFix) -> GPSFix:
        """Create a new GPS fix"""
        self.db.add(fix)
        self.db.flush()
        return fix

    def create_many(self, fixes: List[GPSFix]) -> List[GPSFix]:
        """Bulk create GPS fixes"""
        self.db.add_all(fixes)
        self.db.flush()
        return fixes

    def get_latest(self, device_id: str, with_valid_fix: bool = False) -> Optional[GPSFix]:
        """
        Get latest GPS fix

        Args:
            device_id: Device identifier
            with_valid_fix: Only return fixes with quality >= 1

        Returns:
            Latest GPS fix or None
        """
        query = self.db.query(GPSFix).filter(GPSFix.device_id == device_id)

        if with_valid_fix:
            query = query.filter(GPSFix.fix_quality >= 1)

        return query.order_by(desc(GPSFix.ts_epoch)).first()

    def get_track(
        self,
        device_id: str,
        start_ts: datetime,
        end_ts: datetime,
        min_fix_quality: int = 1,
    ) -> List[GPSFix]:
        """
        Get GPS track within time range

        Args:
            device_id: Device identifier
            start_ts: Start timestamp
            end_ts: End timestamp
            min_fix_quality: Minimum fix quality (default 1 = GPS fix)

        Returns:
            List of GPS fixes ordered by timestamp
        """
        return (
            self.db.query(GPSFix)
            .filter(
                and_(
                    GPSFix.device_id == device_id,
                    GPSFix.ts >= start_ts,
                    GPSFix.ts <= end_ts,
                    GPSFix.fix_quality >= min_fix_quality,
                )
            )
            .order_by(GPSFix.ts_epoch)
            .all()
        )

    def get_pending_upload(self, limit: int = 100) -> List[GPSFix]:
        """Get GPS fixes pending upload"""
        return (
            self.db.query(GPSFix)
            .filter(GPSFix.ingest_status == IngestStatus.PENDING)
            .order_by(GPSFix.ts_epoch)
            .limit(limit)
            .all()
        )

    def mark_as_sent(self, fix_ids: List[str]) -> int:
        """Mark GPS fixes as sent"""
        count = (
            self.db.query(GPSFix)
            .filter(GPSFix.id.in_(fix_ids))
            .update(
                {GPSFix.ingest_status: IngestStatus.SENT},
                synchronize_session=False,
            )
        )
        self.db.flush()
        return count


class DeviceStateRepository:
    """Repository for device state (singleton)"""

    def __init__(self, db: Session):
        self.db = db

    def get(self) -> Optional[DeviceState]:
        """Get device state (singleton)"""
        return self.db.query(DeviceState).filter(DeviceState.id == 1).first()

    def create_or_update(
        self,
        device_id: str,
        software_version: str,
        health_status: str = "healthy",
        health_details: Optional[Dict[str, Any]] = None,
        sensor_health: Optional[Dict[str, Any]] = None,
    ) -> DeviceState:
        """
        Create or update device state

        Args:
            device_id: Device identifier
            software_version: Software version string
            health_status: Overall health status
            health_details: Detailed health information
            sensor_health: Per-sensor health status

        Returns:
            Device state record
        """
        state = self.get()

        if state is None:
            # Create new state
            state = DeviceState(
                id=1,
                device_id=device_id,
                last_boot_at=datetime.utcnow(),
                software_version=software_version,
                last_seen_at=datetime.utcnow(),
                health_status=health_status,
                health_details=health_details,
                sensor_health=sensor_health,
            )
            self.db.add(state)
        else:
            # Update existing state
            state.last_seen_at = datetime.utcnow()
            state.health_status = health_status
            if health_details is not None:
                state.health_details = health_details
            if sensor_health is not None:
                state.sensor_health = sensor_health

        self.db.flush()
        return state

    def update_sensor_health(self, sensor_health: Dict[str, Any]) -> DeviceState:
        """
        Update sensor health status

        Args:
            sensor_health: Per-sensor health dictionary

        Returns:
            Updated device state
        """
        state = self.get()
        if state is None:
            raise ValueError("Device state not initialized")

        state.sensor_health = sensor_health
        state.last_seen_at = datetime.utcnow()
        self.db.flush()
        return state


class ConfigRepository:
    """Repository for configuration history"""

    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        config: Dict[str, Any],
        applied_by: str = "system",
        description: Optional[str] = None,
    ) -> ConfigHistory:
        """
        Create new configuration entry

        Args:
            config: Configuration dictionary
            applied_by: Who applied this config
            description: Optional description of changes

        Returns:
            Config history record
        """
        # Get next version number
        max_version = self.db.query(func.max(ConfigHistory.version)).scalar() or 0

        entry = ConfigHistory(
            version=max_version + 1,
            config=config,
            applied_by=applied_by,
            description=description,
        )
        self.db.add(entry)
        self.db.flush()
        return entry

    def get_latest(self) -> Optional[ConfigHistory]:
        """Get latest configuration"""
        return self.db.query(ConfigHistory).order_by(desc(ConfigHistory.version)).first()

    def get_by_version(self, version: int) -> Optional[ConfigHistory]:
        """Get configuration by version number"""
        return self.db.query(ConfigHistory).filter(ConfigHistory.version == version).first()

    def get_history(self, limit: int = 100) -> List[ConfigHistory]:
        """
        Get configuration history

        Args:
            limit: Maximum number of entries

        Returns:
            List of config history entries ordered by version descending
        """
        return self.db.query(ConfigHistory).order_by(desc(ConfigHistory.version)).limit(limit).all()
