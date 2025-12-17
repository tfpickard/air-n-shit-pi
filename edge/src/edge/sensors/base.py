"""
Base sensor interface and abstractions
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional
from uuid import uuid4


class HealthStatus(str, Enum):
    """Sensor health status"""

    OK = "ok"
    DEGRADED = "degraded"
    FAILED = "failed"


@dataclass
class SensorReading:
    """Generic sensor reading result"""

    sensor_type: str
    values: Dict[str, Any]
    timestamp: datetime
    success: bool
    error: Optional[str] = None
    read_duration_ms: Optional[float] = None


class BaseSensor(ABC):
    """
    Abstract base class for all sensors

    All sensor implementations must inherit from this class and implement
    the required methods.
    """

    def __init__(
        self,
        sensor_type: str,
        enabled: bool = True,
        timeout_seconds: float = 2.0,
        max_consecutive_failures: int = 10,
    ):
        """
        Initialize sensor

        Args:
            sensor_type: Type identifier (e.g., 'scd40', 'sgp40')
            enabled: Whether sensor is enabled
            timeout_seconds: Read timeout
            max_consecutive_failures: Max failures before marking as failed
        """
        self.sensor_type = sensor_type
        self.enabled = enabled
        self.timeout_seconds = timeout_seconds
        self.max_consecutive_failures = max_consecutive_failures

        # Health tracking
        self._health_status = HealthStatus.OK
        self._consecutive_failures = 0
        self._last_read_time: Optional[datetime] = None
        self._last_error: Optional[str] = None
        self._total_reads = 0
        self._total_failures = 0

    @abstractmethod
    async def initialize(self) -> bool:
        """
        Initialize sensor hardware

        Returns:
            True if initialization successful

        Raises:
            Exception: If initialization fails critically
        """
        pass

    @abstractmethod
    async def read(self) -> SensorReading:
        """
        Read sensor data

        Returns:
            SensorReading with values or error

        Note:
            Should not raise exceptions - return SensorReading with success=False instead
        """
        pass

    @abstractmethod
    async def close(self) -> None:
        """
        Close sensor and release resources

        Should be idempotent (safe to call multiple times)
        """
        pass

    async def health_check(self) -> bool:
        """
        Perform health check

        Returns:
            True if sensor is healthy
        """
        if not self.enabled:
            return False

        # Check if too many consecutive failures
        if self._consecutive_failures >= self.max_consecutive_failures:
            self._health_status = HealthStatus.FAILED
            return False

        # Check if any recent reads
        if self._last_read_time is None:
            return True  # Not yet read

        # Check if last read was recent (within 60 seconds)
        time_since_read = (datetime.now(timezone.utc) - self._last_read_time).total_seconds()
        if time_since_read > 60:
            self._health_status = HealthStatus.DEGRADED
            return False

        return self._health_status == HealthStatus.OK

    def get_health_status(self) -> HealthStatus:
        """Get current health status"""
        return self._health_status

    def get_health_details(self) -> Dict[str, Any]:
        """
        Get detailed health information

        Returns:
            Dictionary with health metrics
        """
        return {
            "sensor_type": self.sensor_type,
            "enabled": self.enabled,
            "health_status": self._health_status.value,
            "consecutive_failures": self._consecutive_failures,
            "total_reads": self._total_reads,
            "total_failures": self._total_failures,
            "last_read_time": self._last_read_time.isoformat() if self._last_read_time else None,
            "last_error": self._last_error,
        }

    def _record_success(self, read_duration_ms: float) -> None:
        """Record successful read"""
        self._consecutive_failures = 0
        self._health_status = HealthStatus.OK
        self._last_read_time = datetime.now(timezone.utc)
        self._last_error = None
        self._total_reads += 1

    def _record_failure(self, error: str) -> None:
        """Record failed read"""
        self._consecutive_failures += 1
        self._total_failures += 1
        self._last_error = error
        self._last_read_time = datetime.now(timezone.utc)

        if self._consecutive_failures >= self.max_consecutive_failures:
            self._health_status = HealthStatus.FAILED
        elif self._consecutive_failures > 3:
            self._health_status = HealthStatus.DEGRADED
