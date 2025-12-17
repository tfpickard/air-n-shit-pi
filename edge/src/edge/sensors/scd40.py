"""
Sensirion SCD40 CO₂ sensor driver

Measures CO₂ (ppm), temperature (°C), and humidity (%)
I2C address: 0x62 (default)
"""

import asyncio
import time
from datetime import datetime, timezone
from typing import Optional

from .base import BaseSensor, SensorReading

try:
    import smbus2

    HAS_SMBUS = True
except ImportError:
    HAS_SMBUS = False
    smbus2 = None  # type: ignore


class SCD40Sensor(BaseSensor):
    """
    Sensirion SCD40 CO₂, temperature, and humidity sensor

    Communicates over I2C bus. Falls back to simulation mode if hardware not available.
    """

    # I2C commands (from SCD40 datasheet)
    CMD_START_PERIODIC_MEASUREMENT = 0x21B1
    CMD_STOP_PERIODIC_MEASUREMENT = 0x3F86
    CMD_READ_MEASUREMENT = 0xEC05
    CMD_GET_DATA_READY_STATUS = 0xE4B8

    def __init__(
        self,
        i2c_bus: int = 1,
        i2c_address: int = 0x62,
        enabled: bool = True,
        timeout_seconds: float = 2.0,
        max_consecutive_failures: int = 10,
    ):
        """
        Initialize SCD40 sensor

        Args:
            i2c_bus: I2C bus number (default 1)
            i2c_address: I2C address (default 0x62)
            enabled: Whether sensor is enabled
            timeout_seconds: Read timeout
            max_consecutive_failures: Max failures before marking as failed
        """
        super().__init__(
            sensor_type="scd40",
            enabled=enabled,
            timeout_seconds=timeout_seconds,
            max_consecutive_failures=max_consecutive_failures,
        )

        self.i2c_bus = i2c_bus
        self.i2c_address = i2c_address
        self.bus: Optional[smbus2.SMBus] = None
        self._measuring = False

    async def initialize(self) -> bool:
        """Initialize I2C communication and start periodic measurement"""
        if not self.enabled:
            return False

        if not HAS_SMBUS:
            raise RuntimeError(
                "smbus2 not available. Install with: pip install smbus2 or use simulator mode"
            )

        try:
            self.bus = smbus2.SMBus(self.i2c_bus)

            # Stop any ongoing measurement
            self._send_command(self.CMD_STOP_PERIODIC_MEASUREMENT)
            await asyncio.sleep(0.5)

            # Start periodic measurement (every 5 seconds)
            self._send_command(self.CMD_START_PERIODIC_MEASUREMENT)
            self._measuring = True

            # Wait for first measurement to be ready (takes ~5 seconds)
            await asyncio.sleep(5.5)

            return True

        except Exception as e:
            self._record_failure(f"Initialization failed: {e}")
            return False

    async def read(self) -> SensorReading:
        """
        Read CO₂, temperature, and humidity

        Returns:
            SensorReading with values or error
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

        if self.bus is None or not self._measuring:
            return SensorReading(
                sensor_type=self.sensor_type,
                values={},
                timestamp=datetime.now(timezone.utc),
                success=False,
                error="Sensor not initialized",
            )

        try:
            # Check if data is ready
            ready = await self._is_data_ready()
            if not ready:
                # Wait a bit and check again
                await asyncio.sleep(0.5)
                ready = await self._is_data_ready()
                if not ready:
                    return SensorReading(
                        sensor_type=self.sensor_type,
                        values={},
                        timestamp=datetime.now(timezone.utc),
                        success=False,
                        error="Data not ready",
                    )

            # Read measurement (9 bytes: 2 co2 + 1 crc + 2 temp + 1 crc + 2 hum + 1 crc)
            self._send_command(self.CMD_READ_MEASUREMENT)
            await asyncio.sleep(0.001)  # 1ms delay

            data = self.bus.read_i2c_block_data(self.i2c_address, 0, 9)

            # Parse data
            co2 = (data[0] << 8) | data[1]
            temp_raw = (data[3] << 8) | data[4]
            hum_raw = (data[6] << 8) | data[7]

            # Convert to physical units (from datasheet)
            temperature_c = -45 + 175 * (temp_raw / 65536.0)
            humidity_percent = 100 * (hum_raw / 65536.0)

            duration_ms = (time.time() - start_time) * 1000
            self._record_success(duration_ms)

            return SensorReading(
                sensor_type=self.sensor_type,
                values={
                    "co2_ppm": float(co2),
                    "temperature_c": round(temperature_c, 2),
                    "humidity_percent": round(humidity_percent, 2),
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
        """Stop measurement and close I2C bus"""
        if self.bus is not None:
            try:
                if self._measuring:
                    self._send_command(self.CMD_STOP_PERIODIC_MEASUREMENT)
                    self._measuring = False
                self.bus.close()
                self.bus = None
            except Exception:
                pass  # Ignore errors during shutdown

    async def _is_data_ready(self) -> bool:
        """Check if measurement data is ready"""
        try:
            self._send_command(self.CMD_GET_DATA_READY_STATUS)
            await asyncio.sleep(0.001)
            data = self.bus.read_i2c_block_data(self.i2c_address, 0, 3)
            ready = (data[0] << 8 | data[1]) & 0x07FF != 0
            return ready
        except Exception:
            return False

    def _send_command(self, command: int) -> None:
        """Send 16-bit command to sensor"""
        if self.bus is None:
            raise RuntimeError("Bus not initialized")
        cmd_msb = (command >> 8) & 0xFF
        cmd_lsb = command & 0xFF
        self.bus.write_i2c_block_data(self.i2c_address, cmd_msb, [cmd_lsb])
