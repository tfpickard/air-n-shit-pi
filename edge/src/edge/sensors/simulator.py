"""
Sensor simulator for development and testing

Provides simulated sensor readings without requiring hardware
"""

import asyncio
import random
import time
from datetime import datetime, timezone
from typing import Dict, List

from .base import BaseSensor, HealthStatus, SensorReading


class SimulatorSensor(BaseSensor):
    """
    Simulated sensor that generates realistic test data

    Useful for development and testing without hardware
    """

    def __init__(
        self,
        sensor_type: str,
        base_values: Dict[str, float],
        noise_levels: Dict[str, float],
        failure_rate: float = 0.0,
        enabled: bool = True,
    ):
        """
        Initialize simulator

        Args:
            sensor_type: Type of sensor to simulate
            base_values: Baseline values for each measurement
            noise_levels: Noise amplitude for each measurement
            failure_rate: Probability of simulated failure (0.0-1.0)
            enabled: Whether sensor is enabled
        """
        super().__init__(
            sensor_type=sensor_type,
            enabled=enabled,
            timeout_seconds=0.1,
            max_consecutive_failures=10,
        )

        self.base_values = base_values
        self.noise_levels = noise_levels
        self.failure_rate = failure_rate
        self._initialized = False

        # Simulate drift over time
        self._drift_offset = {key: 0.0 for key in base_values.keys()}
        self._time_started: float = 0

    async def initialize(self) -> bool:
        """Initialize simulator (always succeeds)"""
        if not self.enabled:
            return False

        # Simulate initialization delay
        await asyncio.sleep(0.05)
        self._initialized = True
        self._time_started = time.time()
        return True

    async def read(self) -> SensorReading:
        """
        Generate simulated sensor reading

        Returns:
            SensorReading with simulated values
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

        if not self._initialized:
            return SensorReading(
                sensor_type=self.sensor_type,
                values={},
                timestamp=datetime.now(timezone.utc),
                success=False,
                error="Sensor not initialized",
            )

        # Simulate random failures
        if random.random() < self.failure_rate:
            error_msg = "Simulated sensor failure"
            self._record_failure(error_msg)
            return SensorReading(
                sensor_type=self.sensor_type,
                values={},
                timestamp=datetime.now(timezone.utc),
                success=False,
                error=error_msg,
            )

        # Simulate read delay
        await asyncio.sleep(random.uniform(0.01, 0.05))

        # Update drift (slow random walk)
        elapsed_hours = (time.time() - self._time_started) / 3600.0
        for key in self._drift_offset.keys():
            # Add small random drift
            self._drift_offset[key] += random.gauss(0, 0.01) * elapsed_hours

        # Generate values with noise and drift
        values = {}
        for key, base_value in self.base_values.items():
            noise = random.gauss(0, self.noise_levels.get(key, 0.1))
            drift = self._drift_offset.get(key, 0)
            value = base_value + noise + drift

            # Apply realistic constraints
            if "ppm" in key:
                value = max(0, value)  # No negative CO₂
            elif "percent" in key or "humidity" in key:
                value = max(0, min(100, value))  # 0-100%
            elif "index" in key:
                value = max(0, min(500, value))  # 0-500 index
            elif "detected" in key:
                value = random.random() > 0.7  # 30% presence detection rate
            elif "confidence" in key:
                value = random.uniform(0.7, 1.0) if values.get("detected", False) else random.uniform(0, 0.3)

            # Round based on type
            if isinstance(value, bool):
                values[key] = value
            elif "index" in key or "quality" in key or "satellites" in key:
                values[key] = int(value)
            else:
                values[key] = round(value, 2)

        duration_ms = (time.time() - start_time) * 1000
        self._record_success(duration_ms)

        return SensorReading(
            sensor_type=self.sensor_type,
            values=values,
            timestamp=datetime.now(timezone.utc),
            success=True,
            read_duration_ms=duration_ms,
        )

    async def close(self) -> None:
        """Close simulator"""
        self._initialized = False


def create_simulator_sensors(failure_rate: float = 0.0) -> Dict[str, BaseSensor]:
    """
    Create a full set of simulated sensors

    Args:
        failure_rate: Probability of simulated failures (default 0.0)

    Returns:
        Dictionary of sensor_type -> SimulatorSensor
    """
    sensors: Dict[str, BaseSensor] = {}

    # SCD40 simulator (CO₂, temperature, humidity)
    sensors["scd40"] = SimulatorSensor(
        sensor_type="scd40",
        base_values={
            "co2_ppm": 450.0,
            "temperature_c": 22.0,
            "humidity_percent": 45.0,
        },
        noise_levels={
            "co2_ppm": 20.0,
            "temperature_c": 0.5,
            "humidity_percent": 2.0,
        },
        failure_rate=failure_rate,
    )

    # SGP40 simulator (VOC, IAQ)
    sensors["sgp40"] = SimulatorSensor(
        sensor_type="sgp40",
        base_values={
            "voc_index": 100.0,
            "iaq_index": 100.0,
            "raw_signal": 25000.0,
        },
        noise_levels={
            "voc_index": 10.0,
            "iaq_index": 10.0,
            "raw_signal": 1000.0,
        },
        failure_rate=failure_rate,
    )

    # Presence simulator
    sensors["presence"] = SimulatorSensor(
        sensor_type="presence",
        base_values={
            "detected": 0.0,  # Will be converted to bool
            "confidence": 0.8,
        },
        noise_levels={
            "detected": 0.0,
            "confidence": 0.1,
        },
        failure_rate=failure_rate,
    )

    # GPS simulator
    sensors["gps"] = SimulatorSensor(
        sensor_type="gps",
        base_values={
            "latitude": 37.7749,  # San Francisco
            "longitude": -122.4194,
            "altitude": 10.0,
            "speed": 0.0,
            "course": 0.0,
            "fix_quality": 1.0,
            "satellites": 8.0,
            "hdop": 1.0,
        },
        noise_levels={
            "latitude": 0.0001,
            "longitude": 0.0001,
            "altitude": 0.5,
            "speed": 0.1,
            "course": 5.0,
            "fix_quality": 0.0,
            "satellites": 1.0,
            "hdop": 0.1,
        },
        failure_rate=failure_rate,
    )

    return sensors
