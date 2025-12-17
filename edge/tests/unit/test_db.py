"""
Unit tests for database layer
"""

import pytest
from datetime import datetime, timezone
from uuid import uuid4

from edge.db import (
    Reading,
    GPSFix,
    DeviceState,
    ConfigHistory,
    IngestStatus,
    ReadingRepository,
    GPSRepository,
    DeviceStateRepository,
    ConfigRepository,
    init_db,
    create_tables,
    get_db,
)


@pytest.fixture
def test_db():
    """Create in-memory test database"""
    engine = init_db(":memory:", echo=False)
    create_tables(engine)
    return engine


@pytest.fixture
def db_session(test_db):
    """Get database session"""
    with get_db() as db:
        yield db


def test_reading_create(db_session):
    """Test creating a reading"""
    repo = ReadingRepository(db_session)

    reading = Reading(
        id=str(uuid4()),
        device_id=str(uuid4()),
        ts=datetime.now(timezone.utc),
        ts_epoch=int(datetime.now().timestamp()),
        sensor_type="scd40",
        values={"co2_ppm": 450, "temperature_c": 22.5},
        schema_version="1.0.0",
    )

    created = repo.create(reading)
    assert created.id == reading.id
    assert created.ingest_status == IngestStatus.PENDING
    assert created.attempt_count == 0


def test_reading_get_latest(db_session):
    """Test getting latest readings"""
    repo = ReadingRepository(db_session)
    device_id = str(uuid4())

    # Create multiple readings
    for i in range(5):
        reading = Reading(
            id=str(uuid4()),
            device_id=device_id,
            ts=datetime.now(timezone.utc),
            ts_epoch=int(datetime.now().timestamp()) + i,
            sensor_type="scd40",
            values={"co2_ppm": 400 + i * 10},
            schema_version="1.0.0",
        )
        repo.create(reading)

    db_session.commit()

    # Get latest 3
    latest = repo.get_latest(device_id, limit=3)
    assert len(latest) == 3
    # Should be ordered by timestamp descending
    assert latest[0].ts_epoch > latest[1].ts_epoch


def test_reading_pending_upload(db_session):
    """Test getting pending uploads"""
    repo = ReadingRepository(db_session)
    device_id = str(uuid4())

    # Create readings with different statuses
    for i, status in enumerate([IngestStatus.PENDING, IngestStatus.SENT, IngestStatus.PENDING]):
        reading = Reading(
            id=str(uuid4()),
            device_id=device_id,
            ts=datetime.now(timezone.utc),
            ts_epoch=int(datetime.now().timestamp()) + i,
            sensor_type="scd40",
            values={"co2_ppm": 400},
            ingest_status=status,
            schema_version="1.0.0",
        )
        repo.create(reading)

    db_session.commit()

    # Get pending
    pending = repo.get_pending_upload()
    assert len(pending) == 2
    assert all(r.ingest_status == IngestStatus.PENDING for r in pending)


def test_reading_mark_as_sent(db_session):
    """Test marking readings as sent"""
    repo = ReadingRepository(db_session)
    device_id = str(uuid4())

    # Create pending readings
    reading_ids = []
    for i in range(3):
        reading = Reading(
            id=str(uuid4()),
            device_id=device_id,
            ts=datetime.now(timezone.utc),
            ts_epoch=int(datetime.now().timestamp()) + i,
            sensor_type="scd40",
            values={"co2_ppm": 400},
            schema_version="1.0.0",
        )
        repo.create(reading)
        reading_ids.append(reading.id)

    db_session.commit()

    # Mark as sent
    count = repo.mark_as_sent(reading_ids)
    db_session.commit()

    assert count == 3

    # Verify status changed
    for reading_id in reading_ids:
        reading = repo.get_by_id(reading_id)
        assert reading.ingest_status == IngestStatus.SENT


