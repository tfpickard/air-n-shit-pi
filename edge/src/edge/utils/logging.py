"""
Structured JSON logging setup
"""

import logging
import sys
from typing import Optional

from pythonjsonlogger import jsonlogger


def setup_logging(
    level: str = "INFO",
    log_format: str = "json",
    destination: str = "stdout",
    file_path: Optional[str] = None,
) -> None:
    """
    Setup structured logging

    Args:
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_format: Format type ('json' or 'text')
        destination: Where to log ('stdout', 'file', 'journald')
        file_path: File path if destination is 'file'
    """
    # Get log level
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    # Create formatter
    if log_format == "json":
        formatter = jsonlogger.JsonFormatter(
            "%(asctime)s %(levelname)s %(name)s %(message)s",
            timestamp=True,
        )
    else:
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

    # Create handler
    if destination == "file":
        if file_path is None:
            raise ValueError("file_path required when destination is 'file'")
        handler = logging.FileHandler(file_path)
    elif destination == "journald":
        # For systemd journal, just use stdout (systemd captures it)
        handler = logging.StreamHandler(sys.stdout)
    else:  # stdout
        handler = logging.StreamHandler(sys.stdout)

    handler.setFormatter(formatter)
    handler.setLevel(numeric_level)

    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)
    root_logger.handlers.clear()
    root_logger.addHandler(handler)

    # Disable propagation for noisy libraries
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """
    Get logger for module

    Args:
        name: Logger name (typically __name__)

    Returns:
        Logger instance
    """
    return logging.getLogger(name)
