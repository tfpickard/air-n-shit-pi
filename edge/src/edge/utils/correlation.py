"""
Correlation ID generation for traceability
"""

from uuid import uuid4


def generate_correlation_id() -> str:
    """
    Generate a unique correlation ID

    Returns:
        UUID v4 as string
    """
    return str(uuid4())