def test_reading_stats(db_session):
    """Test reading statistics"""
    repo = ReadingRepository(db_session)
    device_id = str(uuid4())

    # Create readings with different statuses
    statuses = [
        IngestStatus.PENDING,
        IngestStatus.PENDING,
        IngestStatus.SENT,
        IngestStatus.FAILED,
    ]
    for i, status in enumerate(statuses):
        reading = Reading(
            id=str(uuid4()),
            device_id=device_id,
            ts=datetime.now(timezone.utc),
            ts_epoch=int(datetime.now().timestamp()) + i,
            sensor_type="scd40",
            values={"co2_ppm": 400},
            ingest_status=status,
            schema_version="1.0.0",
        )
        repo.create(reading)

    db_session.commit()

    stats = repo.get_stats(device_id)
    assert stats["total"] == 4
    assert stats["pending"] == 2
    assert stats["sent"] == 1
    assert stats["failed"] == 1


def test_gps_fix_create(db_session):
    """Test creating a GPS fix"""
    repo = GPSRepository(db_session)

    fix = GPSFix(
        id=str(uuid4()),
        device_id=str(uuid4()),
        ts=datetime.now(timezone.utc),
        ts_epoch=int(datetime.now().timestamp()),
        latitude=37.7749,
        longitude=-122.4194,
        altitude=10.5,
        fix_quality=1,
        satellites=8,
        schema_version="1.0.0",
    )

    created = repo.create(fix)
    assert created.id == fix.id
    assert created.latitude == 37.7749


def test_gps_get_latest(db_session):
    """Test getting latest GPS fix"""
    repo = GPSRepository(db_session)
    device_id = str(uuid4())

    # Create multiple fixes
    for i in range(3):
        fix = GPSFix(
            id=str(uuid4()),
            device_id=device_id,
            ts=datetime.now(timezone.utc),
            ts_epoch=int(datetime.now().timestamp()) + i,
            latitude=37.7749 + i * 0.001,
            longitude=-122.4194,
            fix_quality=1,
            schema_version="1.0.0",
        )
        repo.create(fix)

    db_session.commit()

    latest = repo.get_latest(device_id, with_valid_fix=True)
    assert latest is not None
    assert latest.fix_quality >= 1


def test_device_state_singleton(db_session):
    """Test device state singleton pattern"""
    repo = DeviceStateRepository(db_session)
    device_id = str(uuid4())

    # Create state
    state = repo.create_or_update(
        device_id=device_id,
        software_version="1.0.0",
        health_status="healthy",
    )
    db_session.commit()

    assert state.id == 1
    assert state.device_id == device_id

    # Update state (should update same row)
    updated_state = repo.create_or_update(
        device_id=device_id,
        software_version="1.0.1",
        health_status="degraded",
    )
    db_session.commit()

    assert updated_state.id == 1  # Still same row
    assert updated_state.software_version == "1.0.1"
    assert updated_state.health_status == "degraded"

    # Verify only one row exists
    count = db_session.query(DeviceState).count()
    assert count == 1


def test_config_history(db_session):
    """Test configuration history"""
    repo = ConfigRepository(db_session)

    # Create first config
    config1 = repo.create(
        config={"sensor_interval": 5},
        applied_by="system",
        description="Initial config",
    )
    db_session.commit()

    assert config1.version == 1

    # Create second config
    config2 = repo.create(
        config={"sensor_interval": 10},
        applied_by="api",
        description="Updated interval",
    )
    db_session.commit()

    assert config2.version == 2

    # Get latest
    latest = repo.get_latest()
    assert latest.version == 2
    assert latest.config["sensor_interval"] == 10

    # Get by version
    first = repo.get_by_version(1)
    assert first.version == 1
    assert first.config["sensor_interval"] == 5


def test_reading_increment_attempt(db_session):
    """Test incrementing upload attempts"""
    repo = ReadingRepository(db_session)
    device_id = str(uuid4())

    reading = Reading(
        id=str(uuid4()),
        device_id=device_id,
        ts=datetime.now(timezone.utc),
        ts_epoch=int(datetime.now().timestamp()),
        sensor_type="scd40",
        values={"co2_ppm": 400},
        schema_version="1.0.0",
    )
    repo.create(reading)
    db_session.commit()

    # Increment attempt
    count = repo.increment_attempt([reading.id])
    db_session.commit()

    assert count == 1

    # Verify attempt count increased
    updated = repo.get_by_id(reading.id)
    assert updated.attempt_count == 1
    assert updated.ingest_status == IngestStatus.FAILED
    assert updated.last_attempt_at is not None
