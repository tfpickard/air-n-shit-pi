/**
 * Sensor reading types
 * Generated from reading.schema.json v1.0.0
 */

export type SensorType = 'scd40' | 'sgp40' | 'presence';

export type HealthStatus = 'ok' | 'degraded' | 'failed';

export interface SCD40Values {
  co2_ppm: number;
  temperature_c?: number;
  humidity_percent?: number;
}

export interface SGP40Values {
  voc_index: number;
  raw_signal?: number;
  iaq_index?: number;
}

export interface PresenceValues {
  detected: boolean;
  confidence?: number;
  distance_cm?: number;
}

export type SensorValues = SCD40Values | SGP40Values | PresenceValues;

export interface ReadingMetadata {
  read_duration_ms?: number;
  retry_count?: number;
  sensor_health?: HealthStatus;
}

export interface Reading {
  id: string;
  device_id: string;
  ts: string; // ISO 8601
  ts_epoch: number;
  sensor_type: SensorType;
  values: SensorValues;
  schema_version: '1.0.0';
  metadata?: ReadingMetadata;
}

/**
 * Type guard to check if values are SCD40Values
 */
export function isSCD40Values(values: SensorValues): values is SCD40Values {
  return 'co2_ppm' in values;
}

/**
 * Type guard to check if values are SGP40Values
 */
export function isSGP40Values(values: SensorValues): values is SGP40Values {
  return 'voc_index' in values;
}

/**
 * Type guard to check if values are PresenceValues
 */
export function isPresenceValues(values: SensorValues): values is PresenceValues {
  return 'detected' in values;
}
