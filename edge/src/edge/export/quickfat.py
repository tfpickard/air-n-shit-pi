"""Export data to QuickFAT removable storage."""

import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Dict, Any, List

from sqlalchemy.orm import Session

from edge.db.models import Reading, GpsFix
from edge.export.formats import format_as_csv, format_as_jsonl

logger = logging.getLogger(__name__)


def export_to_quickfat(
    db: Session,
    device_id: str,
    mount_path: Path,
    from_ts: Optional[datetime] = None,
    to_ts: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Export data to QuickFAT removable storage.

    Creates an export directory with:
    - readings.csv
    - readings.jsonl
    - gps_track.jsonl
    - metadata.json
    - checksums.sha256

    Args:
        db: Database session
        device_id: Device identifier
        mount_path: Path to QuickFAT mount point
        from_ts: Optional start timestamp
        to_ts: Optional end timestamp

    Returns:
        Export summary dictionary

    Raises:
        ValueError: If mount_path doesn't exist
    """
    if not mount_path.exists():
        raise ValueError(f"Mount path {mount_path} does not exist")

    # Create export directory
    export_ts = datetime.now(timezone.utc)
    export_dir_name = f"export_{export_ts.strftime('%Y-%m-%d_%H%M%S')}"
    export_dir = mount_path / export_dir_name
    export_dir.mkdir(parents=True, exist_ok=True)

    logger.info(f"Exporting data to {export_dir}")

    # Query readings
    query = db.query(Reading).filter(Reading.device_id == device_id)

    if from_ts:
        query = query.filter(Reading.ts_epoch >= int(from_ts.timestamp()))
    if to_ts:
        query = query.filter(Reading.ts_epoch <= int(to_ts.timestamp()))

    readings = query.order_by(Reading.ts_epoch.asc()).all()

    # Convert readings to dict format
    readings_data = [
        {
            "id": r.id,
            "device_id": r.device_id,
            "ts": r.ts,
            "ts_epoch": r.ts_epoch,
            "sensor_type": r.sensor_type,
            "values": json.loads(r.values),
            "schema_version": r.schema_version,
        }
        for r in readings
    ]

    # Export readings as CSV
    csv_content = format_as_csv(readings_data)
    csv_path = export_dir / "readings.csv"
    csv_path.write_text(csv_content)

    # Export readings as JSONL
    jsonl_content = format_as_jsonl(readings_data)
    jsonl_path = export_dir / "readings.jsonl"
    jsonl_path.write_text(jsonl_content)

    # Query GPS fixes
    gps_query = db.query(GpsFix).filter(GpsFix.device_id == device_id)

    if from_ts:
        gps_query = gps_query.filter(GpsFix.ts_epoch >= int(from_ts.timestamp()))
    if to_ts:
        gps_query = gps_query.filter(GpsFix.ts_epoch <= int(to_ts.timestamp()))

    gps_fixes = gps_query.order_by(GpsFix.ts_epoch.asc()).all()

    # Convert GPS fixes to dict format
    gps_data = [
        {
            "id": fix.id,
            "device_id": fix.device_id,
            "ts": fix.ts,
            "ts_epoch": fix.ts_epoch,
            "latitude": fix.latitude,
            "longitude": fix.longitude,
            "altitude": fix.altitude,
            "speed": fix.speed,
            "fix_quality": fix.fix_quality,
            "satellites": fix.satellites,
            "hdop": fix.hdop,
        }
        for fix in gps_fixes
    ]

    # Export GPS track as JSONL
    gps_jsonl = format_as_jsonl(gps_data)
    gps_path = export_dir / "gps_track.jsonl"
    gps_path.write_text(gps_jsonl)

    # Create metadata
    metadata = {
        "device_id": device_id,
        "export_timestamp": export_ts.isoformat(),
        "from_timestamp": from_ts.isoformat() if from_ts else None,
        "to_timestamp": to_ts.isoformat() if to_ts else None,
        "readings_count": len(readings_data),
        "gps_fixes_count": len(gps_data),
        "files": {
            "readings_csv": "readings.csv",
            "readings_jsonl": "readings.jsonl",
            "gps_track": "gps_track.jsonl",
        },
    }

    metadata_path = export_dir / "metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2))

    # Generate checksums
    checksums = {}
    for file_path in [csv_path, jsonl_path, gps_path, metadata_path]:
        checksum = hashlib.sha256(file_path.read_bytes()).hexdigest()
        checksums[file_path.name] = checksum

    checksums_path = export_dir / "checksums.sha256"
    checksums_content = "\n".join(
        [f"{checksum}  {filename}" for filename, checksum in checksums.items()]
    )
    checksums_path.write_text(checksums_content)

    logger.info(
        f"Export complete: {len(readings_data)} readings, {len(gps_data)} GPS fixes"
    )

    return {
        "export_dir": str(export_dir),
        "readings_count": len(readings_data),
        "gps_fixes_count": len(gps_data),
        "files": list(checksums.keys()),
    }
