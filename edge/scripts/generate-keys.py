#!/usr/bin/env python3
"""Generate Ed25519 keypair for device authentication.

Usage:
    python generate-keys.py [--output-dir /path/to/keys]
"""

import argparse
import sys
from pathlib import Path

from edge.crypto import generate_keypair, save_keypair


def main() -> int:
    """Generate and save Ed25519 keypair."""
    parser = argparse.ArgumentParser(
        description="Generate Ed25519 keypair for device authentication"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("/var/lib/edge-sensors"),
        help="Directory to save keys (default: /var/lib/edge-sensors)",
    )
    parser.add_argument(
        "--private-key-name",
        type=str,
        default="device_key.pem",
        help="Private key filename (default: device_key.pem)",
    )
    parser.add_argument(
        "--public-key-name",
        type=str,
        default="device_key.pub",
        help="Public key filename (default: device_key.pub)",
    )

    args = parser.parse_args()

    output_dir: Path = args.output_dir
    private_key_path = output_dir / args.private_key_name
    public_key_path = output_dir / args.public_key_name

    # Check if keys already exist
    if private_key_path.exists():
        print(f"Error: Private key already exists at {private_key_path}")
        print("Remove existing keys first if you want to regenerate.")
        return 1

    print("Generating Ed25519 keypair...")
    private_key, public_key = generate_keypair()

    print(f"Saving keys to {output_dir}...")
    try:
        save_keypair(private_key, public_key, private_key_path, public_key_path)
    except OSError as e:
        print(f"Error saving keys: {e}")
        return 1

    print(f"✓ Private key saved to: {private_key_path} (mode 600)")
    print(f"✓ Public key saved to: {public_key_path} (mode 644)")
    print()
    print("IMPORTANT:")
    print("- Keep your private key secure and never share it")
    print("- Register your public key with the cloud service")
    print(f"- Public key content:\n")

    print(public_key_path.read_text())

    return 0


if __name__ == "__main__":
    sys.exit(main())
