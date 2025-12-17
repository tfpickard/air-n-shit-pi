"""
Human presence sensor driver

Supports GPIO digital input or I2C-based presence sensors
Provides abstraction for different hardware implementations
"""

import asyncio
import time
from datetime import datetime, timezone
from typing import Optional

from .base import BaseSensor, SensorReading

try:
    import RPi.GPIO as GPIO

    HAS_GPIO = True
except ImportError:
    HAS_GPIO = False
    GPIO = None  # type: ignore


class PresenceSensor(BaseSensor):
    """
    Human presence sensor

    Supports:
    - GPIO digital input (PIR motion sensor, etc.)
    - I2C-based sensors (future)
    - Event-driven or polling modes
    """

    def __init__(
        self,
        gpio_pin: Optional[int] = None,
        mode: str = "polling",
        debounce_ms: int = 500,
        enabled: bool = True,
        timeout_seconds: float = 2.0,
        max_consecutive_failures: int = 10,
    ):
        """
        Initialize presence sensor

        Args:
            gpio_pin: GPIO pin number (BCM mode), None for I2C
            mode: 'polling' or 'event_driven'
            debounce_ms: Debounce time in milliseconds
            enabled: Whether sensor is enabled
            timeout_seconds: Read timeout
            max_consecutive_failures: Max failures
        """
        super().__init__(
            sensor_type="presence",
            enabled=enabled,
            timeout_seconds=timeout_seconds,
            max_consecutive_failures=max_consecutive_failures,
        )

        self.gpio_pin = gpio_pin
        self.mode = mode
        self.debounce_ms = debounce_ms

        self._last_state: Optional[bool] = None
        self._last_transition_time: Optional[float] = None

    async def initialize(self) -> bool:
        """Initialize GPIO or I2C"""
        if not self.enabled:
            return False

        if self.gpio_pin is None:
            # I2C mode (not yet implemented)
            self._record_failure("I2C presence sensors not yet implemented")
            return False

        if not HAS_GPIO:
            raise RuntimeError(
                "RPi.GPIO not available. Install with: pip install RPi.GPIO or use simulator mode"
            )

        try:
            # Setup GPIO
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(self.gpio_pin, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)

            # Read initial state
            self._last_state = bool(GPIO.input(self.gpio_pin))
            self._last_transition_time = time.time()

            return True

        except Exception as e:
            self._record_failure(f"Initialization failed: {e}")
            return False

    async def read(self) -> SensorReading:
        """
        Read presence state

        Returns:
            SensorReading with detected boolean and confidence
        """
        start_time = time.time()

        if not self.enabled:
            return SensorReading(
                sensor_type=self.sensor_type,
                values={},
                timestamp=datetime.now(timezone.utc),
                success=False,
                error="Sensor not enabled",
            )

        if self.gpio_pin is None:
            return SensorReading(
                sensor_type=self.sensor_type,
                values={},
                timestamp=datetime.now(timezone.utc),
                success=False,
                error="Sensor not initialized",
            )

        try:
            # Read GPIO state
            current_state = bool(GPIO.input(self.gpio_pin))

            # Apply debouncing
            if self._last_state is not None and current_state != self._last_state:
                # State changed - check if debounce time has elapsed
                if self._last_transition_time is not None:
                    time_since_transition = (time.time() - self._last_transition_time) * 1000
                    if time_since_transition < self.debounce_ms:
                        # Still in debounce period, return last stable state
                        current_state = self._last_state
                    else:
                        # Debounce period elapsed, update transition time
                        self._last_transition_time = time.time()

            self._last_state = current_state

            # Confidence calculation (simple: 1.0 if state is stable, 0.5 during debounce)
            confidence = 1.0
            if self._last_transition_time is not None:
                time_since_transition = (time.time() - self._last_transition_time) * 1000
                if time_since_transition < self.debounce_ms:
                    confidence = 0.5

            duration_ms = (time.time() - start_time) * 1000
            self._record_success(duration_ms)

            return SensorReading(
                sensor_type=self.sensor_type,
                values={
                    "detected": current_state,
                    "confidence": confidence,
                },
                timestamp=datetime.now(timezone.utc),
                success=True,
                read_duration_ms=duration_ms,
            )

        except Exception as e:
            error_msg = f"Read failed: {e}"
            self._record_failure(error_msg)
            return SensorReading(
                sensor_type=self.sensor_type,
                values={},
                timestamp=datetime.now(timezone.utc),
                success=False,
                error=error_msg,
            )

    async def close(self) -> None:
        """Cleanup GPIO"""
        if self.gpio_pin is not None and HAS_GPIO:
            try:
                GPIO.cleanup(self.gpio_pin)
            except Exception:
                pass
