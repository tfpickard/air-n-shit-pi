"""Upload queue management for cloud synchronization."""

from datetime import datetime, timedelta, timezone
from typing import List, Optional

from sqlalchemy import and_, or_, update
from sqlalchemy.orm import Session

from edge.db.models import Reading


class UploadQueue:
    """Manages upload queue backed by database.

    Handles fetching pending readings, updating status, and implementing
    retry logic with exponential backoff.
    """

    def __init__(
        self,
        batch_size: int = 100,
        max_attempts: int = 10,
    ) -> None:
        """Initialize upload queue.

        Args:
            batch_size: Number of readings to batch per upload
            max_attempts: Maximum retry attempts before marking as failed
        """
        self.batch_size = batch_size
        self.max_attempts = max_attempts

    def get_pending_batch(
        self,
        session: Session,
        min_backoff_seconds: float = 0.0,
    ) -> List[Reading]:
        """Get batch of readings pending upload.

        Fetches readings that are either:
        - Status 'pending' (never attempted)
        - Status 'failed' with backoff period elapsed

        Args:
            session: Database session
            min_backoff_seconds: Minimum seconds since last attempt (for backoff)

        Returns:
            List of Reading objects to upload
        """
        now = datetime.now(timezone.utc)
        backoff_threshold = now - timedelta(seconds=min_backoff_seconds)

        # Query for pending or failed-with-backoff readings
        query = (
            session.query(Reading)
            .filter(
                and_(
                    or_(
                        Reading.ingest_status == "pending",
                        and_(
                            Reading.ingest_status == "failed",
                            Reading.attempt_count < self.max_attempts,
                            or_(
                                Reading.last_attempt_at.is_(None),
                                Reading.last_attempt_at <= backoff_threshold,
                            ),
                        ),
                    )
                )
            )
            .order_by(Reading.ts_epoch.asc())
            .limit(self.batch_size)
        )

        return list(query.all())

    def mark_sent(
        self,
        session: Session,
        reading_ids: List[str],
    ) -> int:
        """Mark readings as successfully sent.

        Args:
            session: Database session
            reading_ids: List of reading IDs that were successfully uploaded

        Returns:
            Number of readings updated
        """
        result = session.execute(
            update(Reading)
            .where(Reading.id.in_(reading_ids))
            .values(ingest_status="sent")
        )
        session.commit()
        return result.rowcount

    def mark_attempt_failed(
        self,
        session: Session,
        reading_ids: List[str],
    ) -> int:
        """Mark upload attempt as failed (increment attempt count).

        Args:
            session: Database session
            reading_ids: List of reading IDs for which upload failed

        Returns:
            Number of readings updated
        """
        now = datetime.now(timezone.utc)

        # Increment attempt count
        stmt = (
            update(Reading)
            .where(Reading.id.in_(reading_ids))
            .values(
                attempt_count=Reading.attempt_count + 1,
                last_attempt_at=now,
            )
        )

        session.execute(stmt)

        # Mark as 'failed' if max attempts reached
        stmt_failed = (
            update(Reading)
            .where(
                and_(
                    Reading.id.in_(reading_ids),
                    Reading.attempt_count >= self.max_attempts,
                )
            )
            .values(ingest_status="failed")
        )

        session.execute(stmt_failed)
        session.commit()

        return len(reading_ids)

    def get_queue_stats(self, session: Session) -> dict:
        """Get upload queue statistics.

        Args:
            session: Database session

        Returns:
            Dictionary with queue statistics:
            - pending_count: Number of readings never attempted
            - retrying_count: Number of readings retrying with backoff
            - failed_count: Number of permanently failed readings
            - oldest_pending_ts: Timestamp of oldest pending reading
        """
        pending_count = (
            session.query(Reading).filter(Reading.ingest_status == "pending").count()
        )

        retrying_count = (
            session.query(Reading)
            .filter(
                and_(
                    Reading.ingest_status == "pending",
                    Reading.attempt_count > 0,
                )
            )
            .count()
        )

        failed_count = (
            session.query(Reading).filter(Reading.ingest_status == "failed").count()
        )

        oldest_pending = (
            session.query(Reading)
            .filter(Reading.ingest_status == "pending")
            .order_by(Reading.ts_epoch.asc())
            .first()
        )

        return {
            "pending_count": pending_count,
            "retrying_count": retrying_count,
            "failed_count": failed_count,
            "oldest_pending_ts": oldest_pending.ts if oldest_pending else None,
        }
