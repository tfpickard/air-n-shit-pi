"""
Custom validators and validation utilities
"""

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List
from uuid import UUID


def validate_timestamp_window(
    timestamp: datetime, window_minutes: int = 5
) -> bool:
    """
    Validate that timestamp is within allowed window (for replay protection)

    Args:
        timestamp: Timestamp to validate
        window_minutes: Allowed time window in minutes (default 5)

    Returns:
        True if timestamp is within window
    """
    now = datetime.now(timezone.utc)
    # Ensure timestamp is timezone-aware
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)

    delta = abs((now - timestamp).total_seconds())
    max_delta = window_minutes * 60

    return delta <= max_delta


def compute_body_hash(body: List[Dict[str, Any]]) -> str:
    """
    Compute SHA-256 hash of request body (for signature verification)

    Args:
        body: List of readings or other data to hash

    Returns:
        Hex-encoded SHA-256 hash
    """
    # Sort keys for consistent hashing
    body_json = json.dumps(body, sort_keys=True, default=str)
    body_bytes = body_json.encode("utf-8")
    return hashlib.sha256(body_bytes).hexdigest()


def validate_uuid_format(value: str) -> bool:
    """
    Validate UUID format

    Args:
        value: String to validate

    Returns:
        True if valid UUID
    """
    try:
        UUID(value)
        return True
    except (ValueError, AttributeError):
        return False


def validate_signature_format(signature: str) -> bool:
    """
    Validate Ed25519 signature format (128 hex characters)

    Args:
        signature: Signature string to validate

    Returns:
        True if valid format
    """
    if not isinstance(signature, str):
        return False
    if len(signature) != 128:
        return False
    try:
        int(signature, 16)
        return True
    except ValueError:
        return False
