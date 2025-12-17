"""Network status endpoints."""

import logging
from typing import Dict, Any

from fastapi import APIRouter

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/network")
async def get_network_status() -> Dict[str, Any]:
    """Get network connectivity status.

    Returns:
        Network status information including cellular signal and connectivity
    """
    # Placeholder - would integrate with cellular modem in production
    return {
        "status": "connected",
        "interface": "wlan0",
        "cellular": {
            "enabled": False,
            "signal_strength": None,
            "carrier": None,
        },
    }
