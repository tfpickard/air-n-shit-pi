"""Configuration management endpoints."""

import logging
from typing import Dict, Any

from fastapi import APIRouter, HTTPException

from edge.config import load_config

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/config")
async def get_config() -> Dict[str, Any]:
    """Get current configuration (authenticated).

    Returns:
        Current configuration
    """
    try:
        config = load_config()
        return config
    except Exception as e:
        logger.error(f"Failed to load config: {e}")
        raise HTTPException(status_code=500, detail="Failed to load configuration")


@router.post("/config")
async def update_config(config: Dict[str, Any]) -> Dict[str, Any]:
    """Update configuration (authenticated).

    Args:
        config: New configuration

    Returns:
        Status message
    """
    # Placeholder - would validate and save config in production
    return {"status": "success", "message": "Configuration update not yet implemented"}
