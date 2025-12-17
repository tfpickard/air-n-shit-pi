"""
GPS sensor driver

Parses NMEA 0183 sentences from USB GPS module
"""

import asyncio
import time
from datetime import datetime, timezone
from typing import Dict, Optional, Any

from .base import BaseSensor, SensorReading

try:
    import serial
    import pynmea2

    HAS_GPS_LIBS = True
except ImportError:
    HAS_GPS_LIBS = False
    serial = None  # type: ignore
    pynmea2 = None  # type: ignore


class GPSSensor(BaseSensor):
    """
    GPS sensor with NMEA 0183 parser

    Reads from serial device (typically USB GPS dongle)
    """

    def __init__(
        self,
        device_path: str = "/dev/ttyUSB0",
        baud_rate: int = 9600,
        required_fix_quality: int = 1,
        enabled: bool = True,
        timeout_seconds: float = 2.0,
        max_consecutive_failures: int = 10,
    ):
        """
        Initialize GPS sensor

        Args:
            device_path: Serial device path (e.g., /dev/ttyUSB0)
            baud_rate: Serial baud rate (default 9600)
            required_fix_quality: Minimum fix quality (1 = GPS fix, 2 = DGPS)
            enabled: Whether sensor is enabled
            timeout_seconds: Read timeout
            max_consecutive_failures: Max failures
        """
        super().__init__(
            sensor_type="gps",
            enabled=enabled,
            timeout_seconds=timeout_seconds,
            max_consecutive_failures=max_consecutive_failures,
        )

        self.device_path = device_path
        self.baud_rate = baud_rate
        self.required_fix_quality = required_fix_quality

        self.serial_port: Optional[serial.Serial] = None
        self._last_valid_fix: Optional[Dict[str, Any]] = None

    async def initialize(self) -> bool:
        """Initialize serial connection to GPS"""
        if not self.enabled:
            return False

        if not HAS_GPS_LIBS:
            raise RuntimeError(
                "pyserial or pynmea2 not available. Install with: "
                "pip install pyserial pynmea2 or use simulator mode"
            )

        try:
            self.serial_port = serial.Serial(
                self.device_path,
                baudrate=self.baud_rate,
                timeout=self.timeout_seconds,
            )
            # Flush any buffered data
            self.serial_port.reset_input_buffer()
            return True

        except Exception as e:
            self._record_failure(f"Initialization failed: {e}")
            return False

    async def read(self) -> SensorReading:
        """
        Read GPS fix

        Parses NMEA sentences until valid fix is obtained

        Returns:
            SensorReading with GPS fix data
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

        if self.serial_port is None:
            return SensorReading(
                sensor_type=self.sensor_type,
                values={},
                timestamp=datetime.now(timezone.utc),
                success=False,
                error="Sensor not initialized",
            )

        try:
            # Read multiple NMEA sentences (up to 20 lines or timeout)
            gga_data = None
            rmc_data = None
            max_lines = 20

            for _ in range(max_lines):
                if (time.time() - start_time) > self.timeout_seconds:
                    break

                # Read one line
                line = self.serial_port.readline()
                if not line:
                    continue

                try:
                    line_str = line.decode("ascii", errors="ignore").strip()
                    if not line_str.startswith("$"):
                        continue

                    msg = pynmea2.parse(line_str)

                    # We need both GGA (position) and RMC (speed/course) for complete data
                    if isinstance(msg, pynmea2.types.talker.GGA):
                        gga_data = msg
                    elif isinstance(msg, pynmea2.types.talker.RMC):
                        rmc_data = msg

                    # If we have both, we're done
                    if gga_data is not None and rmc_data is not None:
                        break

                except pynmea2.ParseError:
                    continue  # Skip invalid sentences

            # Parse the fix
            if gga_data is None:
                # No valid GGA sentence
                error_msg = "No valid GPS data received"
                self._record_failure(error_msg)
                return SensorReading(
                    sensor_type=self.sensor_type,
                    values={},
                    timestamp=datetime.now(timezone.utc),
                    success=False,
                    error=error_msg,
                )

            # Check fix quality
            fix_quality = int(gga_data.gps_qual) if gga_data.gps_qual else 0
            if fix_quality < self.required_fix_quality:
                error_msg = f"Insufficient fix quality: {fix_quality} < {self.required_fix_quality}"
                self._record_failure(error_msg)
                return SensorReading(
                    sensor_type=self.sensor_type,
                    values={},
                    timestamp=datetime.now(timezone.utc),
                    success=False,
                    error=error_msg,
                )

            # Extract values
            values: Dict[str, Any] = {
                "latitude": float(gga_data.latitude) if gga_data.latitude else None,
                "longitude": float(gga_data.longitude) if gga_data.longitude else None,
                "altitude": float(gga_data.altitude) if gga_data.altitude else None,
                "fix_quality": fix_quality,
                "satellites": int(gga_data.num_sats) if gga_data.num_sats else 0,
                "hdop": float(gga_data.horizontal_dil) if gga_data.horizontal_dil else None,
            }

            # Add RMC data if available
            if rmc_data is not None:
                values["speed"] = float(rmc_data.spd_over_grnd) if rmc_data.spd_over_grnd else None
                values["course"] = float(rmc_data.true_course) if rmc_data.true_course else None

            # Cache last valid fix
            self._last_valid_fix = values

            duration_ms = (time.time() - start_time) * 1000
            self._record_success(duration_ms)

            return SensorReading(
                sensor_type=self.sensor_type,
                values=values,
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
        """Close serial port"""
        if self.serial_port is not None:
            try:
                self.serial_port.close()
                self.serial_port = None
            except Exception:
                pass

    def get_last_valid_fix(self) -> Optional[Dict[str, Any]]:
        """Get last valid GPS fix (cached)"""
        return self._last_valid_fix
