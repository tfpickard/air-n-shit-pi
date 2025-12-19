"""Health check endpoints."""

import logging
from datetime import datetime, timezone
from typing import Dict, Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text

from edge.services.api import get_db
from edge.services.queue import UploadQueue

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/health")
async def get_health(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Get system health status.

    Returns comprehensive health information including:
    - Overall status (healthy/degraded/critical)
    - Database connectivity
    - Upload queue status
    - Timestamp

    Returns:
        Health status dictionary
    """
    health_data = {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": {"status": "unknown"},
        "uploader": {"status": "unknown"},
    }

    # Check database connectivity
    try:
        db.execute(text("SELECT 1"))
        health_data["database"]["status"] = "ok"
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        health_data["database"]["status"] = "error"
        health_data["database"]["error"] = str(e)
        health_data["status"] = "critical"

    # Check uploader queue
    try:
        queue = UploadQueue()
        stats = queue.get_queue_stats(db)
        health_data["uploader"] = {
            "status": "ok",
            "pending_count": stats["pending_count"],
            "failed_count": stats["failed_count"],
            "oldest_pending_ts": stats["oldest_pending_ts"],
        }

        # Degrade if queue is backing up
        if stats["pending_count"] > 10000:
            health_data["status"] = "degraded"
            health_data["uploader"]["status"] = "degraded"

    except Exception as e:
        logger.error(f"Uploader health check failed: {e}")
        health_data["uploader"]["status"] = "error"
        health_data["uploader"]["error"] = str(e)
        if health_data["status"] == "healthy":
            health_data["status"] = "degraded"

    return health_data


@router.get("/metrics")
async def get_metrics(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Get Prometheus-style metrics.

    Returns:
        Metrics dictionary with counters and gauges
    """
    queue = UploadQueue()
    stats = queue.get_queue_stats(db)

    metrics = {
        "upload_queue_pending": stats["pending_count"],
        "upload_queue_retrying": stats["retrying_count"],
        "upload_queue_failed": stats["failed_count"],
    }

    return metrics
