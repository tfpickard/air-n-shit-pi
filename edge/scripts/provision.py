#!/usr/bin/env python3
"""Provision edge device with unique ID and keypair.

This script performs initial device setup:
1. Generates unique device ID
2. Generates Ed25519 keypair
3. Saves device ID and keys to disk
4. Outputs public key for cloud registration

Usage:
    python provision.py [--data-dir /path/to/data]
"""

import argparse
import sys
from pathlib import Path

from edge.crypto import (
    generate_device_id,
    generate_keypair,
    save_keypair,
)


def main() -> int:
    """Provision device with ID and keypair."""
    parser = argparse.ArgumentParser(
        description="Provision edge device with ID and cryptographic keys"
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("/var/lib/edge-sensors"),
        help="Data directory (default: /var/lib/edge-sensors)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-provisioning (overwrites existing device ID and keys)",
    )

    args = parser.parse_args()

    data_dir: Path = args.data_dir
    device_id_path = data_dir / "device_id"
    private_key_path = data_dir / "device_key.pem"
    public_key_path = data_dir / "device_key.pub"

    # Check if already provisioned
    if device_id_path.exists() and not args.force:
        print(f"Device already provisioned with ID: {device_id_path.read_text().strip()}")
        print(f"Public key location: {public_key_path}")
        print()
        print("Use --force to re-provision (WARNING: This will generate a new device ID and keys)")
        return 1

    if args.force:
        print("WARNING: Re-provisioning device. Old device ID and keys will be replaced.")

    # Generate device ID
    print("Generating device ID...")
    device_id = generate_device_id()

    # Generate keypair
    print("Generating Ed25519 keypair...")
    private_key, public_key = generate_keypair()

    # Create data directory if it doesn't exist
    data_dir.mkdir(parents=True, exist_ok=True)

    # Save device ID
    print(f"Saving device ID to {device_id_path}...")
    device_id_path.write_text(device_id)

    # Save keypair
    print(f"Saving keys to {data_dir}...")
    try:
        save_keypair(private_key, public_key, private_key_path, public_key_path)
    except OSError as e:
        print(f"Error saving keys: {e}")
        return 1

    print()
    print("=" * 70)
    print("✓ Device provisioned successfully!")
    print("=" * 70)
    print()
    print(f"Device ID: {device_id}")
    print(f"Private key: {private_key_path} (mode 600)")
    print(f"Public key: {public_key_path} (mode 644)")
    print()
    print("NEXT STEPS:")
    print("1. Register this device with your cloud service")
    print("2. Provide the following information to the cloud:")
    print()
    print(f"   Device ID: {device_id}")
    print()
    print("   Public Key:")
    print("   " + "-" * 66)

    for line in public_key_path.read_text().strip().split("\n"):
        print(f"   {line}")

    print("   " + "-" * 66)
    print()
    print("3. Configure edge services with this device ID")
    print("4. Start edge services (edge-sensors, edge-api, edge-uploader)")
    print()

    return 0


if __name__ == "__main__":
    sys.exit(main())
