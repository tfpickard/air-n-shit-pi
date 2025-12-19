"""Sensor readings endpoints."""

import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from edge.services.api import get_db
from edge.db.models import Reading

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/latest")
async def get_latest_readings(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Get latest readings for all sensors.

    Returns:
        Dictionary mapping sensor types to their latest readings
    """
    # Get most recent reading for each sensor type
    sensor_types = ["scd40", "sgp40", "presence"]
    latest = {}

    for sensor_type in sensor_types:
        reading = (
            db.query(Reading)
            .filter(Reading.sensor_type == sensor_type)
            .order_by(Reading.ts_epoch.desc())
            .first()
        )

        if reading:
            latest[sensor_type] = {
                "id": reading.id,
                "ts": reading.ts,
                "values": json.loads(reading.values),
            }

    return latest


@router.get("/readings")
async def get_readings(
    sensor_type: Optional[str] = Query(None, description="Filter by sensor type"),
    from_ts: Optional[str] = Query(None, description="Start timestamp (ISO 8601)"),
    to_ts: Optional[str] = Query(None, description="End timestamp (ISO 8601)"),
    limit: int = Query(1000, le=10000, description="Maximum number of results"),
    offset: int = Query(0, description="Offset for pagination"),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    """Query historical readings.

    Args:
        sensor_type: Optional sensor type filter
        from_ts: Optional start timestamp
        to_ts: Optional end timestamp
        limit: Maximum results (default 1000, max 10000)
        offset: Pagination offset
        db: Database session

    Returns:
        List of readings
    """
    query = db.query(Reading)

    # Apply filters
    if sensor_type:
        query = query.filter(Reading.sensor_type == sensor_type)

    if from_ts:
        try:
            from_dt = datetime.fromisoformat(from_ts)
            query = query.filter(Reading.ts_epoch >= int(from_dt.timestamp()))
        except ValueError:
            pass

    if to_ts:
        try:
            to_dt = datetime.fromisoformat(to_ts)
            query = query.filter(Reading.ts_epoch <= int(to_dt.timestamp()))
        except ValueError:
            pass

    # Order and paginate
    query = query.order_by(Reading.ts_epoch.desc()).limit(limit).offset(offset)

    results = query.all()

    return [
        {
            "id": r.id,
            "device_id": r.device_id,
            "ts": r.ts,
            "sensor_type": r.sensor_type,
            "values": json.loads(r.values),
            "schema_version": r.schema_version,
        }
        for r in results
    ]


@router.get("/trace/{reading_id}")
async def trace_reading(
    reading_id: str,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Trace a specific reading through the system.

    Args:
        reading_id: Reading ID to trace
        db: Database session

    Returns:
        Complete reading information with lifecycle metadata
    """
    reading = db.query(Reading).filter(Reading.id == reading_id).first()

    if not reading:
        return {"error": "Reading not found"}

    return {
        "id": reading.id,
        "device_id": reading.device_id,
        "ts": reading.ts,
        "ts_epoch": reading.ts_epoch,
        "sensor_type": reading.sensor_type,
        "values": json.loads(reading.values),
        "schema_version": reading.schema_version,
        "ingest_status": reading.ingest_status,
        "attempt_count": reading.attempt_count,
        "last_attempt_at": reading.last_attempt_at,
        "created_at": reading.created_at,
    }
