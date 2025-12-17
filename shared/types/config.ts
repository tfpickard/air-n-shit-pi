/**
 * Edge configuration types
 * Generated from config.schema.json v1.0.0
 */

export interface DeviceConfig {
  id: string;
  name?: string;
  location?: string;
}

export interface DatabaseConfig {
  path: string;
  wal_mode?: boolean;
  backup_dir?: string;
}

export interface SensorConfig {
  enabled?: boolean;
  interval_seconds?: number;
  timeout_seconds?: number;
  max_consecutive_failures?: number;
}

export interface SCD40Config extends SensorConfig {
  i2c_bus?: number;
  i2c_address?: string;
}

export interface SGP40Config extends SensorConfig {
  warmup_interval_seconds?: number;
  warmup_duration_seconds?: number;
  i2c_bus?: number;
  i2c_address?: string;
}

export interface PresenceConfig extends SensorConfig {
  mode?: 'polling' | 'event_driven';
  gpio_pin?: number;
  debounce_ms?: number;
}

export interface GPSConfig extends SensorConfig {
  device_path?: string;
  baud_rate?: number;
  required_fix_quality?: number;
}

export interface SensorsConfig {
  simulator_mode?: boolean;
  scd40?: SCD40Config;
  sgp40?: SGP40Config;
  presence?: PresenceConfig;
  gps?: GPSConfig;
}

export interface APIConfig {
  host: string;
  port: number;
  admin_token_path?: string;
  cors_origins?: string[];
}

export interface BackoffConfig {
  initial_delay_seconds?: number;
  max_delay_seconds?: number;
  multiplier?: number;
  jitter_percent?: number;
}

export interface UploaderConfig {
  cloud_url: string;
  enabled?: boolean;
  batch_size?: number;
  interval_seconds?: number;
  backoff?: BackoffConfig;
  max_attempts?: number;
  timeout_seconds?: number;
  bandwidth_limit_kbps?: number;
}

export type LogLevel = 'DEBUG' | 'INFO' | 'WARNING' | 'ERROR' | 'CRITICAL';
export type LogFormat = 'json' | 'text';
export type LogDestination = 'stdout' | 'file' | 'journald';

export interface LoggingConfig {
  level?: LogLevel;
  format?: LogFormat;
  destination?: LogDestination;
  file_path?: string;
}

export interface ExportConfig {
  quickfat_mount_path?: string;
}

export interface EdgeConfig {
  device: DeviceConfig;
  database: DatabaseConfig;
  sensors: SensorsConfig;
  api: APIConfig;
  uploader: UploaderConfig;
  logging: LoggingConfig;
  export?: ExportConfig;
}
