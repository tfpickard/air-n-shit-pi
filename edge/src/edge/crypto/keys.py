"""Ed25519 keypair generation and management."""

import os
import uuid
from pathlib import Path
from typing import Tuple

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)


def generate_device_id() -> str:
    """Generate a unique device identifier.

    Returns:
        UUID v4 string representation
    """
    return str(uuid.uuid4())


def generate_keypair() -> Tuple[Ed25519PrivateKey, Ed25519PublicKey]:
    """Generate an Ed25519 keypair.

    Returns:
        Tuple of (private_key, public_key)
    """
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key()
    return private_key, public_key


def save_keypair(
    private_key: Ed25519PrivateKey,
    public_key: Ed25519PublicKey,
    private_key_path: Path,
    public_key_path: Path,
) -> None:
    """Save keypair to disk with secure permissions.

    Args:
        private_key: Ed25519 private key
        public_key: Ed25519 public key
        private_key_path: Path to save private key (will be chmod 600)
        public_key_path: Path to save public key

    Raises:
        OSError: If file operations fail
    """
    # Ensure parent directories exist
    private_key_path.parent.mkdir(parents=True, exist_ok=True)
    public_key_path.parent.mkdir(parents=True, exist_ok=True)

    # Serialize and save private key
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    private_key_path.write_bytes(private_pem)

    # Set secure permissions (owner read/write only)
    os.chmod(private_key_path, 0o600)

    # Serialize and save public key
    public_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    public_key_path.write_bytes(public_pem)

    # Public key can be readable by all
    os.chmod(public_key_path, 0o644)


def load_private_key(key_path: Path) -> Ed25519PrivateKey:
    """Load Ed25519 private key from disk.

    Args:
        key_path: Path to private key file

    Returns:
        Ed25519PrivateKey instance

    Raises:
        FileNotFoundError: If key file doesn't exist
        ValueError: If key format is invalid
    """
    pem_data = key_path.read_bytes()
    private_key = serialization.load_pem_private_key(pem_data, password=None)

    if not isinstance(private_key, Ed25519PrivateKey):
        raise ValueError(f"Key at {key_path} is not an Ed25519 private key")

    return private_key


def load_public_key(key_path: Path) -> Ed25519PublicKey:
    """Load Ed25519 public key from disk.

    Args:
        key_path: Path to public key file

    Returns:
        Ed25519PublicKey instance

    Raises:
        FileNotFoundError: If key file doesn't exist
        ValueError: If key format is invalid
    """
    pem_data = key_path.read_bytes()
    public_key = serialization.load_pem_public_key(pem_data)

    if not isinstance(public_key, Ed25519PublicKey):
        raise ValueError(f"Key at {key_path} is not an Ed25519 public key")

    return public_key
