"""Data formatting for export (CSV, JSONL)."""

import csv
import json
from io import StringIO
from typing import List, Dict, Any


def format_as_csv(readings: List[Dict[str, Any]]) -> str:
    """Format readings as CSV.

    Args:
        readings: List of reading dictionaries

    Returns:
        CSV string
    """
    if not readings:
        return ""

    output = StringIO()

    # Determine all possible fields
    fields = ["id", "device_id", "ts", "ts_epoch", "sensor_type", "schema_version"]

    # Add value fields from first reading
    if readings and "values" in readings[0]:
        value_keys = readings[0]["values"].keys()
        fields.extend([f"value_{k}" for k in value_keys])

    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()

    for reading in readings:
        row = {
            "id": reading.get("id", ""),
            "device_id": reading.get("device_id", ""),
            "ts": reading.get("ts", ""),
            "ts_epoch": reading.get("ts_epoch", ""),
            "sensor_type": reading.get("sensor_type", ""),
            "schema_version": reading.get("schema_version", ""),
        }

        # Flatten values
        if "values" in reading:
            for k, v in reading["values"].items():
                row[f"value_{k}"] = v

        writer.writerow(row)

    return output.getvalue()


def format_as_jsonl(readings: List[Dict[str, Any]]) -> str:
    """Format readings as JSONL (JSON Lines).

    Args:
        readings: List of reading dictionaries

    Returns:
        JSONL string (one JSON object per line)
    """
    lines = []
    for reading in readings:
        lines.append(json.dumps(reading, sort_keys=True))
    return "\n".join(lines)
