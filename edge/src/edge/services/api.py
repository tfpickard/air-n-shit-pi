"""FastAPI application for edge device local API."""

import logging
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Depends, HTTPException, Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from edge.config import load_config
from edge.db.connection import SessionLocal
from edge.services.routes import health, readings, gps, network, config as config_route

logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Edge Sensors API",
    description="Local API for edge sensor monitoring and management",
    version="1.0.0",
)

# CORS middleware for local UI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for local network
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security
security = HTTPBearer()


def get_admin_token() -> str:
    """Load admin token from file.

    Returns:
        Admin token string

    Raises:
        RuntimeError: If token file not found
    """
    config = load_config()
    token_path = Path(config.get("admin_token_path", "/var/lib/edge-sensors/admin_token"))

    if not token_path.exists():
        raise RuntimeError(f"Admin token not found at {token_path}")

    return token_path.read_text().strip()


def verify_admin_token(
    credentials: HTTPAuthorizationCredentials = Security(security),
) -> str:
    """Verify admin bearer token.

    Args:
        credentials: HTTP authorization credentials

    Returns:
        Token if valid

    Raises:
        HTTPException: If token is invalid
    """
    try:
        admin_token = get_admin_token()
    except RuntimeError as e:
        logger.error(f"Failed to load admin token: {e}")
        raise HTTPException(status_code=500, detail="Server configuration error")

    if credentials.credentials != admin_token:
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication credentials",
        )

    return credentials.credentials


def get_db() -> Session:
    """Get database session dependency.

    Yields:
        SQLAlchemy session
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Include routers
app.include_router(health.router, prefix="/api", tags=["health"])
app.include_router(readings.router, prefix="/api", tags=["readings"])
app.include_router(gps.router, prefix="/api", tags=["gps"])
app.include_router(network.router, prefix="/api", tags=["network"])
app.include_router(
    config_route.router,
    prefix="/api",
    tags=["config"],
    dependencies=[Depends(verify_admin_token)],
)


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "service": "edge-sensors-api",
        "version": "1.0.0",
        "docs": "/docs",
    }


if __name__ == "__main__":
    import uvicorn

    config = load_config()
    host = config.get("api_host", "0.0.0.0")
    port = config.get("api_port", 8000)

    uvicorn.run(app, host=host, port=port)
