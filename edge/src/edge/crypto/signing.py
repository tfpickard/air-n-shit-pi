"""Request signing and verification for edge-to-cloud authentication."""

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Dict
from uuid import uuid4

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)


def sign_request(
    device_id: str,
    private_key: Ed25519PrivateKey,
    body: Dict[str, Any],
) -> Dict[str, Any]:
    """Sign a request with Ed25519 signature.

    Creates a signed request with timestamp, nonce, body hash, and signature.

    Args:
        device_id: Unique device identifier
        private_key: Ed25519 private key for signing
        body: Request body as dictionary

    Returns:
        Dictionary containing signed request fields:
        - device_id: Device identifier
        - timestamp: ISO 8601 UTC timestamp
        - nonce: Random UUID
        - body_hash: SHA256 hex digest of body
        - signature: Ed25519 signature (hex)
        - body: Original request body
    """
    # Generate timestamp and nonce
    timestamp = datetime.now(timezone.utc).isoformat()
    nonce = str(uuid4())

    # Compute body hash
    body_json = json.dumps(body, sort_keys=True, separators=(",", ":"))
    body_hash = hashlib.sha256(body_json.encode("utf-8")).hexdigest()

    # Create message to sign: device_id||timestamp||nonce||body_hash
    message = f"{device_id}||{timestamp}||{nonce}||{body_hash}"
    message_bytes = message.encode("utf-8")

    # Sign the message
    signature_bytes = private_key.sign(message_bytes)
    signature_hex = signature_bytes.hex()

    return {
        "device_id": device_id,
        "timestamp": timestamp,
        "nonce": nonce,
        "body_hash": body_hash,
        "signature": signature_hex,
        "body": body,
    }


def verify_signature(
    signed_request: Dict[str, Any],
    public_key: Ed25519PublicKey,
    timestamp_window_seconds: int = 300,
) -> bool:
    """Verify a signed request.

    Validates:
    1. Signature is valid for the message
    2. Timestamp is within acceptable window
    3. Body hash matches the body

    Args:
        signed_request: Dictionary from sign_request()
        public_key: Ed25519 public key for verification
        timestamp_window_seconds: Max age of request in seconds (default 300 = 5 min)

    Returns:
        True if signature is valid and timestamp is within window

    Raises:
        ValueError: If request format is invalid or timestamp is out of window
        InvalidSignature: If signature verification fails
    """
    # Extract fields
    device_id = signed_request.get("device_id")
    timestamp_str = signed_request.get("timestamp")
    nonce = signed_request.get("nonce")
    body_hash = signed_request.get("body_hash")
    signature_hex = signed_request.get("signature")
    body = signed_request.get("body")

    # Validate required fields
    if not all([device_id, timestamp_str, nonce, body_hash, signature_hex, body]):
        raise ValueError("Missing required fields in signed request")

    # Verify timestamp is within window
    try:
        timestamp = datetime.fromisoformat(timestamp_str)
    except ValueError as e:
        raise ValueError(f"Invalid timestamp format: {timestamp_str}") from e

    now = datetime.now(timezone.utc)
    age_seconds = abs((now - timestamp).total_seconds())

    if age_seconds > timestamp_window_seconds:
        raise ValueError(
            f"Timestamp out of window: {age_seconds}s > {timestamp_window_seconds}s"
        )

    # Verify body hash
    body_json = json.dumps(body, sort_keys=True, separators=(",", ":"))
    computed_hash = hashlib.sha256(body_json.encode("utf-8")).hexdigest()

    if computed_hash != body_hash:
        raise ValueError("Body hash mismatch")

    # Reconstruct message and verify signature
    message = f"{device_id}||{timestamp_str}||{nonce}||{body_hash}"
    message_bytes = message.encode("utf-8")
    signature_bytes = bytes.fromhex(signature_hex)

    # This raises InvalidSignature if verification fails
    public_key.verify(signature_bytes, message_bytes)

    return True
