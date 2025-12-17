"""Cloud uploader service for store-and-forward synchronization."""

import asyncio
import json
import logging
import signal
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from sqlalchemy.orm import Session

from edge.config import load_config
from edge.crypto import load_private_key, sign_request
from edge.db.connection import SessionLocal
from edge.db.models import Reading
from edge.services.backoff import ExponentialBackoff, should_retry_http_status
from edge.services.queue import UploadQueue
from edge.utils.logging import setup_logging

logger = logging.getLogger(__name__)


class CloudUploader:
    """Service for uploading sensor readings to cloud."""

    def __init__(
        self,
        cloud_url: str,
        device_id: str,
        private_key_path: Path,
        batch_size: int = 100,
        max_attempts: int = 10,
        poll_interval: float = 10.0,
    ) -> None:
        """Initialize cloud uploader.

        Args:
            cloud_url: Cloud ingest endpoint URL
            device_id: Unique device identifier
            private_key_path: Path to device private key
            batch_size: Number of readings per batch
            max_attempts: Maximum retry attempts
            poll_interval: Seconds between queue polls
        """
        self.cloud_url = cloud_url
        self.device_id = device_id
        self.private_key = load_private_key(private_key_path)
        self.poll_interval = poll_interval

        self.queue = UploadQueue(
            batch_size=batch_size,
            max_attempts=max_attempts,
        )

        self.backoff = ExponentialBackoff(
            initial_delay=5.0,
            max_delay=300.0,
            multiplier=2.0,
            jitter_percent=20.0,
        )

        self.running = False
        self.client: Optional[httpx.AsyncClient] = None

    async def start(self) -> None:
        """Start the uploader service."""
        self.running = True

        # Create HTTP client
        self.client = httpx.AsyncClient(timeout=30.0)

        logger.info(
            "Cloud uploader started",
            extra={
                "cloud_url": self.cloud_url,
                "device_id": self.device_id,
                "batch_size": self.queue.batch_size,
            },
        )

        try:
            while self.running:
                await self._upload_cycle()
                await asyncio.sleep(self.poll_interval)
        except asyncio.CancelledError:
            logger.info("Cloud uploader cancelled")
        except Exception as e:
            logger.error(f"Cloud uploader error: {e}", exc_info=True)
        finally:
            if self.client:
                await self.client.aclose()
            logger.info("Cloud uploader stopped")

    async def stop(self) -> None:
        """Stop the uploader service."""
        self.running = False

    async def _upload_cycle(self) -> None:
        """Execute one upload cycle."""
        session: Session = SessionLocal()

        try:
            # Get queue stats
            stats = self.queue.get_queue_stats(session)

            if stats["pending_count"] == 0:
                logger.debug("Upload queue empty")
                return

            logger.info(
                "Upload cycle",
                extra={
                    "pending_count": stats["pending_count"],
                    "failed_count": stats["failed_count"],
                },
            )

            # Get pending batch (with backoff consideration)
            readings = self.queue.get_pending_batch(session, min_backoff_seconds=5.0)

            if not readings:
                logger.debug("No readings ready for upload (backoff)")
                return

            # Calculate backoff for retries
            max_attempts = max(r.attempt_count for r in readings)
            backoff_delay = self.backoff.calculate(max_attempts)

            logger.info(
                f"Uploading batch of {len(readings)} readings",
                extra={
                    "batch_size": len(readings),
                    "max_attempts": max_attempts,
                    "backoff_delay": backoff_delay,
                },
            )

            # Upload batch
            success = await self._upload_batch(readings)

            if success:
                # Mark as sent
                reading_ids = [r.id for r in readings]
                updated = self.queue.mark_sent(session, reading_ids)
                logger.info(f"Marked {updated} readings as sent")
            else:
                # Mark attempt as failed
                reading_ids = [r.id for r in readings]
                self.queue.mark_attempt_failed(session, reading_ids)
                logger.warning(f"Upload failed, marked {len(reading_ids)} for retry")

        finally:
            session.close()

    async def _upload_batch(self, readings: List[Reading]) -> bool:
        """Upload batch of readings to cloud.

        Args:
            readings: List of Reading objects to upload

        Returns:
            True if upload succeeded
        """
        # Serialize readings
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

        # Create request body
        body = {"readings": readings_data}

        # Sign request
        signed_request = sign_request(self.device_id, self.private_key, body)

        # Upload to cloud
        try:
            if not self.client:
                logger.error("HTTP client not initialized")
                return False

            response = await self.client.post(
                self.cloud_url,
                json=signed_request,
            )

            logger.info(
                "Upload response",
                extra={
                    "status_code": response.status_code,
                    "batch_size": len(readings),
                },
            )

            # Check if successful
            if response.status_code == 200:
                logger.info("Upload successful")
                return True

            # Check if we should retry
            if should_retry_http_status(response.status_code):
                logger.warning(
                    f"Upload failed with status {response.status_code}, will retry"
                )
                return False

            # Client error - don't retry
            logger.error(
                f"Upload failed with client error {response.status_code}, won't retry"
            )
            return False

        except httpx.RequestError as e:
            logger.error(f"Upload request error: {e}")
            return False
        except Exception as e:
            logger.error(f"Upload error: {e}", exc_info=True)
            return False


async def main() -> int:
    """Main entry point for uploader service."""
    setup_logging()

    # Load configuration
    config = load_config()

    # Get device ID
    device_id_path = Path(config.get("device_id_path", "/var/lib/edge-sensors/device_id"))
    if not device_id_path.exists():
        logger.error(f"Device ID not found at {device_id_path}")
        logger.error("Run provisioning script first: python scripts/provision.py")
        return 1

    device_id = device_id_path.read_text().strip()

    # Get private key path
    private_key_path = Path(
        config.get("private_key_path", "/var/lib/edge-sensors/device_key.pem")
    )
    if not private_key_path.exists():
        logger.error(f"Private key not found at {private_key_path}")
        logger.error("Run provisioning script first: python scripts/provision.py")
        return 1

    # Get cloud URL
    cloud_url = config.get("cloud_url", "https://your-app.vercel.app/api/ingest")

    # Create uploader
    uploader = CloudUploader(
        cloud_url=cloud_url,
        device_id=device_id,
        private_key_path=private_key_path,
        batch_size=config.get("upload_batch_size", 100),
        max_attempts=config.get("upload_max_attempts", 10),
        poll_interval=config.get("upload_poll_interval", 10.0),
    )

    # Setup signal handlers
    loop = asyncio.get_running_loop()

    def signal_handler() -> None:
        logger.info("Received shutdown signal")
        asyncio.create_task(uploader.stop())

    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, signal_handler)

    # Start uploader
    await uploader.start()

    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
