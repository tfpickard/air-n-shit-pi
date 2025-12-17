"""Tests for exponential backoff."""

import pytest

from edge.services.backoff import ExponentialBackoff, should_retry_http_status


def test_backoff_first_attempt() -> None:
    """Test backoff for first attempt."""
    backoff = ExponentialBackoff(initial_delay=5.0, jitter_percent=0)
    delay = backoff.calculate(0)
    assert delay == 5.0


def test_backoff_exponential_growth() -> None:
    """Test exponential growth of backoff."""
    backoff = ExponentialBackoff(
        initial_delay=5.0, multiplier=2.0, jitter_percent=0
    )

    assert backoff.calculate(0) == 5.0
    assert backoff.calculate(1) == 10.0
    assert backoff.calculate(2) == 20.0
    assert backoff.calculate(3) == 40.0


def test_backoff_max_delay() -> None:
    """Test that backoff respects max delay."""
    backoff = ExponentialBackoff(
        initial_delay=5.0, max_delay=30.0, multiplier=2.0, jitter_percent=0
    )

    assert backoff.calculate(10) == 30.0  # Would be 5120 without cap


def test_backoff_with_jitter() -> None:
    """Test that jitter is applied."""
    backoff = ExponentialBackoff(
        initial_delay=100.0, multiplier=1.0, jitter_percent=20.0
    )

    # Run multiple times to check jitter
    delays = [backoff.calculate(0) for _ in range(100)]

    # Should have variation
    assert min(delays) < 100.0
    assert max(delays) > 100.0

    # Should be within jitter bounds (±20%)
    assert all(80.0 <= d <= 120.0 for d in delays)


def test_backoff_negative_attempt() -> None:
    """Test backoff with negative attempt number."""
    backoff = ExponentialBackoff()
    assert backoff.calculate(-1) == 0.0


def test_should_retry_5xx() -> None:
    """Test retry for 5xx server errors."""
    assert should_retry_http_status(500) is True
    assert should_retry_http_status(502) is True
    assert should_retry_http_status(503) is True


def test_should_retry_429() -> None:
    """Test retry for 429 Too Many Requests."""
    assert should_retry_http_status(429) is True


def test_should_retry_408() -> None:
    """Test retry for 408 Request Timeout."""
    assert should_retry_http_status(408) is True


def test_should_not_retry_4xx() -> None:
    """Test no retry for 4xx client errors (except 408, 429)."""
    assert should_retry_http_status(400) is False
    assert should_retry_http_status(401) is False
    assert should_retry_http_status(403) is False
    assert should_retry_http_status(404) is False


def test_should_not_retry_2xx() -> None:
    """Test no retry for 2xx success."""
    assert should_retry_http_status(200) is False
    assert should_retry_http_status(201) is False
    assert should_retry_http_status(204) is False


def test_should_retry_none() -> None:
    """Test retry for None status (network error)."""
    assert should_retry_http_status(None) is True
