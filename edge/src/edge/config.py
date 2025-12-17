"""
Configuration loading and validation
"""

import os
from pathlib import Path
from typing import Any, Dict, Optional

import yaml
from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings


class DeviceConfig(BaseSettings):
    """Device configuration"""

    id: str = Field(..., description="Device UUID")
    name: Optional[str] = Field(None, description="Device name")
    location: Optional[str] = Field(None, description="Device location")


class DatabaseConfig(BaseSettings):
    """Database configuration"""

    path: str = Field("/var/lib/edge-sensors/data.db", description="Database file path")
    wal_mode: bool = Field(True, description="Enable WAL mode")
    backup_dir: Optional[str] = Field(None, description="Backup directory")


class SensorBaseConfig(BaseSettings):
    """Base sensor configuration"""

    enabled: bool = Field(True, description="Enable sensor")
    interval_seconds: float = Field(5.0, description="Polling interval")
    timeout_seconds: float = Field(2.0, description="Read timeout")
    max_consecutive_failures: int = Field(10, description="Max failures before marking failed")


class SCD40Config(SensorBaseConfig):
    """SCD40 sensor configuration"""

    i2c_bus: int = Field(1, description="I2C bus number")
    i2c_address: str = Field("0x62", description="I2C address")


class SGP40Config(SensorBaseConfig):
    """SGP40 sensor configuration"""

    warmup_interval_seconds: float = Field(1.0, description="Warmup polling interval")
    warmup_duration_seconds: int = Field(60, description="Warmup duration")
    i2c_bus: int = Field(1, description="I2C bus number")
    i2c_address: str = Field("0x59", description="I2C address")


class PresenceConfig(SensorBaseConfig):
    """Presence sensor configuration"""

    mode: str = Field("polling", description="Mode: polling or event_driven")
    gpio_pin: Optional[int] = Field(None, description="GPIO pin (BCM mode)")
    debounce_ms: int = Field(500, description="Debounce time in ms")


class GPSConfig(SensorBaseConfig):
    """GPS sensor configuration"""

    device_path: str = Field("/dev/ttyUSB0", description="Serial device path")
    baud_rate: int = Field(9600, description="Baud rate")
    required_fix_quality: int = Field(1, description="Minimum fix quality")


class SensorsConfig(BaseSettings):
    """All sensors configuration"""

    simulator_mode: bool = Field(False, description="Use simulated sensors")
    scd40: SCD40Config = Field(default_factory=SCD40Config)
    sgp40: SGP40Config = Field(default_factory=SGP40Config)
    presence: PresenceConfig = Field(default_factory=PresenceConfig)
    gps: GPSConfig = Field(default_factory=GPSConfig)


class APIConfig(BaseSettings):
    """API server configuration"""

    host: str = Field("0.0.0.0", description="Bind address")
    port: int = Field(8000, description="Port number")
    admin_token_path: str = Field(
        "/var/lib/edge-sensors/admin_token", description="Admin token file path"
    )
    cors_origins: list[str] = Field(default_factory=lambda: ["*"], description="CORS origins")


class BackoffConfig(BaseSettings):
    """Backoff configuration"""

    initial_delay_seconds: float = Field(5.0, description="Initial delay")
    max_delay_seconds: float = Field(300.0, description="Maximum delay")
    multiplier: float = Field(2.0, description="Backoff multiplier")
    jitter_percent: float = Field(20.0, description="Jitter percentage")


class UploaderConfig(BaseSettings):
    """Cloud uploader configuration"""

    cloud_url: str = Field(..., description="Cloud ingest endpoint URL")
    enabled: bool = Field(True, description="Enable uploader")
    batch_size: int = Field(100, description="Batch size")
    interval_seconds: float = Field(60.0, description="Upload interval")
    backoff: BackoffConfig = Field(default_factory=BackoffConfig)
    max_attempts: int = Field(10, description="Max upload attempts")
    timeout_seconds: float = Field(30.0, description="Request timeout")
    bandwidth_limit_kbps: Optional[float] = Field(None, description="Bandwidth limit")


class LoggingConfig(BaseSettings):
    """Logging configuration"""

    level: str = Field("INFO", description="Log level")
    format: str = Field("json", description="Log format: json or text")
    destination: str = Field("journald", description="Log destination: stdout, file, or journald")
    file_path: Optional[str] = Field(None, description="Log file path")


class ExportConfig(BaseSettings):
    """Export configuration"""

    quickfat_mount_path: str = Field("/media/quickfat", description="QuickFAT mount path")


class EdgeConfig(BaseSettings):
    """Root edge configuration"""

    device: DeviceConfig
    database: DatabaseConfig
    sensors: SensorsConfig
    api: APIConfig
    uploader: UploaderConfig
    logging: LoggingConfig
    export: ExportConfig = Field(default_factory=ExportConfig)

    class Config:
        env_prefix = "EDGE_"
        env_nested_delimiter = "__"


def load_config(config_path: Optional[str] = None) -> EdgeConfig:
    """
    Load configuration from YAML file with environment variable overrides

    Args:
        config_path: Path to config file (default: ./config/config.yaml)

    Returns:
        Validated EdgeConfig

    Raises:
        FileNotFoundError: If config file not found
        ValidationError: If config validation fails
    """
    if config_path is None:
        # Try common locations
        for path in [
            Path("config/config.yaml"),
            Path("/etc/edge-sensors/config.yaml"),
            Path.home() / ".config" / "edge-sensors" / "config.yaml",
        ]:
            if path.exists():
                config_path = str(path)
                break

    if config_path is None:
        raise FileNotFoundError("No config file found. Checked: config/config.yaml, /etc/edge-sensors/config.yaml")

    # Load YAML
    with open(config_path, "r") as f:
        config_data = yaml.safe_load(f)

    # Validate and create config
    try:
        config = EdgeConfig(**config_data)
        return config
    except ValidationError as e:
        print(f"Configuration validation error:\n{e}")
        raise


def load_config_from_env() -> EdgeConfig:
    """
    Load configuration from environment variables only

    Useful for containerized deployments

    Returns:
        EdgeConfig from environment variables
    """
    return EdgeConfig()
