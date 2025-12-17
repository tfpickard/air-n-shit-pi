"""Tests for key generation and management."""

import os
import uuid
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from edge.crypto.keys import (
    generate_device_id,
    generate_keypair,
    load_private_key,
    load_public_key,
    save_keypair,
)


def test_generate_device_id() -> None:
    """Test device ID generation."""
    device_id = generate_device_id()

    # Should be a valid UUID
    assert uuid.UUID(device_id)

    # Should be unique
    device_id2 = generate_device_id()
    assert device_id != device_id2


def test_generate_keypair() -> None:
    """Test Ed25519 keypair generation."""
    private_key, public_key = generate_keypair()

    assert isinstance(private_key, Ed25519PrivateKey)
    assert isinstance(public_key, Ed25519PublicKey)

    # Keys should be unique
    private_key2, public_key2 = generate_keypair()
    assert private_key != private_key2
    assert public_key != public_key2


def test_save_and_load_keypair(tmp_path: Path) -> None:
    """Test saving and loading keypair."""
    private_key, public_key = generate_keypair()

    private_key_path = tmp_path / "device_key.pem"
    public_key_path = tmp_path / "device_key.pub"

    # Save keypair
    save_keypair(private_key, public_key, private_key_path, public_key_path)

    # Verify files exist
    assert private_key_path.exists()
    assert public_key_path.exists()

    # Verify permissions
    assert oct(os.stat(private_key_path).st_mode)[-3:] == "600"
    assert oct(os.stat(public_key_path).st_mode)[-3:] == "644"

    # Load keys
    loaded_private = load_private_key(private_key_path)
    loaded_public = load_public_key(public_key_path)

    assert isinstance(loaded_private, Ed25519PrivateKey)
    assert isinstance(loaded_public, Ed25519PublicKey)

    # Verify keys work (sign and verify)
    message = b"test message"
    signature = loaded_private.sign(message)
    loaded_public.verify(signature, message)  # Should not raise


def test_load_private_key_not_found() -> None:
    """Test loading private key that doesn't exist."""
    with pytest.raises(FileNotFoundError):
        load_private_key(Path("/nonexistent/key.pem"))


def test_load_public_key_not_found() -> None:
    """Test loading public key that doesn't exist."""
    with pytest.raises(FileNotFoundError):
        load_public_key(Path("/nonexistent/key.pub"))


def test_load_invalid_private_key(tmp_path: Path) -> None:
    """Test loading invalid private key."""
    invalid_key_path = tmp_path / "invalid.pem"
    invalid_key_path.write_text("not a valid key")

    with pytest.raises(ValueError):
        load_private_key(invalid_key_path)


def test_load_invalid_public_key(tmp_path: Path) -> None:
    """Test loading invalid public key."""
    invalid_key_path = tmp_path / "invalid.pub"
    invalid_key_path.write_text("not a valid key")

    with pytest.raises(ValueError):
        load_public_key(invalid_key_path)


def test_save_keypair_creates_directories(tmp_path: Path) -> None:
    """Test that save_keypair creates parent directories."""
    private_key, public_key = generate_keypair()

    nested_dir = tmp_path / "nested" / "dir"
    private_key_path = nested_dir / "device_key.pem"
    public_key_path = nested_dir / "device_key.pub"

    save_keypair(private_key, public_key, private_key_path, public_key_path)

    assert nested_dir.exists()
    assert private_key_path.exists()
    assert public_key_path.exists()
