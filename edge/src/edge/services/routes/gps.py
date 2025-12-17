"""GPS endpoints."""

import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from edge.services.api import get_db
from edge.db.models import GpsFix

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/gps/latest")
async def get_latest_gps(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Get latest GPS fix.

    Returns:
        Latest GPS fix data or empty dict if no fix available
    """
    fix = db.query(GpsFix).order_by(GpsFix.ts_epoch.desc()).first()

    if not fix:
        return {}

    return {
        "id": fix.id,
        "ts": fix.ts,
        "latitude": fix.latitude,
        "longitude": fix.longitude,
        "altitude": fix.altitude,
        "speed": fix.speed,
        "fix_quality": fix.fix_quality,
        "satellites": fix.satellites,
        "hdop": fix.hdop,
    }


@router.get("/gps/track")
async def get_gps_track(
    from_ts: Optional[str] = Query(None, description="Start timestamp (ISO 8601)"),
    to_ts: Optional[str] = Query(None, description="End timestamp (ISO 8601)"),
    limit: int = Query(1000, le=10000, description="Maximum number of points"),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    """Get GPS track (historical positions).

    Args:
        from_ts: Optional start timestamp
        to_ts: Optional end timestamp
        limit: Maximum results
        db: Database session

    Returns:
        List of GPS fixes
    """
    query = db.query(GpsFix)

    # Apply filters
    if from_ts:
        try:
            from_dt = datetime.fromisoformat(from_ts)
            query = query.filter(GpsFix.ts_epoch >= int(from_dt.timestamp()))
        except ValueError:
            pass

    if to_ts:
        try:
            to_dt = datetime.fromisoformat(to_ts)
            query = query.filter(GpsFix.ts_epoch <= int(to_dt.timestamp()))
        except ValueError:
            pass

    # Order and limit
    query = query.order_by(GpsFix.ts_epoch.asc()).limit(limit)

    results = query.all()

    return [
        {
            "ts": fix.ts,
            "latitude": fix.latitude,
            "longitude": fix.longitude,
            "altitude": fix.altitude,
            "speed": fix.speed,
        }
        for fix in results
    ]
