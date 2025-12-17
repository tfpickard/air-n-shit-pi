#!/usr/bin/env python3
"""Export sensor data to QuickFAT removable storage.

Usage:
    python export-to-quickfat.py --mount-path /media/quickfat [--from TIMESTAMP] [--to TIMESTAMP]
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path

from edge.config import load_config
from edge.db.connection import SessionLocal
from edge.export import export_to_quickfat


def main() -> int:
    """Export data to QuickFAT."""
    parser = argparse.ArgumentParser(
        description="Export sensor data to QuickFAT removable storage"
    )
    parser.add_argument(
        "--mount-path",
        type=Path,
        required=True,
        help="Path to QuickFAT mount point",
    )
    parser.add_argument(
        "--from",
        dest="from_ts",
        type=str,
        help="Start timestamp (ISO 8601)",
    )
    parser.add_argument(
        "--to",
        dest="to_ts",
        type=str,
        help="End timestamp (ISO 8601)",
    )
    parser.add_argument(
        "--device-id-path",
        type=Path,
        default=Path("/var/lib/edge-sensors/device_id"),
        help="Path to device ID file",
    )

    args = parser.parse_args()

    # Get device ID
    if not args.device_id_path.exists():
        print(f"Error: Device ID not found at {args.device_id_path}")
        return 1

    device_id = args.device_id_path.read_text().strip()

    # Parse timestamps
    from_ts = None
    to_ts = None

    if args.from_ts:
        try:
            from_ts = datetime.fromisoformat(args.from_ts)
        except ValueError:
            print(f"Error: Invalid from timestamp: {args.from_ts}")
            return 1

    if args.to_ts:
        try:
            to_ts = datetime.fromisoformat(args.to_ts)
        except ValueError:
            print(f"Error: Invalid to timestamp: {args.to_ts}")
            return 1

    # Export data
    db = SessionLocal()
    try:
        result = export_to_quickfat(
            db=db,
            device_id=device_id,
            mount_path=args.mount_path,
            from_ts=from_ts,
            to_ts=to_ts,
        )

        print("Export successful!")
        print(f"  Directory: {result['export_dir']}")
        print(f"  Readings: {result['readings_count']}")
        print(f"  GPS fixes: {result['gps_fixes_count']}")
        print(f"  Files: {', '.join(result['files'])}")

        return 0

    except Exception as e:
        print(f"Export failed: {e}")
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
