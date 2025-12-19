"""Exponential backoff with jitter for retry logic."""

import random
from typing import Optional


class ExponentialBackoff:
    """Exponential backoff calculator with jitter.

    Implements exponential backoff with optional jitter for retry delays.
    """

    def __init__(
        self,
        initial_delay: float = 5.0,
        max_delay: float = 300.0,
        multiplier: float = 2.0,
        jitter_percent: float = 20.0,
    ) -> None:
        """Initialize backoff calculator.

        Args:
            initial_delay: Initial delay in seconds (default 5s)
            max_delay: Maximum delay in seconds (default 300s)
            multiplier: Backoff multiplier (default 2.0)
            jitter_percent: Jitter as percentage of delay (default 20%)
        """
        self.initial_delay = initial_delay
        self.max_delay = max_delay
        self.multiplier = multiplier
        self.jitter_percent = jitter_percent

    def calculate(self, attempt: int) -> float:
        """Calculate backoff delay for given attempt number.

        Args:
            attempt: Attempt number (0-indexed, 0 = first attempt)

        Returns:
            Delay in seconds with jitter applied
        """
        if attempt < 0:
            return 0.0

        # Calculate exponential delay
        delay = self.initial_delay * (self.multiplier**attempt)

        # Cap at max delay
        delay = min(delay, self.max_delay)

        # Apply jitter
        if self.jitter_percent > 0:
            jitter_amount = delay * (self.jitter_percent / 100.0)
            delay += random.uniform(-jitter_amount, jitter_amount)

        # Ensure non-negative
        return max(0.0, delay)


def should_retry_http_status(status_code: Optional[int]) -> bool:
    """Determine if an HTTP status code should be retried.

    Args:
        status_code: HTTP status code, or None if request failed

    Returns:
        True if request should be retried
    """
    if status_code is None:
        # Network error, should retry
        return True

    # 5xx server errors - retry
    if 500 <= status_code < 600:
        return True

    # 429 Too Many Requests - retry
    if status_code == 429:
        return True

    # 408 Request Timeout - retry
    if status_code == 408:
        return True

    # 4xx client errors (except above) - don't retry
    if 400 <= status_code < 500:
        return False

    # 2xx success - don't retry
    if 200 <= status_code < 300:
        return False

    # Other status codes - don't retry
    return False
