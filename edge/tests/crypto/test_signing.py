"""Tests for request signing and verification."""

from datetime import datetime, timedelta, timezone

import pytest
from cryptography.exceptions import InvalidSignature

from edge.crypto.keys import generate_keypair
from edge.crypto.signing import sign_request, verify_signature


def test_sign_request() -> None:
    """Test request signing."""
    device_id = "test-device-123"
    private_key, _ = generate_keypair()
    body = {"sensor": "scd40", "co2_ppm": 420}

    signed = sign_request(device_id, private_key, body)

    # Verify structure
    assert signed["device_id"] == device_id
    assert "timestamp" in signed
    assert "nonce" in signed
    assert "body_hash" in signed
    assert "signature" in signed
    assert signed["body"] == body

    # Verify timestamp format
    datetime.fromisoformat(signed["timestamp"])

    # Verify signature is hex string
    assert isinstance(signed["signature"], str)
    bytes.fromhex(signed["signature"])


def test_verify_signature_valid() -> None:
    """Test signature verification with valid signature."""
    device_id = "test-device-123"
    private_key, public_key = generate_keypair()
    body = {"sensor": "scd40", "co2_ppm": 420}

    signed = sign_request(device_id, private_key, body)

    # Verification should succeed
    assert verify_signature(signed, public_key) is True


def test_verify_signature_wrong_key() -> None:
    """Test signature verification with wrong public key."""
    device_id = "test-device-123"
    private_key, _ = generate_keypair()
    _, wrong_public_key = generate_keypair()
    body = {"sensor": "scd40", "co2_ppm": 420}

    signed = sign_request(device_id, private_key, body)

    # Verification should fail
    with pytest.raises(InvalidSignature):
        verify_signature(signed, wrong_public_key)


def test_verify_signature_tampered_body() -> None:
    """Test signature verification with tampered body."""
    device_id = "test-device-123"
    private_key, public_key = generate_keypair()
    body = {"sensor": "scd40", "co2_ppm": 420}

    signed = sign_request(device_id, private_key, body)

    # Tamper with body
    signed["body"]["co2_ppm"] = 999

    # Verification should fail (body hash mismatch)
    with pytest.raises(ValueError, match="Body hash mismatch"):
        verify_signature(signed, public_key)


def test_verify_signature_tampered_timestamp() -> None:
    """Test signature verification with tampered timestamp."""
    device_id = "test-device-123"
    private_key, public_key = generate_keypair()
    body = {"sensor": "scd40", "co2_ppm": 420}

    signed = sign_request(device_id, private_key, body)

    # Tamper with timestamp
    signed["timestamp"] = datetime.now(timezone.utc).isoformat()

    # Verification should fail (signature mismatch)
    with pytest.raises(InvalidSignature):
        verify_signature(signed, public_key)


def test_verify_signature_expired() -> None:
    """Test signature verification with expired timestamp."""
    device_id = "test-device-123"
    private_key, public_key = generate_keypair()
    body = {"sensor": "scd40", "co2_ppm": 420}

    signed = sign_request(device_id, private_key, body)

    # Set timestamp to 10 minutes ago
    old_timestamp = datetime.now(timezone.utc) - timedelta(minutes=10)
    signed["timestamp"] = old_timestamp.isoformat()

    # Recompute signature for old timestamp
    message = f"{signed['device_id']}||{signed['timestamp']}||{signed['nonce']}||{signed['body_hash']}"
    signed["signature"] = private_key.sign(message.encode("utf-8")).hex()

    # Verification should fail (timestamp out of window)
    with pytest.raises(ValueError, match="Timestamp out of window"):
        verify_signature(signed, public_key, timestamp_window_seconds=300)


def test_verify_signature_custom_window() -> None:
    """Test signature verification with custom timestamp window."""
    device_id = "test-device-123"
    private_key, public_key = generate_keypair()
    body = {"sensor": "scd40", "co2_ppm": 420}

    signed = sign_request(device_id, private_key, body)

    # Set timestamp to 2 minutes ago
    old_timestamp = datetime.now(timezone.utc) - timedelta(minutes=2)
    signed["timestamp"] = old_timestamp.isoformat()

    # Recompute signature for old timestamp
    message = f"{signed['device_id']}||{signed['timestamp']}||{signed['nonce']}||{signed['body_hash']}"
    signed["signature"] = private_key.sign(message.encode("utf-8")).hex()

    # Should fail with 1 minute window
    with pytest.raises(ValueError, match="Timestamp out of window"):
        verify_signature(signed, public_key, timestamp_window_seconds=60)

    # Should succeed with 3 minute window
    assert verify_signature(signed, public_key, timestamp_window_seconds=180) is True


def test_verify_signature_missing_fields() -> None:
    """Test signature verification with missing required fields."""
    private_key, public_key = generate_keypair()

    incomplete_request = {
        "device_id": "test-device",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        # Missing other fields
    }

    with pytest.raises(ValueError, match="Missing required fields"):
        verify_signature(incomplete_request, public_key)


def test_verify_signature_invalid_timestamp_format() -> None:
    """Test signature verification with invalid timestamp format."""
    device_id = "test-device-123"
    private_key, public_key = generate_keypair()
    body = {"sensor": "scd40", "co2_ppm": 420}

    signed = sign_request(device_id, private_key, body)
    signed["timestamp"] = "not a valid timestamp"

    with pytest.raises(ValueError, match="Invalid timestamp format"):
        verify_signature(signed, public_key)


def test_sign_request_deterministic_body_hash() -> None:
    """Test that body hash is deterministic (order-independent)."""
    device_id = "test-device-123"
    private_key, _ = generate_keypair()

    # Same data, different order
    body1 = {"a": 1, "b": 2, "c": 3}
    body2 = {"c": 3, "b": 2, "a": 1}

    signed1 = sign_request(device_id, private_key, body1)
    signed2 = sign_request(device_id, private_key, body2)

    # Body hashes should be identical (JSON is sorted)
    assert signed1["body_hash"] == signed2["body_hash"]
