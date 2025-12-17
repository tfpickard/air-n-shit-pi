/**
 * Sensor type constants and metadata
 */

export const SENSOR_TYPE_SCD40 = 'scd40';
export const SENSOR_TYPE_SGP40 = 'sgp40';
export const SENSOR_TYPE_PRESENCE = 'presence';

export const VALID_SENSOR_TYPES = [
  SENSOR_TYPE_SCD40,
  SENSOR_TYPE_SGP40,
  SENSOR_TYPE_PRESENCE,
] as const;

export interface SensorMetadata {
  name: string;
  description: string;
  manufacturer?: string;
  interface: string;
  default_address?: number;
  measurement_units: Record<string, string>;
  measurement_ranges?: Record<string, [number, number]>;
  accuracy?: Record<string, string>;
  notes?: string;
}

export const SENSOR_METADATA: Record<string, SensorMetadata> = {
  [SENSOR_TYPE_SCD40]: {
    name: 'Sensirion SCD40',
    description: 'CO₂, temperature, and humidity sensor',
    manufacturer: 'Sensirion',
    interface: 'I2C',
    default_address: 0x62,
    measurement_units: {
      co2_ppm: 'ppm',
      temperature_c: '°C',
      humidity_percent: '%',
    },
    measurement_ranges: {
      co2_ppm: [0, 40000],
      temperature_c: [-40, 125],
      humidity_percent: [0, 100],
    },
    accuracy: {
      co2_ppm: '±(40 ppm + 5% of reading)',
      temperature_c: '±0.8°C',
      humidity_percent: '±6%',
    },
  },
  [SENSOR_TYPE_SGP40]: {
    name: 'Sensirion SGP40',
    description: 'VOC air quality sensor',
    manufacturer: 'Sensirion',
    interface: 'I2C',
    default_address: 0x59,
    measurement_units: {
      voc_index: 'index (0-500)',
      iaq_index: 'index (0-500)',
    },
    measurement_ranges: {
      voc_index: [0, 500],
      iaq_index: [0, 500],
    },
    notes: 'VOC index: 100 = average, <100 = better, >100 = worse',
  },
  [SENSOR_TYPE_PRESENCE]: {
    name: 'Human Presence Sensor',
    description: 'Detects human presence',
    interface: 'GPIO/I2C',
    measurement_units: {
      detected: 'boolean',
      confidence: 'ratio (0-1)',
      distance_cm: 'cm',
    },
  },
};

export function getSensorMetadata(sensorType: string): SensorMetadata | undefined {
  return SENSOR_METADATA[sensorType];
}

export function getMeasurementUnit(sensorType: string, field: string): string {
  const metadata = getSensorMetadata(sensorType);
  return metadata?.measurement_units[field] || '';
}
