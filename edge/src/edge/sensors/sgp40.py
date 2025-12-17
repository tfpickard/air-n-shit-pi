"""
Sensirion SGP40 VOC sensor driver

Measures VOC (volatile organic compounds) and computes air quality index
I2C address: 0x59 (default)
"""

import asyncio
import time
from collections import deque
from datetime import datetime, timezone
from typing import Optional

from .base import BaseSensor, SensorReading

try:
    import smbus2

    HAS_SMBUS = True
except ImportError:
    HAS_SMBUS = False
    smbus2 = None  # type: ignore


class SGP40Sensor(BaseSensor):
    """
    Sensirion SGP40 VOC sensor

    Measures raw VOC signal and computes VOC index (0-500, where 100 = average)
    """

    # I2C commands
    CMD_MEASURE_RAW = 0x260F

    def __init__(
        self,
        i2c_bus: int = 1,
        i2c_address: int = 0x59,
        enabled: bool = True,
        timeout_seconds: float = 2.0,
        max_consecutive_failures: int = 10,
        warmup_duration_seconds: int = 60,
    ):
        """
        Initialize SGP40 sensor

        Args:
            i2c_bus: I2C bus number (default 1)
            i2c_address: I2C address (default 0x59)
            enabled: Whether sensor is enabled
            timeout_seconds: Read timeout
            max_consecutive_failures: Max failures
            warmup_duration_seconds: Warmup period for VOC algorithm (default 60s)
        """
        super().__init__(
            sensor_type="sgp40",
            enabled=enabled,
            timeout_seconds=timeout_seconds,
            max_consecutive_failures=max_consecutive_failures,
        )

        self.i2c_bus = i2c_bus
        self.i2c_address = i2c_address
        self.bus: Optional[smbus2.SMBus] = None
        self.warmup_duration_seconds = warmup_duration_seconds

        # VOC index algorithm state
        self._voc_history: deque = deque(maxlen=100)  # Keep last 100 readings
        self._warmup_complete = False
        self._first_read_time: Optional[float] = None

    async def initialize(self) -> bool:
        """Initialize I2C communication"""
        if not self.enabled:
            return False

        if not HAS_SMBUS:
            raise RuntimeError(
                "smbus2 not available. Install with: pip install smbus2 or use simulator mode"
            )

        try:
            self.bus = smbus2.SMBus(self.i2c_bus)
            self._first_read_time = None
            self._warmup_complete = False
            return True

        except Exception as e:
            self._record_failure(f"Initialization failed: {e}")
            return False

    async def read(self) -> SensorReading:
        """
        Read VOC raw signal and compute VOC index

        Returns:
            SensorReading with VOC index and optional IAQ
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

        if self.bus is None:
            return SensorReading(
                sensor_type=self.sensor_type,
                values={},
                timestamp=datetime.now(timezone.utc),
                success=False,
                error="Sensor not initialized",
            )

        try:
            # Measure raw VOC signal
            # Command: measure_raw with default humidity/temperature compensation
            # Default: 25°C, 50% RH
            self._send_command_with_data(self.CMD_MEASURE_RAW, [0x80, 0x00, 0xA2, 0x66, 0x66, 0x93])
            await asyncio.sleep(0.03)  # 30ms measurement time

            # Read 3 bytes: 2 data + 1 crc
            data = self.bus.read_i2c_block_data(self.i2c_address, 0, 3)
            raw_signal = (data[0] << 8) | data[1]

            # Track warmup
            if self._first_read_time is None:
                self._first_read_time = time.time()
            elif not self._warmup_complete:
                elapsed = time.time() - self._first_read_time
                if elapsed >= self.warmup_duration_seconds:
                    self._warmup_complete = True

            # Compute VOC index (simplified algorithm)
            # Real implementation would use Sensirion's VOC algorithm
            voc_index = self._compute_voc_index(raw_signal)

            # Compute IAQ (Indoor Air Quality) from VOC index
            # IAQ scale: 0-500 (0-50 excellent, 51-100 good, 101-150 moderate, etc.)
            iaq_index = self._compute_iaq(voc_index)

            duration_ms = (time.time() - start_time) * 1000
            self._record_success(duration_ms)

            return SensorReading(
                sensor_type=self.sensor_type,
                values={
                    "voc_index": round(voc_index, 1),
                    "raw_signal": raw_signal,
                    "iaq_index": round(iaq_index, 1),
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
        """Close I2C bus"""
        if self.bus is not None:
            try:
                self.bus.close()
                self.bus = None
            except Exception:
                pass

    def _compute_voc_index(self, raw_signal: int) -> float:
        """
        Compute VOC index from raw signal

        Simplified algorithm. Real implementation should use Sensirion's algorithm.
        VOC index: 100 = average, 0-500 scale

        Args:
            raw_signal: Raw VOC signal value

        Returns:
            VOC index (0-500)
        """
        self._voc_history.append(raw_signal)

        if len(self._voc_history) < 10:
            # Not enough history, return baseline
            return 100.0

        # Compute moving average as baseline
        baseline = sum(self._voc_history) / len(self._voc_history)

        # Normalize to index (100 = baseline)
        # Higher raw signal = worse air quality = higher index
        if baseline == 0:
            return 100.0

        voc_index = 100 * (raw_signal / baseline)

        # Clamp to 0-500
        return max(0, min(500, voc_index))

    def _compute_iaq(self, voc_index: float) -> float:
        """
        Compute IAQ (Indoor Air Quality) index from VOC index

        IAQ scale (same as VOC index for simplicity):
        0-50: Excellent
        51-100: Good
        101-150: Lightly polluted
        151-200: Moderately polluted
        201-250: Heavily polluted
        251-350: Severely polluted
        351-500: Extremely polluted

        Args:
            voc_index: VOC index value

        Returns:
            IAQ index (0-500)
        """
        # For simplicity, IAQ = VOC index
        # Real implementation might factor in other data
        return voc_index

    def _send_command_with_data(self, command: int, data: list) -> None:
        """Send command with data bytes"""
        if self.bus is None:
            raise RuntimeError("Bus not initialized")
        cmd_msb = (command >> 8) & 0xFF
        cmd_lsb = command & 0xFF
        self.bus.write_i2c_block_data(self.i2c_address, cmd_msb, [cmd_lsb] + data)
