"""
Sensor polling service

Continuously polls sensors and writes to database
"""

import asyncio
import signal
from datetime import datetime, timezone
from typing import Dict, List, Optional
from uuid import uuid4

from edge.config import EdgeConfig, load_config
from edge.db import (
    DeviceState,
    DeviceStateRepository,
    GPSFix,
    GPSRepository,
    Reading,
    ReadingRepository,
    create_tables,
    get_db,
    init_db,
)
from edge.sensors import (
    BaseSensor,
    GPSSensor,
    PresenceSensor,
    SCD40Sensor,
    SGP40Sensor,
    create_simulator_sensors,
)
from edge.utils.correlation import generate_correlation_id
from edge.utils.logging import get_logger, setup_logging


logger = get_logger(__name__)


class SensorPoller:
    """
    Main sensor polling orchestrator

    Manages multiple sensors with independent polling schedules
    """

    def __init__(self, config: EdgeConfig):
        """
        Initialize sensor poller

        Args:
            config: Edge configuration
        """
        self.config = config
        self.sensors: Dict[str, BaseSensor] = {}
        self.running = False
        self.tasks: List[asyncio.Task] = []

    async def initialize(self) -> None:
        """Initialize database and sensors"""
        logger.info("Initializing sensor poller")

        # Initialize database
        engine = init_db(self.config.database.path)
        create_tables(engine)
        logger.info(f"Database initialized at {self.config.database.path}")

        # Initialize device state
        with get_db() as db:
            device_repo = DeviceStateRepository(db)
            device_repo.create_or_update(
                device_id=self.config.device.id,
                software_version="1.0.0",  # TODO: Load from build metadata
                health_status="healthy",
            )
            logger.info(f"Device state initialized: {self.config.device.id}")

        # Initialize sensors
        if self.config.sensors.simulator_mode:
            logger.info("Using simulated sensors")
            self.sensors = create_simulator_sensors()
        else:
            logger.info("Using hardware sensors")
            self.sensors = await self._create_hardware_sensors()

        # Initialize each sensor
        for sensor_type, sensor in self.sensors.items():
            if sensor.enabled:
                success = await sensor.initialize()
                if success:
                    logger.info(f"Sensor {sensor_type} initialized successfully")
                else:
                    logger.warning(f"Sensor {sensor_type} initialization failed")
            else:
                logger.info(f"Sensor {sensor_type} disabled")

    async def _create_hardware_sensors(self) -> Dict[str, BaseSensor]:
        """Create hardware sensor instances from config"""
        sensors: Dict[str, BaseSensor] = {}

        # SCD40 (CO₂)
        if self.config.sensors.scd40.enabled:
            sensors["scd40"] = SCD40Sensor(
                i2c_bus=self.config.sensors.scd40.i2c_bus,
                i2c_address=int(self.config.sensors.scd40.i2c_address, 16),
                enabled=True,
                timeout_seconds=self.config.sensors.scd40.timeout_seconds,
                max_consecutive_failures=self.config.sensors.scd40.max_consecutive_failures,
            )

        # SGP40 (VOC)
        if self.config.sensors.sgp40.enabled:
            sensors["sgp40"] = SGP40Sensor(
                i2c_bus=self.config.sensors.sgp40.i2c_bus,
                i2c_address=int(self.config.sensors.sgp40.i2c_address, 16),
                enabled=True,
                timeout_seconds=self.config.sensors.sgp40.timeout_seconds,
                max_consecutive_failures=self.config.sensors.sgp40.max_consecutive_failures,
                warmup_duration_seconds=self.config.sensors.sgp40.warmup_duration_seconds,
            )

        # Presence
        if self.config.sensors.presence.enabled:
            sensors["presence"] = PresenceSensor(
                gpio_pin=self.config.sensors.presence.gpio_pin,
                mode=self.config.sensors.presence.mode,
                debounce_ms=self.config.sensors.presence.debounce_ms,
                enabled=True,
                timeout_seconds=self.config.sensors.presence.timeout_seconds,
                max_consecutive_failures=self.config.sensors.presence.max_consecutive_failures,
            )

        # GPS
        if self.config.sensors.gps.enabled:
            sensors["gps"] = GPSSensor(
                device_path=self.config.sensors.gps.device_path,
                baud_rate=self.config.sensors.gps.baud_rate,
                required_fix_quality=self.config.sensors.gps.required_fix_quality,
                enabled=True,
                timeout_seconds=self.config.sensors.gps.timeout_seconds,
                max_consecutive_failures=self.config.sensors.gps.max_consecutive_failures,
            )

        return sensors

    async def start(self) -> None:
        """Start polling all sensors"""
        logger.info("Starting sensor polling")
        self.running = True

        # Start polling tasks for each sensor
        for sensor_type, sensor in self.sensors.items():
            if not sensor.enabled:
                continue

            # Get sensor-specific interval
            interval = self._get_sensor_interval(sensor_type)

            # Create polling task
            task = asyncio.create_task(
                self._poll_sensor_loop(sensor, interval),
                name=f"poll_{sensor_type}",
            )
            self.tasks.append(task)

        # Start health monitoring task
        health_task = asyncio.create_task(self._health_monitor_loop(), name="health_monitor")
        self.tasks.append(health_task)

        logger.info(f"Started {len(self.tasks)} polling tasks")

    async def stop(self) -> None:
        """Stop all polling and cleanup"""
        logger.info("Stopping sensor polling")
        self.running = False

        # Cancel all tasks
        for task in self.tasks:
            task.cancel()

        # Wait for tasks to finish
        await asyncio.gather(*self.tasks, return_exceptions=True)

        # Close all sensors
        for sensor in self.sensors.values():
            await sensor.close()

        logger.info("Sensor polling stopped")

    async def _poll_sensor_loop(self, sensor: BaseSensor, interval: float) -> None:
        """
        Polling loop for a single sensor

        Args:
            sensor: Sensor to poll
            interval: Polling interval in seconds
        """
        while self.running:
            try:
                # Read sensor
                reading = await sensor.read()

                # Write to database
                if reading.success:
                    await self._save_reading(reading)
                else:
                    logger.warning(
                        f"Sensor {sensor.sensor_type} read failed: {reading.error}",
                        extra={"sensor_type": sensor.sensor_type, "error": reading.error},
                    )

            except Exception as e:
                logger.error(
                    f"Error in polling loop for {sensor.sensor_type}: {e}",
                    extra={"sensor_type": sensor.sensor_type},
                    exc_info=True,
                )

            # Wait for next interval
            await asyncio.sleep(interval)

    async def _save_reading(self, reading) -> None:
        """
        Save reading to database

        Args:
            reading: SensorReading to save
        """
        try:
            with get_db() as db:
                # Special handling for GPS (goes to different table)
                if reading.sensor_type == "gps":
                    gps_repo = GPSRepository(db)
                    gps_fix = GPSFix(
                        id=str(uuid4()),
                        device_id=self.config.device.id,
                        ts=reading.timestamp,
                        ts_epoch=int(reading.timestamp.timestamp()),
                        latitude=reading.values.get("latitude"),
                        longitude=reading.values.get("longitude"),
                        altitude=reading.values.get("altitude"),
                        speed=reading.values.get("speed"),
                        course=reading.values.get("course"),
                        fix_quality=reading.values.get("fix_quality"),
                        satellites=reading.values.get("satellites"),
                        hdop=reading.values.get("hdop"),
                        schema_version="1.0.0",
                    )
                    gps_repo.create(gps_fix)
                    logger.debug(
                        f"Saved GPS fix: {gps_fix.id}",
                        extra={
                            "reading_id": gps_fix.id,
                            "latitude": gps_fix.latitude,
                            "longitude": gps_fix.longitude,
                        },
                    )
                else:
                    # Regular sensor reading
                    reading_repo = ReadingRepository(db)
                    db_reading = Reading(
                        id=str(uuid4()),
                        device_id=self.config.device.id,
                        ts=reading.timestamp,
                        ts_epoch=int(reading.timestamp.timestamp()),
                        sensor_type=reading.sensor_type,
                        values=reading.values,
                        schema_version="1.0.0",
                        metadata={
                            "read_duration_ms": reading.read_duration_ms,
                        },
                    )
                    reading_repo.create(db_reading)
                    logger.debug(
                        f"Saved reading: {db_reading.id}",
                        extra={
                            "reading_id": db_reading.id,
                            "sensor_type": reading.sensor_type,
                            "values": reading.values,
                        },
                    )

        except Exception as e:
            logger.error(f"Failed to save reading: {e}", exc_info=True)

    async def _health_monitor_loop(self) -> None:
        """Monitor sensor health and update device state"""
        while self.running:
            try:
                # Collect health status from all sensors
                sensor_health = {}
                overall_health = "healthy"

                for sensor_type, sensor in self.sensors.items():
                    if not sensor.enabled:
                        continue

                    health = sensor.get_health_details()
                    sensor_health[sensor_type] = health

                    # Determine overall health
                    if health["health_status"] == "failed":
                        overall_health = "critical"
                    elif health["health_status"] == "degraded" and overall_health == "healthy":
                        overall_health = "degraded"

                # Update device state
                with get_db() as db:
                    device_repo = DeviceStateRepository(db)
                    device_repo.create_or_update(
                        device_id=self.config.device.id,
                        software_version="1.0.0",
                        health_status=overall_health,
                        sensor_health=sensor_health,
                    )

                logger.debug(
                    f"Health check complete: {overall_health}",
                    extra={"health_status": overall_health, "sensor_health": sensor_health},
                )

            except Exception as e:
                logger.error(f"Error in health monitor: {e}", exc_info=True)

            # Check health every 30 seconds
            await asyncio.sleep(30)

    def _get_sensor_interval(self, sensor_type: str) -> float:
        """Get polling interval for sensor type"""
        if sensor_type == "scd40":
            return self.config.sensors.scd40.interval_seconds
        elif sensor_type == "sgp40":
            return self.config.sensors.sgp40.interval_seconds
        elif sensor_type == "presence":
            return self.config.sensors.presence.interval_seconds
        elif sensor_type == "gps":
            return self.config.sensors.gps.interval_seconds
        else:
            return 5.0  # Default


async def main() -> None:
    """Main entry point"""
    # Load configuration
    config = load_config()

    # Setup logging
    setup_logging(
        level=config.logging.level,
        log_format=config.logging.format,
        destination=config.logging.destination,
        file_path=config.logging.file_path,
    )

    logger.info("Starting edge sensor poller service")

    # Create poller
    poller = SensorPoller(config)

    # Initialize
    await poller.initialize()

    # Setup signal handlers for graceful shutdown
    loop = asyncio.get_event_loop()

    def signal_handler():
        logger.info("Received shutdown signal")
        asyncio.create_task(poller.stop())

    loop.add_signal_handler(signal.SIGINT, signal_handler)
    loop.add_signal_handler(signal.SIGTERM, signal_handler)

    # Start polling
    await poller.start()

    # Keep running until stopped
    try:
        while poller.running:
            await asyncio.sleep(1)
    except asyncio.CancelledError:
        pass

    logger.info("Edge sensor poller service stopped")


if __name__ == "__main__":
    asyncio.run(main())
